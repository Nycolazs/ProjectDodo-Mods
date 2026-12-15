"""A small GitHub REST client for the workflows: the built-in GITHUB_TOKEN, pagination and rate limits.

The token only ever goes to api.github.com and uploads.github.com (or the GITHUB_API_URL of GitHub Enterprise); a
"next page" link elsewhere is refused.
"""

from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any, Callable, Iterator


class GitHubError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(f"GitHub answered {status}: {message}")
        self.status = status


class RateLimited(GitHubError):
    pass


@dataclass
class Response:
    status: int
    headers: dict[str, str]
    body: bytes

    def json(self) -> Any:
        return json.loads(self.body.decode("utf-8")) if self.body else None


def _default_send(req: urllib.request.Request, timeout: float) -> Response:
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310 (https only, checked by the caller)
            return Response(r.status, {k.lower(): v for k, v in r.headers.items()}, r.read())
    except urllib.error.HTTPError as e:
        return Response(e.code, {k.lower(): v for k, v in (e.headers or {}).items()}, e.read() or b"")


_LINK = re.compile(r'<([^>]+)>;\s*rel="([^"]+)"')


def next_link(header: str | None) -> str | None:
    """The rel="next" URL of a Link header."""
    for url, rel in _LINK.findall(header or ""):
        if rel == "next":
            return url
    return None


class GitHub:
    def __init__(
        self,
        token: str,
        repository: str,
        api: str = "https://api.github.com",
        send: Callable[[urllib.request.Request, float], Response] = _default_send,
        sleep: Callable[[float], None] = time.sleep,
        now: Callable[[], float] = time.time,
        max_wait: float = 900,
        retries: int = 5,
    ):
        if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository):
            raise ValueError(f"not a repository: {repository!r}")
        self.token = token
        self.repository = repository
        self.api = api.rstrip("/")
        self.send = send
        self.sleep = sleep
        self.now = now
        self.max_wait = max_wait
        self.retries = retries
        self.requests = 0
        api_host = urllib.parse.urlsplit(self.api).hostname or ""
        self.hosts = {api_host, "uploads.github.com"} if api_host == "api.github.com" else {api_host}

    def url(self, path: str, params: dict[str, Any] | None = None) -> str:
        u = f"{self.api}/repos/{self.repository}{path}"
        if params:
            u += "?" + urllib.parse.urlencode(params)
        return u

    def _check_host(self, url: str) -> None:
        parts = urllib.parse.urlsplit(url)
        if parts.scheme != "https" or parts.hostname not in self.hosts:
            raise GitHubError(0, f"refusing to send the token to {parts.scheme}://{parts.hostname}")

    def _wait_for(self, resp: Response) -> float | None:
        """Seconds to wait before trying again after a rate limit answer, None when it isn't one."""
        h = resp.headers
        if resp.status not in (403, 429):
            return None
        if "retry-after" in h:
            try:
                return max(1.0, float(h["retry-after"]))
            except ValueError:
                return 60.0
        if h.get("x-ratelimit-remaining") == "0" and "x-ratelimit-reset" in h:
            return max(1.0, float(h["x-ratelimit-reset"]) - self.now() + 1)
        if resp.status == 429 or b"secondary rate limit" in resp.body.lower():
            return 60.0
        return None

    def request(
        self,
        method: str,
        url: str,
        body: Any = None,
        data: bytes | None = None,
        content_type: str = "application/json",
        ok: tuple[int, ...] = (200, 201, 204),
    ) -> Response:
        self._check_host(url)
        payload = data if data is not None else (json.dumps(body).encode() if body is not None else None)
        headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "dodo-mod-store",
        }
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        if payload is not None:
            headers["Content-Type"] = content_type
        for attempt in range(self.retries + 1):
            req = urllib.request.Request(url, data=payload, method=method, headers=headers)
            self.requests += 1
            resp = self.send(req, 60)
            wait = self._wait_for(resp)
            if wait is not None:
                if wait > self.max_wait or attempt == self.retries:
                    raise RateLimited(resp.status, f"rate limited; would wait {int(wait)} s")
                self.sleep(wait)
                continue
            if resp.status >= 500 and attempt < self.retries:
                self.sleep(min(60, 2 ** attempt))
                continue
            if resp.status not in ok:
                raise GitHubError(resp.status, resp.body[:300].decode("utf-8", "replace"))
            # Close to the limit: wait for the reset rather than fail half-way through.
            if resp.headers.get("x-ratelimit-remaining") in ("0", "1") and "x-ratelimit-reset" in resp.headers:
                wait = float(resp.headers["x-ratelimit-reset"]) - self.now() + 1
                if 0 < wait <= self.max_wait:
                    self.sleep(wait)
            return resp
        raise GitHubError(0, "no answer")  # not reached

    def get(self, path: str, params: dict[str, Any] | None = None, ok: tuple[int, ...] = (200,)) -> Response:
        return self.request("GET", self.url(path, params), ok=ok)

    def paginate(self, path: str, params: dict[str, Any] | None = None, limit_pages: int = 200) -> Iterator[Any]:
        """Every item of a list endpoint, 100 a page, following the Link header."""
        p = dict(params or {})
        p.setdefault("per_page", 100)
        url: str | None = self.url(path, p)
        pages = 0
        while url and pages < limit_pages:
            resp = self.request("GET", url, ok=(200,))
            items = resp.json()
            if not isinstance(items, list):
                raise GitHubError(resp.status, "expected a list")
            yield from items
            url = next_link(resp.headers.get("link"))
            pages += 1

    # ---- what the store uses -------------------------------------------------------------------------------------

    def releases(self) -> list[dict[str, Any]]:
        return list(self.paginate("/releases"))

    def issues_with_label(self, label: str) -> list[dict[str, Any]]:
        return [i for i in self.paginate("/issues", {"labels": label, "state": "all"}) if "pull_request" not in i]

    def ensure_label(self, name: str, color: str, description: str) -> None:
        r = self.request("GET", self.url(f"/labels/{urllib.parse.quote(name)}"), ok=(200, 404))
        if r.status == 404:
            self.request(
                "POST", self.url("/labels"), {"name": name, "color": color, "description": description}, ok=(201, 422)
            )

    def create_release(self, tag: str, target: str, name: str, body: str) -> dict[str, Any]:
        return self.request(
            "POST",
            self.url("/releases"),
            {"tag_name": tag, "target_commitish": target, "name": name, "body": body, "make_latest": "false"},
            ok=(201,),
        ).json()

    def upload_asset(self, release: dict[str, Any], name: str, data: bytes) -> dict[str, Any]:
        base = str(release["upload_url"]).split("{", 1)[0]
        url = base + "?" + urllib.parse.urlencode({"name": name})
        return self.request("POST", url, data=data, content_type="application/zip", ok=(201,)).json()

    def create_issue(self, title: str, body: str, labels: list[str]) -> dict[str, Any]:
        return self.request("POST", self.url("/issues"), {"title": title, "body": body, "labels": labels}, ok=(201,)).json()

    def update_issue(self, number: int, **fields: Any) -> dict[str, Any]:
        return self.request("PATCH", self.url(f"/issues/{int(number)}"), fields, ok=(200,)).json()
