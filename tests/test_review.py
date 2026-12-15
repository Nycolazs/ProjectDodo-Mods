import json
import shutil
import unittest

from helpers import CONFIG, PATCH, SCHEMA, TempDir, write_mod

from dodostore.review import changed_paths, review_pull_request, summary_markdown


class ReviewTest(unittest.TestCase):
    """A base tree (main) and a head tree (main with the pull request merged), as the workflow checks them out."""

    def setUp(self):
        self.tmp = TempDir()
        self.base = self.tmp.path / "base"
        self.head = self.tmp.path / "head"
        (self.base / "mods").mkdir(parents=True)
        (self.base / "README.md").write_text("store\n")
        write_mod(self.base, "existing-mod")

    def tearDown(self):
        self.tmp.cleanup()

    def fork(self):
        shutil.copytree(self.base, self.head)

    def review(self, author):
        return review_pull_request(self.base, self.head, author, CONFIG, SCHEMA)

    def test_new_mod_by_its_author(self):
        self.fork()
        write_mod(self.head, "new-mod", author={"github": "Bob", "name": "Bob"})
        rev = self.review("bob")
        self.assertTrue(rev.ok, summary_markdown(rev))
        self.assertEqual([(c.mod_id, c.action) for c in rev.changes], [("new-mod", "new")])
        self.assertIn("passed", summary_markdown(rev))

    def test_new_mod_in_someone_elses_name(self):
        self.fork()
        write_mod(self.head, "new-mod", author={"github": "carol", "name": "Carol"})
        rev = self.review("bob")
        self.assertFalse(rev.ok)
        self.assertIn("your own GitHub login", summary_markdown(rev))
        # A maintainer may submit for someone (from an issue), with a warning.
        rev = self.review("Nycolazs")
        self.assertTrue(rev.ok)
        self.assertTrue(rev.changes[0].warnings)

    def test_update_needs_owner_and_bump(self):
        self.fork()
        write_mod(self.head, "existing-mod", files={"NookKit/Message/hello.json": PATCH.replace("Hello", "Hi").encode()})
        rev = self.review("mallory")
        self.assertFalse(rev.ok)
        text = summary_markdown(rev)
        self.assertIn("belongs to alice", text)
        self.assertIn("Raise `version`", text)
        self.assertIn("1.0.1", text)
        rev = self.review("alice")
        self.assertFalse(rev.ok)  # still no version bump
        write_mod(self.head, "existing-mod", files={"NookKit/Message/hello.json": PATCH.replace("Hello", "Hi").encode()},
                  version="1.1.0")
        self.assertTrue(self.review("alice").ok)
        self.assertTrue(self.review("ALICE").ok)  # logins aren't case-sensitive
        self.assertTrue(self.review("nycolazs").ok)  # a maintainer
        self.assertFalse(self.review("mallory").ok)

    def test_collaborator_may_update(self):
        write_mod(self.base, "existing-mod", collaborators=["dave"])
        self.fork()
        write_mod(self.head, "existing-mod", collaborators=["dave"], version="1.0.1")
        self.assertTrue(self.review("dave").ok)

    def test_author_cannot_change_on_update(self):
        self.fork()
        write_mod(self.head, "existing-mod", author={"github": "eve", "name": "Eve"}, version="2.0.0")
        rev = self.review("alice")
        self.assertFalse(rev.ok)
        self.assertIn("can't change", summary_markdown(rev))

    def test_store_files_are_for_maintainers(self):
        self.fork()
        (self.head / "README.md").write_text("changed\n")
        (self.head / ".github").mkdir()
        (self.head / ".github" / "x.yml").write_text("on: push\n")
        rev = self.review("bob")
        self.assertFalse(rev.ok)
        self.assertEqual(len(rev.errors), 2)
        rev = self.review("Nycolazs")
        self.assertTrue(rev.ok)
        self.assertEqual(len(rev.warnings), 2)

    def test_removal(self):
        self.fork()
        shutil.rmtree(self.head / "mods" / "existing-mod")
        self.assertFalse(self.review("bob").ok)
        rev = self.review("alice")
        self.assertTrue(rev.ok)
        self.assertEqual(rev.changes[0].action, "remove")

    def test_hash_block_in_summary(self):
        self.fork()
        folder = write_mod(self.head, "new-mod", author={"github": "bob", "name": "Bob"}, fix_hashes=False)
        rev = self.review("bob")
        self.assertFalse(rev.ok)
        text = summary_markdown(rev)
        self.assertIn('"files": [', text)
        self.assertIn("NookKit/Message/hello.json", text)
        # Pasting the block fixes it.
        block = text.split("```json\n", 1)[1].split("```", 1)[0]
        man = json.loads((folder / "mod.json").read_text())
        man["files"] = json.loads("{" + block + "}")["files"]
        (folder / "mod.json").write_text(json.dumps(man))
        self.assertTrue(self.review("bob").ok)

    def test_nothing_changed(self):
        self.fork()
        self.assertFalse(self.review("alice").ok)

    def test_changed_paths(self):
        self.fork()
        (self.head / "mods" / "existing-mod" / "NookKit" / "Message" / "hello.json").write_text("x")
        (self.head / "README.md").unlink()
        self.assertEqual(changed_paths(self.base, self.head),
                         ["README.md", "mods/existing-mod/NookKit/Message/hello.json"])


if __name__ == "__main__":
    unittest.main()
