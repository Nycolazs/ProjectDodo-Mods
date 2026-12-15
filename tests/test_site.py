"""The Pages site (site/): what it loads, its Content-Security-Policy, and that it never builds HTML from strings.
tests/fixtures/site-index.json is a sample index.json for previewing the page (mods of every kind, some hostile);
it must stay a valid index so the preview shows what the real one would."""

import json
import re
import unittest

from helpers import ROOT, TempDir

from dodostore import schema as jsonschema
from dodostore.index import write_site

SITE = ROOT / "site"
FILES = {"index.html", "store.css", "store.js", "theme.js", "dodo.svg", "dodo-bird.svg"}


class SiteTest(unittest.TestCase):
    def setUp(self):
        self.html = (SITE / "index.html").read_text(encoding="utf-8")
        self.scripts = {p.name: p.read_text(encoding="utf-8") for p in SITE.glob("*.js")}

    def test_write_site_copies_the_page(self):
        tmp = TempDir()
        try:
            write_site(tmp.path, {"format": 1, "generated_at": "", "mods": []}, SITE)
            self.assertTrue(FILES <= {p.name for p in tmp.path.iterdir()})
        finally:
            tmp.cleanup()

    def test_strict_content_security_policy(self):
        m = re.search(r'<meta http-equiv="Content-Security-Policy" content="([^"]+)">', self.html)
        self.assertIsNotNone(m)
        policy = {d.split()[0]: d.split()[1:] for d in m[1].split(";") if d.strip()}
        self.assertEqual(policy["default-src"], ["'none'"])
        for directive in ("script-src", "style-src", "img-src", "connect-src"):
            self.assertEqual(policy[directive], ["'self'"], directive)
        self.assertEqual(policy["base-uri"], ["'none'"])

    def test_nothing_inline_or_from_elsewhere(self):
        self.assertNotRegex(self.html, r"(?i)\son[a-z]+\s*=")  # event handler attributes
        self.assertNotRegex(self.html, r"(?i)\sstyle\s*=")
        self.assertNotRegex(self.html, r"(?i)<style")
        self.assertNotRegex(self.html, r"(?i)<script(?![^>]*\ssrc=)[^>]*>")  # every script is a file
        for tag in re.findall(r"<(?:script|link|img)\b[^>]*>", self.html):
            self.assertNotRegex(tag, r"(?:src|href)=\"(?:https?:)?//", tag)

    def test_no_html_from_strings(self):
        for name, js in self.scripts.items():
            for sink in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "new Function",
                         "setAttribute(\"on", "srcdoc", "createContextualFragment"):
                self.assertNotIn(sink, js, f"{name}: {sink}")

    def test_fixture_is_a_valid_index(self):
        fixture = json.loads((ROOT / "tests" / "fixtures" / "site-index.json").read_text(encoding="utf-8"))
        index_schema = json.loads((ROOT / "schema" / "index.schema.json").read_text(encoding="utf-8"))
        self.assertEqual(jsonschema.validate(fixture, index_schema), [])
        kinds = {m["kind"] for m in fixture["mods"]}
        self.assertEqual(kinds, {"nookkit", "luau", "config", "link"})
        text = json.dumps(fixture)
        self.assertIn("onerror=alert", text)
        self.assertIn("javascript:", text)


if __name__ == "__main__":
    unittest.main()
