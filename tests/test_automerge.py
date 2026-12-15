import base64
import json
import unittest

import helpers  # noqa: F401  (puts tools/ on the path)
from dodostore.automerge import MARK, NEEDS_REVIEW, decide, is_script, run
from dodostore.github import GitHubError

SHA = "a" * 40
REPO, BRANCH = "someone/ProjectDodo-Mods", "add-cozy"


def f(name, prev=None, status="added"):
    d = {"filename": name, "status": status}
    if prev:
        d["previous_filename"] = prev
    return d


class DecideTest(unittest.TestCase):
    def test_one_data_mod_is_merged(self):
        d = decide([f("mods/cozy-greetings/mod.json"), f("mods/cozy-greetings/NookKit/Message/a.json")],
                   ("nookkit", ""))
        self.assertTrue(d.merge)
        self.assertEqual(d.mod_id, "cozy-greetings")

    def test_scripts_wait(self):
        for name in ("mods/weather/scripts/main.luau", "mods/weather/x/helper.LUAU", "mods/weather/scripts/data.json"):
            d = decide([f("mods/weather/mod.json"), f(name)])
            self.assertFalse(d.merge, name)
            self.assertIn("Luau", d.reason)

    def test_link_mods_wait_new_or_on_main(self):
        self.assertFalse(decide([f("mods/a/mod.json")], ("link", "")).merge)
        self.assertFalse(decide([f("mods/a/mod.json", status="modified")], ("nookkit", "link")).merge)

    def test_a_removed_mod_waits(self):
        self.assertFalse(decide([f("mods/a/mod.json", status="removed"), f("mods/a/x.json", status="removed")]).merge)

    def test_outside_a_mod_waits_without_echoing_the_name(self):
        for name in (".github/workflows/check.yml", "tools/store.py", "store.json", "mods/README.md",
                     "mods/a/../../store.json", "mods/Bad_Id/mod.json", "x` @someone [a](https://e.x) `y"):
            d = decide([f("mods/a/mod.json"), f(name)])
            self.assertFalse(d.merge, name)
            self.assertNotIn("@", d.reason)
            self.assertNotIn("`", d.reason)

    def test_a_rename_from_outside_waits(self):
        self.assertFalse(decide([f("mods/a/mod.json", prev="tools/x.py", status="renamed")]).merge)

    def test_two_mods_or_none_wait(self):
        self.assertFalse(decide([f("mods/a/mod.json"), f("mods/b/mod.json")]).merge)
        self.assertFalse(decide([]).merge)

    def test_is_script(self):
        self.assertTrue(is_script("mods/a/scripts/main.luau"))
        self.assertFalse(is_script("mods/a/NookKit/Message/scripts.json"))
        self.assertFalse(is_script("mods/scripts/mod.json"))  # a mod whose id is "scripts"


class Resp:
    def __init__(self, status=200, data=None):
        self.status, self.data = status, data

    def json(self):
        return self.data


class FakeGH:
    def __init__(self, pulls, files, comments=(), kinds=None, merge_errors=()):
        self.pulls, self.files, self.comments, self.calls = pulls, files, list(comments), []
        self.kinds = kinds or {}  # ref -> kind ("" = no mod.json there)
        self.merge_errors = list(merge_errors)

    def url(self, path, params=None):
        return path

    def paginate(self, path, params=None, limit_pages=200):
        if path == "/pulls":
            return iter(self.pulls)
        if path.endswith("/files"):
            return iter(self.files)
        return iter(self.comments)

    def get(self, path, params=None, ok=(200,)):
        kind = self.kinds.get(params["ref"], "nookkit")
        if not kind:
            return Resp(404)
        raw = kind if kind == "{not json" else json.dumps({"kind": kind})
        return Resp(200, {"content": base64.b64encode(raw.encode()).decode()})

    def ensure_label(self, *a):
        self.calls.append(("label", a[0]))

    def request(self, method, url, body=None, **kw):
        self.calls.append((method, url, body))
        if method == "PUT" and url.endswith("/merge") and self.merge_errors:
            raise self.merge_errors.pop(0)
        if url.endswith("/reviews"):
            return Resp(200, {"id": 99})
        return Resp(200, {})


def pr(**kw):
    return {"number": 7, "title": "Add cozy", "labels": [],
            "head": {"sha": SHA, "ref": BRANCH, "repo": {"full_name": REPO}}, **kw}


def no_sleep(_):
    pass


class RunTest(unittest.TestCase):
    def go(self, gh):
        return run(gh, SHA, REPO, BRANCH, sleep=no_sleep)

    def test_merges_and_publishes(self):
        gh = FakeGH([pr()], [f("mods/cozy/mod.json")])
        out, failed = self.go(gh)
        self.assertIn("merged", out)
        self.assertFalse(failed)
        methods = [(c[0], c[1]) for c in gh.calls]
        self.assertEqual(methods, [("POST", "/pulls/7/reviews"), ("PUT", "/pulls/7/merge"),
                                   ("POST", "/actions/workflows/publish.yml/dispatches")])
        self.assertEqual(gh.calls[1][2]["sha"], SHA)  # pinned to the checked commit

    def test_link_mod_waits(self):
        gh = FakeGH([pr()], [f("mods/cozy/mod.json")], kinds={SHA: "link"})
        out, _ = self.go(gh)
        self.assertIn("link mod", out)
        self.assertFalse(any(c[0] == "PUT" for c in gh.calls))

    def test_unreadable_mod_json_waits(self):
        gh = FakeGH([pr()], [f("mods/cozy/mod.json")], kinds={SHA: "{not json"})
        self.assertIn("can't be read", self.go(gh)[0])

    def test_head_mod_json_missing_waits(self):
        gh = FakeGH([pr()], [f("mods/cozy/mod.json")], kinds={SHA: "", "main": ""})
        self.assertIn("can't be read", self.go(gh)[0])
        self.assertFalse(any(c[0] == "PUT" for c in gh.calls))

    def test_one_comment_edited_not_repeated(self):
        gh = FakeGH([pr()], [f("mods/w/scripts/main.luau")])
        self.go(gh)
        self.assertIn(("label", NEEDS_REVIEW), gh.calls)
        posted = [c for c in gh.calls if c[0] == "POST" and c[1] == "/issues/7/comments"]
        self.assertEqual(len(posted), 1)
        old = {"id": 5, "body": f"{MARK}\nsomething else", "user": {"login": "github-actions[bot]"}}
        gh2 = FakeGH([pr()], [f("mods/w/scripts/main.luau")], comments=[old])
        self.go(gh2)
        self.assertFalse(any(c[1] == "/issues/7/comments" for c in gh2.calls))
        self.assertTrue(any(c[0] == "PATCH" and c[1] == "/issues/comments/5" for c in gh2.calls))
        same = {"id": 5, "body": posted[0][2]["body"], "user": {"login": "github-actions[bot]"}}
        gh3 = FakeGH([pr()], [f("mods/w/scripts/main.luau")], comments=[same])
        self.go(gh3)
        self.assertFalse(any(c[0] in ("PATCH",) or c[1] == "/issues/7/comments" for c in gh3.calls))

    def test_main_moved_is_tried_again(self):
        gh = FakeGH([pr()], [f("mods/cozy/mod.json")],
                    merge_errors=[GitHubError(405, "Base branch was modified. Review and try the merge again.")])
        out, failed = self.go(gh)
        self.assertIn("merged", out)
        self.assertFalse(failed)

    def test_conflict_fails_loudly_and_withdraws_the_approval(self):
        gh = FakeGH([pr()], [f("mods/cozy/mod.json")], merge_errors=[GitHubError(405, "Pull Request is not mergeable")])
        out, failed = self.go(gh)
        self.assertTrue(failed)
        self.assertTrue(any(c[1] == "/pulls/7/reviews/99/dismissals" for c in gh.calls))
        self.assertIn(("label", NEEDS_REVIEW), gh.calls)
        self.assertFalse(any("dispatches" in c[1] for c in gh.calls))

    def test_a_newer_commit_is_quiet(self):
        gh = FakeGH([pr()], [f("mods/cozy/mod.json")], merge_errors=[GitHubError(409, "Head branch was modified")])
        out, failed = self.go(gh)
        self.assertFalse(failed)
        self.assertIn("newer commit", out)
        self.assertNotIn(("label", NEEDS_REVIEW), gh.calls)

    def test_left_alone(self):
        for p, files, why in ((pr(draft=True), [f("mods/c/mod.json")], "draft"),
                              (pr(labels=[{"name": "hold"}]), [f("mods/c/mod.json")], "on hold"),
                              (pr(), [f("docs/RULES.md")], "changes no mod")):
            gh = FakeGH([p], files)
            self.assertIn(why, self.go(gh)[0])
            self.assertEqual(gh.calls, [])

    def test_only_the_checked_fork_and_branch(self):
        other = pr()
        other["head"] = {"sha": SHA, "ref": "copy", "repo": {"full_name": "other/ProjectDodo-Mods"}}
        gh = FakeGH([other], [f("mods/cozy/mod.json")])
        self.assertIn("no open pull request", self.go(gh)[0])
        self.assertTrue(run(gh, "main", REPO, BRANCH)[1])


if __name__ == "__main__":
    unittest.main()
