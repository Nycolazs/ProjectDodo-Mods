"""Publishing (on a push to main): each mod version not released yet becomes a zip on a GitHub Release tagged
<id>-v<version>, and each mod gets an Issue (label "mod") that is its page for comments and 👍 likes.

Every mod is checked again here, with main's own tools, before anything is published.
"""

from __future__ import annotations

import io
import re
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .github import GitHub
from .rules import Config, ModReport, check_mod, sha256_bytes

BOT = "github-actions[bot]"
TAG = re.compile(r"^(?P<id>[a-z0-9][a-z0-9-]{1,46}[a-z0-9])-v(?P<version>\d+\.\d+\.\d+)$")
MARKER = re.compile(r"<!-- dodo-mod-id: ([a-z0-9][a-z0-9-]{1,46}[a-z0-9]) -->")
SHA_LINE = re.compile(r"^SHA-256: `([0-9a-f]{64})`$", re.MULTILINE)
_FIXED_TIME = (1980, 1, 1, 0, 0, 0)


def zip_name(mod_id: str, version: str) -> str:
    return f"{mod_id}-{version}.zip"


def build_zip(folder: Path, report: ModReport) -> bytes:
    """The mod as a zip: <id>/mod.json and its files, sorted, stored, with fixed dates: the same files give the same
    bytes, so a re-run publishes nothing new."""
    mod_id = folder.name
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_STORED) as z:
        for rel in ["mod.json"] + sorted(f["path"] for f in report.files):
            info = zipfile.ZipInfo(f"{mod_id}/{rel}", date_time=_FIXED_TIME)
            info.external_attr = 0o644 << 16
            info.create_system = 3
            z.writestr(info, (folder / rel).read_bytes())
    return buf.getvalue()


def safe_text(s: str, limit: int = 1000) -> str:
    """User text for an issue or release body: no mentions that ping people, no HTML."""
    s = s[:limit].replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return re.sub(r"@(?=[A-Za-z0-9])", "@&#8203;", s)


def issue_title(manifest: dict[str, Any]) -> str:
    return f"[Mod] {manifest['name']} ({manifest['id']})"


def issue_body(manifest: dict[str, Any], config: Config, release_url: str | None) -> str:
    a = manifest["author"]
    lines = [
        f"<!-- dodo-mod-id: {manifest['id']} -->",
        f"## {safe_text(manifest['name'], 60)}",
        "",
        f"By **{safe_text(a['name'], 60)}** (`{a['github']}`) · kind **{manifest['kind']}** · version "
        f"**{manifest['version']}** · licence `{safe_text(manifest['license'], 64)}`",
        "",
        "> " + safe_text(manifest["description"]).replace("\n", "\n> "),
        "",
    ]
    if manifest["kind"] == "link":
        lines.append(
            f"This mod is hosted by its author, not by the store: {safe_text(manifest['external_url'], 300)}. "
            "The store hasn't checked those files."
        )
    elif release_url:
        lines.append(f"**Download:** {release_url} (or install it from the Project Dodo launcher: Mods → Mod Store)")
    lines += [
        "",
        "---",
        "👍 **Like this mod** by adding a 👍 reaction to this post (you need a GitHub account). Comments, questions "
        "and bug reports for the author are welcome below.",
        "",
        f"Mod folder: https://github.com/{config.repository}/tree/main/mods/{manifest['id']}",
    ]
    return "\n".join(lines)


def release_body(manifest: dict[str, Any], sha: str, size: int) -> str:
    lines = [
        f"**{safe_text(manifest['name'], 60)}** {manifest['version']} by {safe_text(manifest['author']['name'], 60)}",
        "",
        safe_text(manifest["description"]),
        "",
    ]
    if manifest.get("changelog"):
        lines += ["### What changed", "", safe_text(manifest["changelog"], 2000), ""]
    lines += [f"SHA-256: `{sha}`", f"Size: {size} bytes", f"Game version: {manifest['game_version']}",
              f"Needs Project Dodo {manifest['min_dodo_version']} or newer.", f"Licence: `{safe_text(manifest['license'], 64)}`"]
    return "\n".join(lines)


def mod_issues(gh: GitHub, label: str) -> dict[str, dict[str, Any]]:
    """The store's own issue of each mod (made by the workflow, with the id marker), the oldest if several."""
    out: dict[str, dict[str, Any]] = {}
    for issue in gh.issues_with_label(label):
        if (issue.get("user") or {}).get("login") != BOT:
            continue  # only the store's own: anyone may write the marker in an issue
        m = MARKER.search(issue.get("body") or "")
        if m and (m[1] not in out or issue["number"] < out[m[1]]["number"]):
            out[m[1]] = issue
    return out


@dataclass
class PublishResult:
    published: list[str] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    issues: dict[str, int] = field(default_factory=dict)

    def markdown(self) -> str:
        lines = ["## Publish"]
        for p in self.published:
            lines.append(f"- 📦 published {p}")
        for e in self.errors:
            lines.append(f"- ❌ {e}")
        if self.skipped:
            lines.append(f"- {len(self.skipped)} mod(s) already published, nothing new")
        return "\n".join(lines) + "\n"


def publish(root: Path, config: Config, mod_schema: dict[str, Any], gh: GitHub, commit: str) -> PublishResult:
    res = PublishResult()
    gh.ensure_label(config.mod_label, "78c36a", "A mod's page: comments and 👍 likes")
    releases = {r["tag_name"]: r for r in gh.releases()}
    issues = mod_issues(gh, config.mod_label)
    for folder in sorted(p for p in (root / "mods").iterdir() if p.is_dir() and not p.is_symlink()):
        report = check_mod(folder, config, mod_schema)
        if not report.ok or not report.manifest:
            res.errors.append(f"{folder.name}: not published, it breaks the rules: " + "; ".join(report.errors[:5]))
            continue
        m = report.manifest
        tag = f"{m['id']}-v{m['version']}"
        name = zip_name(m["id"], m["version"])
        data = build_zip(folder, report)
        sha = sha256_bytes(data)
        release = releases.get(tag)
        if release is None:
            release = gh.create_release(tag, commit, f"{m['name']} {m['version']}", release_body(m, sha, len(data)))
            release["assets"] = []
            releases[tag] = release
        asset = next((a for a in release.get("assets", []) if a.get("name") == name), None)
        if asset is None:
            gh.upload_asset(release, name, data)
            res.published.append(f"{m['id']} {m['version']}")
        else:
            digest = str(asset.get("digest") or "")
            listed = SHA_LINE.search(release.get("body") or "")
            known = digest[7:] if digest.startswith("sha256:") else (listed[1] if listed else "")
            if known and known != sha:
                res.errors.append(
                    f"{m['id']}: version {m['version']} is already published with other files; raise its version "
                    "to publish the change"
                )
            else:
                res.skipped.append(m["id"])
        issue = issues.get(m["id"])
        body = issue_body(m, config, release.get("html_url"))
        title = issue_title(m)
        if issue is None:
            issue = gh.create_issue(title, body, [config.mod_label])
            issues[m["id"]] = issue
        elif issue.get("body") != body or issue.get("title") != title:
            gh.update_issue(issue["number"], title=title, body=body)
        res.issues[m["id"]] = int(issue["number"])
    # A mod taken out of mods/ (by its author or a takedown): its page is closed, its comments kept.
    for mod_id, issue in issues.items():
        if mod_id not in res.issues and issue.get("state") == "open" and not (root / "mods" / mod_id).exists():
            gh.update_issue(issue["number"], state="closed", state_reason="not_planned")
            res.published.append(f"{mod_id}: removed from the store, its page closed")
    return res
