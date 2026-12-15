#!/usr/bin/env python3
"""The store's command line (Python 3.10+, standard library only).

  store.py check mods/<id> [...]           check mod folders as the pull request check does; prints the "files" list
  store.py review --base DIR --head DIR --author LOGIN [--summary FILE]
                                           the pull request check: DIR are the base branch and the pull request
  store.py publish --root DIR              (workflow) releases and issues for new mod versions
  store.py index --root DIR --out DIR      (workflow) index.json and the Pages site
  store.py automerge --sha SHA --head-repo O/N --head-branch B
                                           (workflow) merge the checked mod pull request, if it may be
  store.py set-repo OWNER/NAME             rename the store everywhere (store.json, docs, templates)

publish, index and automerge read GITHUB_TOKEN, GITHUB_REPOSITORY and GITHUB_API_URL (publish also GITHUB_SHA) from
the environment.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from dodostore.automerge import run as automerge_run  # noqa: E402
from dodostore.github import GitHub  # noqa: E402
from dodostore.index import build_index, write_site  # noqa: E402
from dodostore.publish import publish  # noqa: E402
from dodostore.review import review_pull_request, summary_markdown  # noqa: E402
from dodostore.rules import check_mod, load_config  # noqa: E402

TOOLS = Path(__file__).resolve().parent
REPO = TOOLS.parent


def load(root: Path):
    config = load_config(root / "store.json")
    schema = json.loads((root / "schema" / "mod.schema.json").read_text(encoding="utf-8"))
    return config, schema


def append_summary(text: str, path: str | None) -> None:
    target = path or os.environ.get("GITHUB_STEP_SUMMARY")
    if target:
        with open(target, "a", encoding="utf-8") as f:
            f.write(text + "\n")


def set_output(name: str, value: str) -> None:
    target = os.environ.get("GITHUB_OUTPUT")
    if target:
        with open(target, "a", encoding="utf-8") as f:
            f.write(f"{name}={value}\n")


def github() -> GitHub:
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    token = os.environ.get("GITHUB_TOKEN", "")
    if not repo or not token:
        sys.exit("GITHUB_REPOSITORY and GITHUB_TOKEN are needed")
    return GitHub(token, repo, api=os.environ.get("GITHUB_API_URL", "https://api.github.com"))


def cmd_check(args) -> int:
    config, schema = load(REPO)
    bad = 0
    for d in args.folders:
        rep = check_mod(Path(d), config, schema)
        print(f"== {d}: {'ok' if rep.ok else 'needs fixing'}")
        for e in rep.errors:
            print(f"  - {e}")
        print(rep.files_block())
        bad |= not rep.ok
    return 1 if bad else 0


def cmd_review(args) -> int:
    # The rules come from the trusted base branch (this file's own checkout), the files from the pull request.
    config, schema = load(REPO)
    rev = review_pull_request(Path(args.base), Path(args.head), args.author, config, schema)
    text = summary_markdown(rev)
    print(text)
    append_summary(text, args.summary)
    set_output("ok", "true" if rev.ok else "false")
    set_output("mods", ",".join(c.mod_id for c in rev.changes))
    return 0 if rev.ok else 1


def cmd_publish(args) -> int:
    root = Path(args.root)
    config, schema = load(root)
    res = publish(root, config, schema, github(), os.environ.get("GITHUB_SHA", "main"))
    text = res.markdown()
    print(text)
    append_summary(text, None)
    return 1 if res.errors else 0


def cmd_automerge(args) -> int:
    text, failed = automerge_run(github(), args.sha, args.head_repo, args.head_branch)
    print(text)
    append_summary(f"## Auto-merge\n\n{text}\n", None)
    return 1 if failed else 0


def cmd_index(args) -> int:
    root, out = Path(args.root), Path(args.out)
    config, schema = load(root)
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    gh = github()
    index = build_index(root, config, schema, gh, site=out)
    write_site(out, index, root / "site")
    (out / "schema").mkdir(exist_ok=True)
    for p in (root / "schema").glob("*.json"):
        shutil.copyfile(p, out / "schema" / p.name)
    text = f"## Index\n\n{len(index['mods'])} mod(s), {gh.requests} GitHub request(s).\n"
    print(text)
    append_summary(text, None)
    return 0


def cmd_set_repo(args) -> int:
    if not re.fullmatch(r"[A-Za-z0-9-]+/[A-Za-z0-9_.-]+", args.repo):
        sys.exit("give OWNER/NAME")
    config = json.loads((REPO / "store.json").read_text(encoding="utf-8"))
    old = config["repository"]
    old_owner, old_name = old.split("/")
    owner, name = args.repo.split("/")
    old_pages = f"https://{old_owner.lower()}.github.io/{old_name}/"
    new_pages = f"https://{owner.lower()}.github.io/{name}/"
    changed = []
    for p in sorted(REPO.rglob("*")):
        if ".git" in p.parts or not p.is_file() or p.suffix not in (".md", ".json", ".yml", ".html"):
            continue
        if p.is_relative_to(REPO / "mods"):
            continue
        text = p.read_text(encoding="utf-8")
        new = text.replace(old_pages, new_pages).replace(old, args.repo)
        if new != text:
            p.write_text(new, encoding="utf-8")
            changed.append(str(p.relative_to(REPO)))
    print(f"{old} -> {args.repo}: " + (", ".join(changed) or "nothing to change"))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("folders", nargs="+")
    r = sub.add_parser("review")
    r.add_argument("--base", required=True)
    r.add_argument("--head", required=True)
    r.add_argument("--author", required=True)
    r.add_argument("--summary")
    p = sub.add_parser("publish")
    p.add_argument("--root", default=str(REPO))
    i = sub.add_parser("index")
    i.add_argument("--root", default=str(REPO))
    i.add_argument("--out", required=True)
    a = sub.add_parser("automerge")
    a.add_argument("--sha", required=True)
    a.add_argument("--head-repo", required=True)
    a.add_argument("--head-branch", required=True)
    s = sub.add_parser("set-repo")
    s.add_argument("repo")
    args = ap.parse_args()
    return {"check": cmd_check, "review": cmd_review, "publish": cmd_publish, "index": cmd_index,
            "set-repo": cmd_set_repo, "automerge": cmd_automerge}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
