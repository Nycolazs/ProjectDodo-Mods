"""index.json: every published mod with its downloads (GitHub's download_count of its release assets, all versions
summed), its likes (👍 reactions on its issue), its zip (URL, SHA-256, size) and its thumbnail on Pages.

Two list calls cover the whole store (releases and the "mod" issues, 100 a page): the hourly run stays far below
GITHUB_TOKEN's 1000 requests an hour.
"""

from __future__ import annotations

import json
import shutil
import time
from pathlib import Path
from typing import Any

from .github import GitHub
from .publish import SHA_LINE, TAG, mod_issues, zip_name
from .rules import Config, check_mod
from .semver import parse_version

FORMAT = 1
# The fields of mod.json the index repeats as they are.
COPIED = ("id", "name", "author", "version", "description", "tags", "kind", "game_version", "min_dodo_version",
          "license", "homepage", "external_url", "changelog")


def iso(t: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))


def build_index(root: Path, config: Config, mod_schema: dict[str, Any], gh: GitHub, now: float | None = None,
                site: Path | None = None) -> dict[str, Any]:
    """The index of the mods in root/mods that have a release; their thumbnails copied into site/thumbs/."""
    releases_by_mod: dict[str, list[dict[str, Any]]] = {}
    for r in gh.releases():
        if r.get("draft"):
            continue
        m = TAG.match(r.get("tag_name") or "")
        if m:
            releases_by_mod.setdefault(m["id"], []).append(r)
    issues = mod_issues(gh, config.mod_label)
    mods = []
    for folder in sorted(p for p in (root / "mods").iterdir() if p.is_dir() and not p.is_symlink()):
        report = check_mod(folder, config, mod_schema)
        if not report.ok or not report.manifest:
            continue
        man = report.manifest
        tag = f"{man['id']}-v{man['version']}"
        rels = releases_by_mod.get(man["id"], [])
        release = next((r for r in rels if r.get("tag_name") == tag), None)
        name = zip_name(man["id"], man["version"])
        asset = next((a for a in (release or {}).get("assets", []) if a.get("name") == name), None)
        if release is None or asset is None:
            continue  # not published yet (the publish workflow runs first)
        digest = str(asset.get("digest") or "")
        listed = SHA_LINE.search(release.get("body") or "")
        sha = digest[7:] if digest.startswith("sha256:") else (listed[1] if listed else "")
        if len(sha) != 64:
            continue
        entry: dict[str, Any] = {k: man[k] for k in COPIED if k in man}
        entry["tags"] = man.get("tags", [])
        entry["files"] = [{"path": f["path"], "sha256": f["sha256"]} for f in report.files]
        entry["downloads"] = sum(int(a.get("download_count") or 0) for r in rels for a in r.get("assets", []))
        issue = issues.get(man["id"])
        entry["likes"] = int(((issue or {}).get("reactions") or {}).get("+1") or 0)
        entry["issue_url"] = (issue or {}).get("html_url", "")
        entry["issue_number"] = (issue or {}).get("number", 0)
        entry["comments"] = int((issue or {}).get("comments") or 0)
        entry["release_url"] = release.get("html_url", "")
        entry["zip_url"] = asset.get("browser_download_url", "")
        entry["zip_sha256"] = sha
        entry["zip_size"] = int(asset.get("size") or 0)
        entry["updated_at"] = release.get("published_at") or release.get("created_at") or ""
        first = min(rels, key=lambda r: parse_version(TAG.match(r["tag_name"])["version"]) or (0, 0, 0))
        entry["created_at"] = first.get("published_at") or first.get("created_at") or entry["updated_at"]
        entry["thumbnail_url"] = ""
        thumb = man.get("thumbnail")
        if thumb and (folder / thumb).is_file():
            ext = thumb.rsplit(".", 1)[1]
            rel = f"thumbs/{man['id']}-{man['version']}.{ext}"
            entry["thumbnail_url"] = config.pages_url + rel
            if site is not None:
                (site / "thumbs").mkdir(parents=True, exist_ok=True)
                shutil.copyfile(folder / thumb, site / rel)
        mods.append(entry)
    mods.sort(key=lambda e: (-e["likes"], -e["downloads"], e["id"]))
    return {
        "format": FORMAT,
        "store": config.name,
        "repository": config.repository,
        "game_version": config.game_version,
        "generated_at": iso(now if now is not None else time.time()),
        "mods": mods,
    }


def write_site(site: Path, index: dict[str, Any], page_dir: Path) -> None:
    """The Pages site: index.json, the human page (site/ in the repository) and the schema."""
    site.mkdir(parents=True, exist_ok=True)
    (site / "index.json").write_text(json.dumps(index, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (site / ".nojekyll").write_text("")
    for p in page_dir.iterdir():
        if p.is_file():
            shutil.copyfile(p, site / p.name)
