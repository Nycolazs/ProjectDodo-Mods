"""Merging a mod's pull request by itself once its check has passed (.github/workflows/automerge.yml).

Only a pull request that adds or updates one mod's own folder (mods/<id>/), carries no script and isn't a `link` mod
is merged here: an approval from the workflow, then a squash merge pinned to the commit that was checked, then
Publish is started (a merge made with the workflow's token starts no workflow by itself). Anything else (a Luau
script, a `link` mod, which points at files nobody checks, a mod removed, files outside mods/<id>/) gets the
"needs-review" label and one comment, and waits for a maintainer. A pull request labelled "hold" is left alone.

The pull request's files are never run: only their names, and its mod.json parsed as data, come from GitHub's API.
"""

from __future__ import annotations

import base64
import json
import re
import time
from dataclasses import dataclass
from typing import Any, Callable

from .github import GitHub, GitHubError

MARK = "<!-- dodo-automerge -->"
NEEDS_REVIEW = "needs-review"
HOLD = "hold"
MAX_FILES = 300  # GitHub lists 3000 at most; a mod is far smaller
ID = r"[a-z0-9][a-z0-9-]*"


class MergeFailed(Exception):
    pass


@dataclass
class Decision:
    merge: bool
    reason: str  # why not, in plain words (never a file name from the pull request); "" when merged
    mod_id: str = ""


def is_script(path: str) -> bool:
    parts = path.split("/")
    return path.lower().endswith(".luau") or "scripts" in (p.lower() for p in parts[2:-1])


def touches_mods(files: list[dict[str, Any]]) -> bool:
    return any(p.startswith("mods/") for f in files for p in (f.get("filename", ""), f.get("previous_filename") or ""))


def decide(files: list[dict[str, Any]], kinds: tuple[str, ...] = ()) -> Decision:
    """What to do with a pull request, from its changed files (GitHub's pulls/<n>/files entries) and the `kind` of its
    mod in the pull request and on main (when it is there)."""
    if not files:
        return Decision(False, "it changes no file")
    if len(files) >= MAX_FILES:
        return Decision(False, "it changes too many files")
    ids = set()
    for f in files:
        for path in (f.get("filename", ""), f.get("previous_filename") or ""):
            if not path:
                continue
            m = re.fullmatch(rf"mods/({ID})/(.+)", path)
            if not m or ".." in path.split("/"):
                return Decision(False, "it changes files outside a mod's folder")
            ids.add(m.group(1))
            if is_script(path):
                return Decision(False, "it has a Luau script: a maintainer reviews script mods before they go in",
                                m.group(1))
        if f.get("status") == "removed" and f.get("filename", "").endswith("/mod.json"):
            return Decision(False, "it removes a mod")
    if len(ids) != 1:
        return Decision(False, "it changes more than one mod: please send one pull request per mod")
    if "link" in kinds:
        return Decision(False, "it is a link mod: a maintainer checks the page it points to", next(iter(ids)))
    return Decision(True, "", ids.pop())


def mod_kind(gh: GitHub, mod_id: str, ref: str) -> str:
    """The `kind` in mods/<id>/mod.json at `ref` (read as data), "" when there is none; "?" when it can't be read."""
    resp = gh.get(f"/contents/mods/{mod_id}/mod.json", {"ref": ref}, ok=(200, 404))
    if resp.status == 404:
        return ""
    try:
        item = resp.json()
        meta = json.loads(base64.b64decode(item.get("content", "")).decode("utf-8"))
        kind = meta.get("kind", "?") if isinstance(meta, dict) else "?"
        return kind if isinstance(kind, str) else "?"
    except (ValueError, AttributeError, TypeError):
        return "?"


def find_pull(gh: GitHub, head_sha: str, head_repo: str, head_branch: str) -> dict[str, Any] | None:
    """The open pull request into main whose head is the commit, the fork and the branch that were checked."""
    found = [p for p in gh.paginate("/pulls", {"state": "open", "base": "main"})
             if p.get("head", {}).get("sha") == head_sha
             and (p.get("head", {}).get("repo") or {}).get("full_name") == head_repo
             and p.get("head", {}).get("ref") == head_branch]
    return found[0] if len(found) == 1 else None


def say(gh: GitHub, number: int, text: str) -> None:
    """The workflow's one comment on the pull request: made once, then edited."""
    body = f"{MARK}\n{text}"
    for c in gh.paginate(f"/issues/{number}/comments"):
        if MARK in (c.get("body") or "") and (c.get("user") or {}).get("login") == "github-actions[bot]":
            if c.get("body") != body:
                gh.request("PATCH", gh.url(f"/issues/comments/{c['id']}"), {"body": body})
            return
    gh.request("POST", gh.url(f"/issues/{number}/comments"), {"body": body})


def wait_for_maintainer(gh: GitHub, number: int, reason: str) -> None:
    gh.ensure_label(NEEDS_REVIEW, "fbca04", "Waits for a maintainer's review")
    gh.request("POST", gh.url(f"/issues/{number}/labels"), {"labels": [NEEDS_REVIEW]})
    say(gh, number, f"Thanks! This one isn't merged automatically: {reason}. A maintainer will look at it.")


def merge(gh: GitHub, number: int, head_sha: str, title: str, sleep: Callable[[float], None]) -> None:
    """Squash merge pinned to the checked commit. Main moving meanwhile (another mod merged) is tried again; a new
    commit on the pull request (409) is left to its own check; anything else raises MergeFailed."""
    body = {"sha": head_sha, "merge_method": "squash", "commit_title": f"{title} (#{number})"}
    for attempt in range(4):
        try:
            gh.request("PUT", gh.url(f"/pulls/{number}/merge"), body)
            return
        except GitHubError as e:
            if e.status == 409:
                raise
            if e.status == 405 and attempt < 3 and "not mergeable" not in str(e).lower():
                sleep(10 * (attempt + 1))
                continue
            raise MergeFailed(str(e)) from e


def run(gh: GitHub, head_sha: str, head_repo: str = "", head_branch: str = "",
        sleep: Callable[[float], None] = time.sleep) -> tuple[str, bool]:
    """Merge the checked pull request if it may be. What was done (for the job summary) and whether it went wrong."""
    if not re.fullmatch(r"[0-9a-f]{40}", head_sha):
        return f"not a commit: {head_sha!r}", True
    pr = find_pull(gh, head_sha, head_repo, head_branch)
    if pr is None:
        return "no open pull request into main has this commit, fork and branch as its head", False
    number = int(pr["number"])
    if pr.get("draft"):
        return f"#{number} is a draft", False
    if any(lb.get("name") == HOLD for lb in pr.get("labels", [])):
        return f"#{number} is on hold", False
    files = list(gh.paginate(f"/pulls/{number}/files", limit_pages=MAX_FILES // 100 + 1))
    if not touches_mods(files):
        return f"#{number} changes no mod: left to the maintainers", False
    d = decide(files)
    if d.merge:
        kinds = (mod_kind(gh, d.mod_id, head_sha), mod_kind(gh, d.mod_id, "main"))
        if kinds[0] in ("", "?") or kinds[1] == "?":  # the check passed, so the pull request has its mod.json
            d = Decision(False, "its mod.json can't be read")
        else:
            d = decide(files, kinds)
    if not d.merge:
        wait_for_maintainer(gh, number, d.reason)
        return f"#{number} left for a maintainer: {d.reason}", False
    review = gh.request("POST", gh.url(f"/pulls/{number}/reviews"),
                        {"commit_id": head_sha, "event": "APPROVE",
                         "body": "The mod check passed and this pull request only changes its mod's folder: merged "
                                 "automatically."})
    try:
        merge(gh, number, head_sha, str(pr.get("title", "")), sleep)
    except (GitHubError, MergeFailed) as e:
        review_id = (review.json() or {}).get("id") if review is not None else None
        if review_id:
            try:
                gh.request("PUT", gh.url(f"/pulls/{number}/reviews/{review_id}/dismissals"),
                           {"message": "Not merged: the approval is withdrawn.", "event": "DISMISS"})
            except GitHubError:
                pass
        if isinstance(e, GitHubError) and e.status == 409:  # a new commit: its own check decides
            return f"#{number} not merged: it has a newer commit", False
        wait_for_maintainer(gh, number, "it couldn't be merged by itself (a conflict, or main changed too often)")
        return f"#{number} not merged: {e}", True
    gh.request("POST", gh.url("/actions/workflows/publish.yml/dispatches"), {"ref": "main"})
    return f"#{number} ({d.mod_id}) merged, and Publish started", False
