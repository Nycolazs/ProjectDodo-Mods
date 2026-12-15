"""The check of a pull request: what it changes (the base branch against the pull request merged into it), who may
change it, and every rule of each mod it touches.

The workflow checks the two trees out side by side and runs this from the base branch's copy of the tools: a pull
request can change the files it submits, not the rules they are checked with.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .rules import Config, ModReport, check_mod, parse_json
from .semver import is_newer

SKIP_DIRS = {".git"}


def tree_files(root: Path) -> dict[str, Path]:
    """Every file (or link) under root, by its '/' path, without .git."""
    out: dict[str, Path] = {}
    for p in root.rglob("*"):
        rel = p.relative_to(root)
        if rel.parts and rel.parts[0] in SKIP_DIRS:
            continue
        if p.is_symlink() or p.is_file():
            out[rel.as_posix()] = p
    return out


def _same(a: Path, b: Path) -> bool:
    if a.is_symlink() or b.is_symlink():
        return a.is_symlink() and b.is_symlink() and a.readlink() == b.readlink()
    return a.read_bytes() == b.read_bytes()


def changed_paths(base: Path, head: Path) -> list[str]:
    """The paths added, changed or removed from base to head, sorted."""
    a, b = tree_files(base), tree_files(head)
    out = [p for p in a.keys() | b.keys() if p not in a or p not in b or not _same(a[p], b[p])]
    return sorted(out)


def read_manifest(folder: Path) -> dict[str, Any] | None:
    try:
        doc = parse_json((folder / "mod.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return doc if isinstance(doc, dict) else None


def owners(manifest: dict[str, Any] | None) -> set[str]:
    """The logins that may update a mod: its author and collaborators (lowercase)."""
    if not manifest:
        return set()
    out = set()
    author = manifest.get("author")
    if isinstance(author, dict) and isinstance(author.get("github"), str):
        out.add(author["github"].lower())
    for c in manifest.get("collaborators") or []:
        if isinstance(c, str):
            out.add(c.lower())
    return out


@dataclass
class ModChange:
    mod_id: str
    action: str  # "new", "update" or "remove"
    report: ModReport | None
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    old_version: str | None = None

    @property
    def ok(self) -> bool:
        return not self.errors and (self.report is None or self.report.ok)


@dataclass
class Review:
    author: str
    changes: list[ModChange] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors and all(c.ok for c in self.changes)


def review_pull_request(base: Path, head: Path, author: str, config: Config, mod_schema: dict[str, Any]) -> Review:
    rev = Review(author=author)
    maintainer = config.is_maintainer(author)
    paths = changed_paths(base, head)
    if not paths:
        rev.errors.append("This pull request changes nothing.")
        return rev
    touched: dict[str, None] = {}
    for p in paths:
        parts = p.split("/")
        if len(parts) >= 3 and parts[0] == "mods":
            touched.setdefault(parts[1], None)
        elif maintainer:
            rev.warnings.append(f"`{p}` is a store file, not a mod: a maintainer must review this change by hand.")
        else:
            rev.errors.append(
                f"`{p}`: a mod submission can only add or change files inside `mods/<your-mod-id>/`. "
                "Changes to the store itself are for maintainers."
            )

    for mod_id in touched:
        old_dir, new_dir = base / "mods" / mod_id, head / "mods" / mod_id
        old = read_manifest(old_dir) if (old_dir / "mod.json").is_file() else None
        existed = old_dir.is_dir()
        if not new_dir.exists():
            ch = ModChange(mod_id, "remove", None)
            if not (maintainer or author.lower() in owners(old)):
                ch.errors.append("Only the mod's author, its collaborators or a maintainer can remove it.")
            rev.changes.append(ch)
            continue
        report = check_mod(new_dir, config, mod_schema)
        ch = ModChange(mod_id, "update" if existed else "new", report)
        new = report.manifest or {}
        new_author = (new.get("author") or {}).get("github") if isinstance(new.get("author"), dict) else None
        if not existed:
            if isinstance(new_author, str) and new_author.lower() != author.lower():
                if maintainer:
                    ch.warnings.append(
                        f"A maintainer submits this mod for @{new_author}: check that they asked for it (an issue)."
                    )
                else:
                    ch.errors.append(
                        f"`author.github` is `{new_author}`, but you are `{author}`. Put your own GitHub login there."
                    )
        else:
            ch.old_version = str(old.get("version")) if old else None
            allowed = owners(old)
            if not (maintainer or author.lower() in allowed):
                who = ", ".join(sorted(allowed)) or "nobody"
                ch.errors.append(
                    f"This mod belongs to {who}. Only its author, its collaborators or a maintainer can update it."
                )
            old_author = (old or {}).get("author", {}).get("github") if isinstance((old or {}).get("author"), dict) else None
            if (
                isinstance(old_author, str)
                and isinstance(new_author, str)
                and old_author.lower() != new_author.lower()
                and not maintainer
            ):
                ch.errors.append("`author.github` can't change in an update (ask a maintainer to move a mod).")
            if old and report.manifest and not is_newer(str(new.get("version")), str(old.get("version"))):
                ch.errors.append(
                    f"Raise `version`: it is `{new.get('version')}` and the published one is `{old.get('version')}`. "
                    "Every change needs a higher version, for example "
                    f"`{_next_patch(str(old.get('version')))}`."
                )
        rev.changes.append(ch)
    return rev


def _next_patch(v: str) -> str:
    parts = v.split(".")
    if len(parts) == 3 and all(p.isdigit() for p in parts):
        return f"{parts[0]}.{parts[1]}.{int(parts[2]) + 1}"
    return "1.0.1"


def summary_markdown(rev: Review) -> str:
    """The job summary: what passed, what to fix, and the "files" block to paste when the hashes are off."""
    lines = []
    if rev.ok:
        lines.append("## ✅ Mod check passed")
        lines.append("")
        lines.append(
            "If your pull request only adds or updates your mod's folder, it is merged by itself in a few minutes; "
            "Luau scripts, link mods and removals wait for a maintainer. Thank you for sharing your mod!"
        )
    else:
        lines.append("## ❌ Mod check: some things need fixing")
        lines.append("")
        lines.append(
            "Edit the files in your pull request (the same branch) and this check runs again by itself. "
            "Stuck? Ask in the pull request; a maintainer will help."
        )
    lines.append("")
    for e in rev.errors:
        lines.append(f"- ❌ {e}")
    for w in rev.warnings:
        lines.append(f"- ⚠️ {w}")
    for ch in rev.changes:
        rep = ch.report
        name = (rep.manifest or {}).get("name") if rep and rep.manifest else None
        title = f"`{ch.mod_id}`" + (f" ({name})" if isinstance(name, str) else "")
        verb = {"new": "new mod", "update": f"update from {ch.old_version}", "remove": "removal"}[ch.action]
        mark = "✅" if ch.ok else "❌"
        lines.append("")
        lines.append(f"### {mark} {title}: {verb}")
        if rep and rep.manifest:
            lines.append("")
            lines.append(
                f"Kind **{rep.manifest.get('kind')}**, version **{rep.manifest.get('version')}**, "
                f"{len(rep.files)} file(s), {rep.total_bytes} bytes."
            )
        problems = ch.errors + (rep.errors if rep else [])
        if problems:
            lines.append("")
        for e in problems:
            lines.append(f"- ❌ {e}")
        for w in ch.warnings + (rep.warnings if rep else []):
            lines.append(f"- ⚠️ {w}")
        if rep and any("files" in e or "sha256" in e for e in rep.errors) and rep.files is not None:
            lines.append("")
            lines.append("Replace the `\"files\"` list in `mod.json` with this one (it lists every file and its SHA-256):")
            lines.append("")
            lines.append("```json")
            block = json.dumps(rep.files, indent=2)
            lines.append(f'"files": {block}')
            lines.append("```")
    lines.append("")
    return "\n".join(lines)
