import io
import json
import shutil
import unittest
import zipfile

from helpers import CONFIG, ROOT, SCHEMA, FakeGitHub, TempDir, png, write_mod

from dodostore import schema as jsonschema
from dodostore.github import GitHub, GitHubError, RateLimited, Response, next_link
from dodostore.index import build_index, write_site
from dodostore.publish import build_zip, issue_body, publish, safe_text
from dodostore.rules import check_mod, sha256_bytes


class ClientTest(unittest.TestCase):
    def test_pagination(self):
        fake = FakeGitHub()
        for n in range(5):
            fake.releases.append({"id": n, "tag_name": f"m{n}-v1.0.0", "assets": []})
        gh = fake.client()
        self.assertEqual([r["id"] for r in gh.releases()], [0, 1, 2, 3, 4])
        self.assertEqual(len(fake.calls), 3)  # pages of 2

    def test_next_link(self):
        h = '<https://api.github.com/x?page=2>; rel="next", <https://api.github.com/x?page=5>; rel="last"'
        self.assertEqual(next_link(h), "https://api.github.com/x?page=2")
        self.assertIsNone(next_link('<https://api.github.com/x?page=1>; rel="prev"'))
        self.assertIsNone(next_link(None))

    def test_rate_limit_waits_for_reset(self):
        fake = FakeGitHub()
        fake.rate_limit_next = 2
        gh = fake.client()
        self.assertEqual(gh.releases(), [])
        self.assertEqual(fake.slept, [31.0, 31.0])

    def test_rate_limit_too_long(self):
        fake = FakeGitHub()
        fake.rate_limit_next = 1
        gh = fake.client()
        gh.max_wait = 10
        with self.assertRaises(RateLimited):
            gh.releases()

    def test_retry_after_and_server_errors(self):
        answers = [Response(429, {"retry-after": "7"}, b""), Response(502, {}, b""), Response(200, {}, b"[]")]
        slept = []
        gh = GitHub("t", "o/r", send=lambda req, t: answers.pop(0), sleep=slept.append)
        self.assertEqual(list(gh.paginate("/releases")), [])
        self.assertEqual(slept, [7.0, 2])

    def test_errors_raise(self):
        gh = GitHub("t", "o/r", send=lambda req, t: Response(404, {}, b"nope"), sleep=lambda s: None)
        with self.assertRaises(GitHubError):
            gh.get("/x")

    def test_token_stays_on_github(self):
        sent = []
        answers = [Response(200, {"link": '<https://evil.example/steal?page=2>; rel="next"'}, b"[]")]
        gh = GitHub("secret", "o/r", send=lambda req, t: sent.append(req) or answers.pop(0), sleep=lambda s: None)
        with self.assertRaises(GitHubError):
            list(gh.paginate("/releases"))
        self.assertEqual(len(sent), 1)
        with self.assertRaises(GitHubError):
            gh.upload_asset({"upload_url": "http://uploads.github.com/x{?name}"}, "a.zip", b"")
        with self.assertRaises(ValueError):
            GitHub("t", "o/r/../x")


class PublishIndexTest(unittest.TestCase):
    def setUp(self):
        self.tmp = TempDir()
        self.root = self.tmp.path / "repo"
        shutil.copytree(ROOT / "mods", self.root / "mods")
        shutil.copytree(ROOT / "site", self.root / "site")
        write_mod(self.root, "my-mod", files={"NookKit/Message/a.json": b'{"file":"F","messages":[]}',
                                              "thumbnail.png": png()})
        write_mod(self.root, "broken-mod", fix_hashes=False)
        self.fake = FakeGitHub()
        self.gh = self.fake.client()

    def tearDown(self):
        self.tmp.cleanup()

    def test_publish_then_index(self):
        res = publish(self.root, CONFIG, SCHEMA, self.gh, "abc123")
        self.assertEqual(sorted(res.published), ["battery-saver-preset 1.0.0", "my-mod 1.0.0", "title-version-note 1.0.0"])
        self.assertEqual(len(res.errors), 1)
        self.assertIn("broken-mod", res.errors[0])
        self.assertEqual(sorted(r["tag_name"] for r in self.fake.releases),
                         ["battery-saver-preset-v1.0.0", "my-mod-v1.0.0", "title-version-note-v1.0.0"])
        self.assertEqual(len(self.fake.issues), 3)
        self.assertIn("mod", self.fake.labels)
        self.assertTrue(all(i["labels"] == ["mod"] for i in self.fake.issues))

        # The zip: <id>/mod.json and the files, nothing else; the same bytes when built again.
        data = self.fake.uploaded["my-mod-1.0.0.zip"]
        names = zipfile.ZipFile(io.BytesIO(data)).namelist()
        self.assertEqual(names, ["my-mod/mod.json", "my-mod/NookKit/Message/a.json", "my-mod/thumbnail.png"])
        report = check_mod(self.root / "mods" / "my-mod", CONFIG, SCHEMA)
        self.assertEqual(build_zip(self.root / "mods" / "my-mod", report), data)

        # A second run publishes nothing and opens no new issue.
        calls = len(self.fake.calls)
        res = publish(self.root, CONFIG, SCHEMA, self.gh, "abc124")
        self.assertEqual(res.published, [])
        self.assertEqual(len(self.fake.issues), 3)
        self.assertLess(len(self.fake.calls) - calls, 10)

        # Likes and downloads.
        issue = next(i for i in self.fake.issues if "my-mod" in i["body"])
        issue["reactions"]["+1"] = 4
        rel = next(r for r in self.fake.releases if r["tag_name"] == "my-mod-v1.0.0")
        rel["assets"][0]["download_count"] = 10

        # Version 1.1.0: a new release; downloads of both versions summed.
        write_mod(self.root, "my-mod", files={"NookKit/Message/a.json": b'{"file":"G","messages":[]}',
                                              "thumbnail.png": png()}, version="1.1.0")
        publish(self.root, CONFIG, SCHEMA, self.gh, "abc125")
        rel2 = next(r for r in self.fake.releases if r["tag_name"] == "my-mod-v1.1.0")
        rel2["assets"][0]["download_count"] = 5
        self.assertIn("1.1.0", next(i for i in self.fake.issues if "my-mod" in i["body"])["body"])

        site = self.tmp.path / "site"
        index = build_index(self.root, CONFIG, SCHEMA, self.gh, now=0, site=site)
        write_site(site, index, self.root / "site")
        mods = {m["id"]: m for m in index["mods"]}
        self.assertEqual(set(mods), {"battery-saver-preset", "my-mod", "title-version-note"})
        m = mods["my-mod"]
        self.assertEqual((m["version"], m["likes"], m["downloads"]), ("1.1.0", 4, 15))
        self.assertEqual(index["mods"][0]["id"], "my-mod")  # most liked first
        self.assertEqual(m["zip_sha256"], sha256_bytes(self.fake.uploaded["my-mod-1.1.0.zip"]))
        self.assertEqual(m["zip_size"], len(self.fake.uploaded["my-mod-1.1.0.zip"]))
        self.assertTrue(m["zip_url"].endswith("/releases/download/my-mod-v1.1.0/my-mod-1.1.0.zip"))
        self.assertEqual(m["thumbnail_url"], CONFIG.pages_url + "thumbs/my-mod-1.1.0.png")
        self.assertTrue((site / "thumbs" / "my-mod-1.1.0.png").is_file())
        self.assertTrue(m["issue_url"].endswith(f"/issues/{m['issue_number']}"))
        self.assertEqual(m["updated_at"], rel2["published_at"])
        self.assertEqual(m["created_at"], rel["published_at"])
        self.assertEqual([f["path"] for f in m["files"]], ["NookKit/Message/a.json", "thumbnail.png"])
        self.assertEqual(json.loads((site / "index.json").read_text())["format"], 1)
        self.assertTrue((site / "index.html").is_file())
        self.assertEqual(index["generated_at"], "1970-01-01T00:00:00Z")
        index_schema = json.loads((ROOT / "schema" / "index.schema.json").read_text())
        self.assertEqual(jsonschema.validate(index, index_schema), [])

    def test_spoofed_issue_is_ignored(self):
        publish(self.root, CONFIG, SCHEMA, self.gh, "abc")
        # Someone else writes the marker of my-mod in an issue with many likes: not counted.
        self.fake.issues.insert(0, {"number": 99, "title": "x", "labels": ["mod"], "state": "open",
                                    "user": {"login": "mallory"}, "body": "<!-- dodo-mod-id: my-mod -->",
                                    "reactions": {"+1": 1000}, "html_url": "https://github.com/x/y/issues/99"})
        index = build_index(self.root, CONFIG, SCHEMA, self.gh, now=0)
        m = next(m for m in index["mods"] if m["id"] == "my-mod")
        self.assertEqual(m["likes"], 0)
        self.assertNotEqual(m["issue_number"], 99)

    def test_republished_version_with_other_files(self):
        publish(self.root, CONFIG, SCHEMA, self.gh, "abc")
        write_mod(self.root, "my-mod", files={"NookKit/Message/a.json": b'{"file":"Z","messages":[]}',
                                              "thumbnail.png": png()})
        res = publish(self.root, CONFIG, SCHEMA, self.gh, "abd")
        self.assertTrue(any("already published" in e for e in res.errors))

    def test_removed_mod_closes_its_issue(self):
        publish(self.root, CONFIG, SCHEMA, self.gh, "abc")
        shutil.rmtree(self.root / "mods" / "my-mod")
        publish(self.root, CONFIG, SCHEMA, self.gh, "abd")
        issue = next(i for i in self.fake.issues if "my-mod" in i["body"])
        self.assertEqual(issue["state"], "closed")
        index = build_index(self.root, CONFIG, SCHEMA, self.gh, now=0)
        self.assertNotIn("my-mod", [m["id"] for m in index["mods"]])

    def test_issue_text_is_safe(self):
        self.assertEqual(safe_text("hi @bob <script>"), "hi @&#8203;bob &lt;script&gt;")
        man = json.loads((ROOT / "mods/title-version-note/mod.json").read_text())
        man["description"] = "ping @everyone <img src=x>"
        body = issue_body(man, CONFIG, "https://github.com/x/y/releases/tag/t")
        self.assertNotIn("@everyone", body)
        self.assertNotIn("<img", body)
        self.assertIn("<!-- dodo-mod-id: title-version-note -->", body)


if __name__ == "__main__":
    unittest.main()
