import json
import os
import shutil
import unittest

from helpers import CONFIG, PATCH, ROOT, SCHEMA, TempDir, png, write_mod

from dodostore import schema as jsonschema
from dodostore.rules import check_mod, check_path, image_size, parse_json
from dodostore.semver import is_newer, parse_version


class SchemaTest(unittest.TestCase):
    def test_subset(self):
        s = {"type": "object", "required": ["a"], "additionalProperties": False,
             "properties": {"a": {"type": "string", "pattern": "^x"}, "b": {"type": "array", "items": {"enum": [1, 2]},
                                                                         "uniqueItems": True, "maxItems": 2}}}
        self.assertEqual(jsonschema.validate({"a": "xy"}, s), [])
        self.assertTrue(jsonschema.validate({"a": "y"}, s))
        self.assertTrue(jsonschema.validate({}, s))
        self.assertTrue(jsonschema.validate({"a": "x", "c": 1}, s))
        self.assertTrue(jsonschema.validate({"a": "x", "b": [1, 1]}, s))
        self.assertTrue(jsonschema.validate({"a": "x", "b": [3]}, s))
        self.assertTrue(jsonschema.validate({"a": "x", "b": [1, 2, 1]}, s))
        self.assertTrue(jsonschema.validate(True, {"type": "integer"}))  # booleans aren't numbers
        self.assertEqual(jsonschema.validate(3, {"type": "integer", "minimum": 1, "maximum": 3}), [])

    def test_unknown_keyword_is_an_error(self):
        with self.assertRaises(jsonschema.SchemaError):
            jsonschema.validate(1, {"multipleOf": 2})

    def test_if_then(self):
        man = json.loads((ROOT / "mods/title-version-note/mod.json").read_text())
        man["kind"] = "link"
        self.assertTrue(any("external_url" in e for e in jsonschema.validate(man, SCHEMA)))
        man["external_url"] = "https://example.org/mod"
        self.assertEqual(jsonschema.validate(man, SCHEMA), [])
        man["external_url"] = "http://example.org/mod"
        self.assertTrue(jsonschema.validate(man, SCHEMA))

    def test_schema_fields(self):
        man = json.loads((ROOT / "mods/title-version-note/mod.json").read_text())
        for field, bad in [("id", "Bad_Id"), ("id", "a"), ("version", "1.0"), ("version", "01.0.0"),
                           ("game_version", "2.0.0"), ("kind", "romfs"), ("license", "MIT; rm -rf"),
                           ("author", {"github": "-bad", "name": "x"}), ("tags", ["UPPER"])]:
            m = dict(man)
            m[field] = bad
            self.assertTrue(jsonschema.validate(m, SCHEMA), f"{field}={bad!r} should fail")


class SemverTest(unittest.TestCase):
    def test_versions(self):
        self.assertEqual(parse_version("1.2.3"), (1, 2, 3))
        self.assertEqual(parse_version("v0.12.1"), (0, 12, 1))
        self.assertIsNone(parse_version("1.2"))
        self.assertIsNone(parse_version("1.2.3-beta"))
        self.assertTrue(is_newer("1.0.10", "1.0.9"))
        self.assertFalse(is_newer("1.0.0", "1.0.0"))
        self.assertFalse(is_newer("0.9.9", "1.0.0"))


class RulesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = TempDir()
        self.root = self.tmp.path

    def tearDown(self):
        self.tmp.cleanup()

    def errors(self, folder):
        errs = check_mod(folder, CONFIG, SCHEMA).errors
        self.assertFalse([e for e in errs if e.startswith("mod.json: id:")], "a test mod's id must be valid")
        return errs

    def test_luau_needs_main_and_only_scripts(self):
        luau = {"kind": "luau"}
        self.assertTrue(any("scripts/main.luau" in e for e in self.errors(
            write_mod(self.root, "lu-a", files={"scripts/helper.luau": b"x\n"}, **luau))))
        self.assertTrue(any("scripts/ only" in e for e in self.errors(
            write_mod(self.root, "lu-b", files={"scripts/main.luau": b"x\n", "config/x.ini": b"a=1\n"}, **luau))))
        self.assertEqual(self.errors(write_mod(self.root, "lu-c", files={"scripts/main.luau": b"x\n",
                                                                          "scripts/lib.luau": b"y\n"}, **luau)), [])

    def test_examples_pass(self):
        for d in (ROOT / "mods").iterdir():
            rep = check_mod(d, CONFIG, SCHEMA)
            self.assertEqual(rep.errors, [], d.name)

    def test_valid_mod(self):
        self.assertEqual(self.errors(write_mod(self.root, files={"NookKit/Message/a.json": PATCH.encode(),
                                                                 "thumbnail.png": png(), "README.md": b"# hi\n"})), [])

    def test_id_must_match_folder(self):
        errs = self.errors(write_mod(self.root, "my-mod", id="other-mod"))
        self.assertTrue(any("folder" in e for e in errs))

    def test_hashes(self):
        folder = write_mod(self.root, fix_hashes=False)
        errs = self.errors(folder)
        self.assertTrue(any("doesn't list" in e for e in errs))
        man = json.loads((folder / "mod.json").read_text())
        man["files"] = [{"path": "NookKit/Message/hello.json", "sha256": "0" * 64}]
        (folder / "mod.json").write_text(json.dumps(man))
        rep = check_mod(folder, CONFIG, SCHEMA)
        self.assertTrue(any("sha256" in e for e in rep.errors))
        self.assertIn("NookKit/Message/hello.json", rep.files_block())

    def test_game_files_refused(self):
        for rel, data in [("NookKit/Message/a.sarc", b"SARC...."), ("NookKit/Pack/StaticParam.pack", b"x"),
                          ("config/a.bfres", b"x"), ("config/b.zs", b"x"), ("config/main.nso", b"x"),
                          ("config/x.bcsv", b"x"), ("config/y.byml", b"x"), ("config/prod.keys", b"x")]:
            with self.subTest(rel=rel):
                folder = write_mod(self.root, "game-files", files={rel: data, "NookKit/Message/a.json": PATCH.encode()})
                self.assertTrue(any("game file" in e for e in self.errors(folder)), rel)
                shutil.rmtree(folder)

    def test_game_signature_in_json(self):
        # A game file renamed to .json is caught by its first bytes.
        folder = write_mod(self.root, files={"NookKit/Message/a.json": b"SARC\xff\xfe\x14\x00rest"})
        self.assertTrue(any("SARC" in e for e in self.errors(folder)))
        folder = write_mod(self.root, "zs-mod", files={"NookKit/Message/a.json": b"\x28\xb5\x2f\xfdxx"})
        self.assertTrue(any("zstd" in e for e in self.errors(folder)))

    def test_programs_refused(self):
        for rel in ("config/run.exe", "config/x.sh", "scripts/a.lua", "config/a.py", "config/a.dll", "config/m.zip"):
            with self.subTest(rel=rel):
                folder = write_mod(self.root, "progs", files={rel: b"echo hi\n", "NookKit/Message/a.json": PATCH.encode()})
                self.assertTrue(self.errors(folder), rel)
                shutil.rmtree(folder)
        folder = write_mod(self.root, "elf", files={"config/a.txt": b"\x7fELF\x02\x01", "NookKit/Message/a.json": PATCH.encode()},
                           kind="config")
        self.assertTrue(any("program" in e for e in self.errors(folder)))

    def test_text_only(self):
        for data, word in [(b"a\x00b", "NUL"), (b"\xff\xfe bad", "UTF-8"), (b"#!/bin/sh\n", "#!"),
                           (b"a\x07b", "control"), (b"master_key_00 = " + b"ab" * 16, "key")]:
            with self.subTest(word=word):
                folder = write_mod(self.root, "text", files={"config/a.txt": data}, kind="config")
                self.assertTrue(any(word in e for e in self.errors(folder)), word)
                shutil.rmtree(folder)

    def test_nookkit_json(self):
        cases = [(b"{not json", "valid JSON"), (b'{"file":"a","file":"b","messages":[]}', "twice"),
                 (b'{"file":"a","messages":[],"extra":1}', "unknown"), (b'{"file":"a"}', "messages"),
                 (b'{"file":"a","messages":[{"label":"L"}]}', "label"), (b"[]", "empty"), (b"NaN", "JSON")]
        for data, word in cases:
            with self.subTest(data=data):
                folder = write_mod(self.root, "nk-mod", files={"NookKit/Message/a.json": data})
                self.assertTrue(any(word in e for e in self.errors(folder)), (data, self.errors(folder)))
                shutil.rmtree(folder)
        ok = [(b'{"file":"T","rows":[{"A":1}]}', "Bcsv"), (b'{"file":"f","archive":"a","data":{"k":1}}', "Pack")]
        for data, kind in ok:
            folder = write_mod(self.root, "nk2", files={f"NookKit/{kind}/a.json": data})
            self.assertEqual(self.errors(folder), [])
            shutil.rmtree(folder)

    def test_layout_by_kind(self):
        self.assertTrue(self.errors(write_mod(self.root, "lay-a1", files={"romfs/Message/x.json": PATCH.encode()})))
        self.assertTrue(self.errors(write_mod(self.root, "lay-a2", files={"NookKit/Other/x.json": PATCH.encode()})))
        self.assertTrue(self.errors(write_mod(self.root, "lay-a3", files={"notes.ini": b"a=1\n"}, kind="config")))
        self.assertEqual(self.errors(write_mod(self.root, "lay-a4", files={"scripts/main.luau": b"print('hi')\n"},
                                               kind="luau")), [])
        self.assertTrue(self.errors(write_mod(self.root, "lay-a5", files={"scripts/main.luau": b"x\n"})))  # nookkit kind
        link = write_mod(self.root, "lay-a6", files={"README.md": b"hi\n"}, kind="link",
                         external_url="https://gamebanana.com/mods/1")
        self.assertEqual(self.errors(link), [])
        self.assertTrue(self.errors(write_mod(self.root, "lay-a7", files={"NookKit/Message/x.json": PATCH.encode()},
                                              kind="link", external_url="https://example.org")))

    def test_paths(self):
        lim = CONFIG.limits
        self.assertEqual(check_path("NookKit/Message/a.json", lim), [])
        for bad in ("../x", "a/../b", ".hidden", "a b.json", "CON.txt", "a//b", "-a", "a/" * 6 + "b", "x" * 130):
            self.assertTrue(check_path(bad, lim), bad)

    def test_case_duplicates(self):
        folder = write_mod(self.root, files={"config/A.txt": b"a\n", "config/a.txt": b"b\n"}, kind="config")
        if (folder / "config/A.txt").exists() and (folder / "config/a.txt").exists():  # case-sensitive file system
            self.assertTrue(any("case" in e for e in self.errors(folder)))

    def test_links_refused(self):
        folder = write_mod(self.root, files={"NookKit/Message/a.json": PATCH.encode()})
        os.symlink("/etc/hostname", folder / "NookKit/Message/b.json")
        self.assertTrue(any("links" in e for e in self.errors(folder)))

    def test_sizes(self):
        big = b'{"file":"T","rows":[{"A":"' + b"x" * (CONFIG.limits["max_file_bytes"]) + b'"}]}'
        folder = write_mod(self.root, files={"NookKit/Bcsv/a.json": big})
        self.assertTrue(any("bigger" in e for e in self.errors(folder)))

    def test_thumbnail(self):
        self.assertEqual(image_size(png(40, 20)), ("png", 40, 20))
        folder = write_mod(self.root, files={"NookKit/Message/a.json": PATCH.encode(), "thumbnail.png": b"GIF89a"})
        self.assertTrue(any("PNG" in e for e in self.errors(folder)))
        folder = write_mod(self.root, "thumb-two", files={"NookKit/Message/a.json": PATCH.encode(), "thumbnail.png": png(4000, 10)})
        self.assertTrue(any("pixels" in e for e in self.errors(folder)))
        jpg = bytes.fromhex("ffd8ffe000104a46494600010100000100010000ffc0000b080020004001011100ffd9")
        self.assertEqual(image_size(jpg), ("jpg", 64, 32))

    def test_duplicate_keys(self):
        with self.assertRaises(ValueError):
            parse_json('{"a":1,"a":2}')


if __name__ == "__main__":
    unittest.main()
