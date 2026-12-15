"""Shared test helpers: the repository's config and schema, a mod folder builder, and a fake GitHub API."""

from __future__ import annotations

import json
import shutil
import struct
import sys
import tempfile
import urllib.parse
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

from dodostore.github import GitHub, Response  # noqa: E402
from dodostore.rules import load_config, sha256_bytes  # noqa: E402

CONFIG = load_config(ROOT / "store.json")
SCHEMA = json.loads((ROOT / "schema" / "mod.schema.json").read_text(encoding="utf-8"))

PATCH = json.dumps([{"file": "Version", "archive": "LayoutMsg",
                     "messages": [{"label": "0001", "text": {"default": "Hello"}}]}])


def png(w: int = 32, h: int = 32) -> bytes:
    def chunk(t: bytes, d: bytes) -> bytes:
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)

    raw = b"".join(b"\x00" + b"\x10\x20\x30" * w for _ in range(h))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


class TempDir:
    def __init__(self):
        self.path = Path(tempfile.mkdtemp(prefix="dodo-store-test-"))

    def cleanup(self):
        shutil.rmtree(self.path, ignore_errors=True)


def write_mod(root: Path, mod_id: str = "my-mod", files: dict[str, bytes] | None = None, fix_hashes: bool = True,
              **manifest_over) -> Path:
    """mods/<id>/ with a valid nookkit manifest (fields overridden by keyword) and files (path -> bytes)."""
    folder = root / "mods" / mod_id
    folder.mkdir(parents=True, exist_ok=True)
    if files is None:
        files = {"NookKit/Message/hello.json": PATCH.encode()}
    for rel, data in files.items():
        p = folder / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
    manifest = {
        "id": mod_id,
        "name": "My Mod",
        "author": {"github": "alice", "name": "Alice"},
        "version": "1.0.0",
        "description": "A test mod that changes one message.",
        "tags": ["test"],
        "kind": "nookkit",
        "game_version": "3.0.3",
        "min_dodo_version": "0.12.0",
        "license": "MIT",
        "files": [{"path": r, "sha256": sha256_bytes(d)} for r, d in sorted(files.items())] if fix_hashes else [],
    }
    if "thumbnail.png" in files:
        manifest["thumbnail"] = "thumbnail.png"
    for k, v in manifest_over.items():
        if v is None:
            manifest.pop(k, None)
        else:
            manifest[k] = v
    (folder / "mod.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return folder


class FakeGitHub:
    """An in-memory GitHub REST API: releases with assets, issues with reactions, labels. Lists are paged by 2 to
    exercise the Link header."""

    PAGE = 2

    def __init__(self, repo: str = "Nycolazs/ProjectDodo-Mods"):
        self.repo = repo
        self.releases: list[dict] = []
        self.issues: list[dict] = []
        self.labels: set[str] = set()
        self.calls: list[tuple[str, str]] = []
        self.rate_limit_next = 0  # answer this many requests with a primary rate limit first
        self.now = 1_000_000.0
        self.slept: list[float] = []
        self.uploaded: dict[str, bytes] = {}

    def client(self) -> GitHub:
        return GitHub("t0ken", self.repo, send=self.send, sleep=self.slept.append, now=lambda: self.now)

    def _page(self, items: list, url: str, query: dict) -> Response:
        page = int(query.get("page", ["1"])[0])
        chunk = items[(page - 1) * self.PAGE: page * self.PAGE]
        headers = {}
        if page * self.PAGE < len(items):
            q = {k: v[0] for k, v in query.items()}
            q["page"] = str(page + 1)
            base = url.split("?", 1)[0]
            headers["link"] = f'<{base}?{urllib.parse.urlencode(q)}>; rel="next", <{base}?page=99>; rel="last"'
        return Response(200, headers, json.dumps(chunk).encode())

    def send(self, req, timeout) -> Response:
        method, url = req.get_method(), req.full_url
        self.calls.append((method, url))
        assert req.get_header("Authorization") == "Bearer t0ken"
        if self.rate_limit_next:
            self.rate_limit_next -= 1
            return Response(403, {"x-ratelimit-remaining": "0", "x-ratelimit-reset": str(int(self.now) + 30)},
                            b'{"message":"API rate limit exceeded"}')
        parts = urllib.parse.urlsplit(url)
        query = urllib.parse.parse_qs(parts.query)
        body = json.loads(req.data) if req.data and req.get_header("Content-type") == "application/json" else None
        prefix = f"/repos/{self.repo}"
        path = parts.path[len(prefix):] if parts.path.startswith(prefix) else parts.path
        if parts.hostname == "uploads.github.com":
            rid = int(path.split("/")[2])
            rel = next(r for r in self.releases if r["id"] == rid)
            name = query["name"][0]
            asset = {"name": name, "size": len(req.data), "download_count": 0,
                     "digest": "sha256:" + sha256_bytes(req.data),
                     "browser_download_url": f"https://github.com/{self.repo}/releases/download/{rel['tag_name']}/{name}"}
            rel["assets"].append(asset)
            self.uploaded[name] = req.data
            return Response(201, {}, json.dumps(asset).encode())
        if path == "/releases" and method == "GET":
            return self._page(self.releases, url, query)
        if path == "/releases" and method == "POST":
            rid = len(self.releases) + 1
            rel = {"id": rid, "tag_name": body["tag_name"], "name": body["name"], "body": body["body"], "draft": False,
                   "html_url": f"https://github.com/{self.repo}/releases/tag/{body['tag_name']}",
                   "upload_url": f"https://uploads.github.com/repos/{self.repo}/releases/{rid}/assets{{?name,label}}",
                   "published_at": f"2026-12-{10 + rid:02d}T12:00:00Z", "assets": []}
            self.releases.append(rel)
            return Response(201, {}, json.dumps(rel).encode())
        if path == "/issues" and method == "GET":
            label = query.get("labels", [""])[0]
            return self._page([i for i in self.issues if label in i["labels"]], url, query)
        if path == "/issues" and method == "POST":
            n = len(self.issues) + 1
            issue = {"number": n, "title": body["title"], "body": body["body"], "labels": body["labels"],
                     "state": "open", "user": {"login": "github-actions[bot]"}, "comments": 0,
                     "reactions": {"+1": 0}, "html_url": f"https://github.com/{self.repo}/issues/{n}"}
            self.issues.append(issue)
            return Response(201, {}, json.dumps(issue).encode())
        if path.startswith("/issues/") and method == "PATCH":
            issue = next(i for i in self.issues if i["number"] == int(path.split("/")[2]))
            issue.update(body)
            return Response(200, {}, json.dumps(issue).encode())
        if path.startswith("/labels/") and method == "GET":
            name = urllib.parse.unquote(path.split("/", 2)[2])
            return Response(200 if name in self.labels else 404, {}, b"{}")
        if path == "/labels" and method == "POST":
            self.labels.add(body["name"])
            return Response(201, {}, b"{}")
        return Response(404, {}, b'{"message":"Not Found"}')
