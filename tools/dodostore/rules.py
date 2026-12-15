"""The store's rules for one mod folder (mods/<id>/): what may be in it, and how each file is checked.

The store accepts only mods without game files: NookKit JSON patches, Luau scripts, configuration and text files, and
a thumbnail. Everything here is a refusal with a reason a non-programmer can act on.
"""

from __future__ import annotations

import hashlib
import json
import re
import struct
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any

from . import schema as jsonschema
from .semver import parse_version

# ---- the store's settings (store.json) -------------------------------------------------------------------------------


@dataclass
class Config:
    name: str
    repository: str
    pages_url: str
    game_version: str
    maintainers: list[str]
    mod_label: str
    limits: dict[str, int]
    blocked_ids: list[str]

    def is_maintainer(self, login: str) -> bool:
        return login.lower() in {m.lower() for m in self.maintainers}


DEFAULT_LIMITS = {
    "max_file_bytes": 1 << 20,
    "max_thumbnail_bytes": 1 << 20,
    "max_thumbnail_pixels": 1024,
    "max_mod_bytes": 4 << 20,
    "max_files": 200,
    "max_path_length": 120,
    "max_path_depth": 5,
}


def load_config(path: Path) -> Config:
    data = json.loads(path.read_text(encoding="utf-8"))
    limits = dict(DEFAULT_LIMITS)
    limits.update(data.get("limits", {}))
    return Config(
        name=data["name"],
        repository=data["repository"],
        pages_url=data["pages_url"].rstrip("/") + "/",
        game_version=data["game_version"],
        maintainers=list(data.get("maintainers", [])),
        mod_label=data.get("mod_label", "mod"),
        limits=limits,
        blocked_ids=[b.lower() for b in data.get("blocked_ids", [])],
    )


# ---- what a file may be ------------------------------------------------------------------------------------------------

# Text the store keeps. Every one is checked as UTF-8 text without NUL bytes.
TEXT_EXTENSIONS = {".json", ".luau", ".txt", ".md", ".ini", ".toml", ".yaml", ".yml", ".cfg"}
THUMBNAILS = {"thumbnail.png", "thumbnail.jpg"}

# The game's own formats and containers, and dumps or keys: never hosted (tools/check_no_game_data.sh in Project Dodo,
# plus the formats a RomFS mod is made of).
GAME_EXTENSIONS = {
    ".nsp", ".xci", ".nca", ".nso", ".nro", ".npdm", ".keys", ".tik", ".cert", ".bin", ".bfsha", ".bntx", ".szs",
    ".zs", ".sarc", ".bfres", ".bcsv", ".byml", ".byaml", ".msbt", ".msbp", ".bflyt", ".bflan", ".bflim", ".bfstm",
    ".bfwav", ".bars", ".bwav", ".bfevfl", ".bfarc", ".pack", ".rstb", ".srsizetable", ".aamp", ".baglmf", ".bnsh",
    ".bgsh", ".ptcl", ".esetlist", ".bfstp", ".bkres", ".bphsc", ".nss", ".ips", ".pchtxt", ".spv",
}
# Programs, libraries and scripts other than Luau.
EXECUTABLE_EXTENSIONS = {
    ".exe", ".dll", ".so", ".dylib", ".elf", ".com", ".scr", ".msi", ".bat", ".cmd", ".ps1", ".vbs", ".sh", ".bash",
    ".zsh", ".py", ".pyc", ".js", ".mjs", ".cjs", ".ts", ".lua", ".jar", ".class", ".apk", ".app", ".appimage",
    ".deb", ".rpm", ".wasm", ".php", ".pl", ".rb", ".nrr", ".kip",
}
ARCHIVE_EXTENSIONS = {".zip", ".7z", ".rar", ".tar", ".gz", ".xz", ".bz2", ".zst", ".lz4", ".cab", ".iso"}

# Binary signatures at the start of a file, with what they are.
MAGICS = [
    (b"SARC", "a SARC archive (a game file)"),
    (b"Yaz0", "a Yaz0-compressed game file"),
    (b"\x28\xb5\x2f\xfd", "a zstd-compressed file (.zs, a game file)"),
    (b"BNTX", "a BNTX texture (a game file)"),
    (b"FRES", "a BFRES model (a game file)"),
    (b"MsgStdBn", "an MSBT message file (a game file)"),
    (b"MsgPrjBn", "an MSBP message file (a game file)"),
    (b"BY\x00", "a BYML file (a game file)"),
    (b"YB\x01\x00", "a BYML file (a game file)"),
    (b"YB\x02\x00", "a BYML file (a game file)"),
    (b"YB\x03\x00", "a BYML file (a game file)"),
    (b"YB\x04\x00", "a BYML file (a game file)"),
    (b"RSTB", "a resource size table (a game file)"),
    (b"NSO0", "an NSO executable"),
    (b"NRO0", "an NRO executable"),
    (b"PFS0", "a Switch package (NSP)"),
    (b"HEAD", "a Switch cartridge image (XCI)"),
    (b"\x7fELF", "an ELF program"),
    (b"MZ", "a Windows program"),
    (b"\xcf\xfa\xed\xfe", "a macOS program"),
    (b"\xce\xfa\xed\xfe", "a macOS program"),
    (b"\xca\xfe\xba\xbe", "a macOS program or Java class"),
    (b"PK\x03\x04", "a zip archive"),
    (b"7z\xbc\xaf\x27\x1c", "a 7-Zip archive"),
    (b"Rar!", "a RAR archive"),
    (b"\x00asm", "a WebAssembly program"),
]

# Key material and recompiled game code, as tools/check_no_game_data.sh looks for them.
KEY_LINE = re.compile(
    r"^(master_key|header_key|titlekek|key_area_key|aes_kek_generation|package2_key|eticket_rsa_kek)[_0-9a-z]* *= *[0-9a-f]{32}",
    re.IGNORECASE | re.MULTILINE,
)
RECOMPILED_CODE = re.compile(r"^void (main|sdk|subsdk[0-9])_[0-9A-F]{8}\(nx::CPU", re.MULTILINE)
# A part of a path: letters, digits, dot, dash, underscore; not starting with a dot (no hidden files) or a dash.
PATH_PART = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9._-]*$")
WINDOWS_RESERVED = {"con", "prn", "aux", "nul"} | {f"com{i}" for i in range(1, 10)} | {f"lpt{i}" for i in range(1, 10)}
NOOKKIT_KINDS = {"Message": ("file", "messages"), "Bcsv": ("file", "rows"), "Pack": ("file", "archive", "data")}
DOC_NAMES = re.compile(r"^(README|LICENSE|LICENCE|CHANGELOG|CREDITS|NOTICE)(\.[A-Za-z-]+)?(\.md|\.txt)?$", re.IGNORECASE)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def extension(name: str) -> str:
    """The last extension, lowercase ("" when none). A name like "x.tar.gz" gives ".gz"."""
    suffix = PurePosixPath(name).suffix
    return suffix.lower()


def all_extensions(name: str) -> list[str]:
    return [s.lower() for s in PurePosixPath(name).suffixes]


def check_path(rel: str, limits: dict[str, int]) -> list[str]:
    """Problems with a path relative to the mod's folder ('/' separated)."""
    problems = []
    if len(rel) > limits["max_path_length"]:
        problems.append(f"{rel}: the path is longer than {limits['max_path_length']} characters")
    parts = rel.split("/")
    if len(parts) > limits["max_path_depth"]:
        problems.append(f"{rel}: too many folders (at most {limits['max_path_depth'] - 1})")
    for part in parts:
        if part in ("", ".", ".."):
            problems.append(f"{rel}: '..', '.' and empty folder names are not allowed")
        elif not PATH_PART.match(part):
            problems.append(
                f"{rel}: use only letters, digits, '.', '-' and '_' in file and folder names, and don't start a name "
                "with a dot or a dash"
            )
        elif part.split(".")[0].lower() in WINDOWS_RESERVED:
            problems.append(f"{rel}: '{part}' is a name Windows can't use")
    return problems


def forbidden_extension(rel: str) -> str | None:
    """Why a file's extension is refused outright (a game file, a program, an archive), or None."""
    for ext in all_extensions(rel):
        if ext in GAME_EXTENSIONS:
            return f"{rel}: '{ext}' files are game files; the store never hosts game files (see docs/RULES.md)"
        if ext in EXECUTABLE_EXTENSIONS:
            return f"{rel}: '{ext}' files are programs or scripts; the store only takes Luau scripts (.luau)"
        if ext in ARCHIVE_EXTENSIONS:
            return f"{rel}: '{ext}' archives can't be checked; upload the files themselves"
    return None


def sniff_magic(data: bytes) -> str | None:
    for magic, what in MAGICS:
        if data.startswith(magic):
            return what
    return None


def check_text(rel: str, data: bytes) -> tuple[str | None, list[str]]:
    """(the decoded text or None, problems): UTF-8, no NUL or other control bytes, no keys, no recompiled code."""
    problems = []
    what = sniff_magic(data)
    if what:
        return None, [f"{rel}: this is {what}, not text"]
    if b"\x00" in data:
        return None, [f"{rel}: has NUL bytes, so it isn't a text file"]
    try:
        text = data.decode("utf-8", errors="strict")
    except UnicodeDecodeError as e:
        return None, [f"{rel}: isn't UTF-8 text (byte {e.start}); save it as UTF-8"]
    bad = sorted({c for c in text if ord(c) < 0x20 and c not in "\t\n\r" or c == "\x7f"})
    if bad:
        problems.append(f"{rel}: has control characters ({', '.join(hex(ord(c)) for c in bad)}), so it isn't plain text")
    if text.startswith("#!"):
        problems.append(f"{rel}: starts with '#!', like a program; the store doesn't host programs")
    if KEY_LINE.search(text):
        problems.append(f"{rel}: looks like console key material; never share keys")
    if RECOMPILED_CODE.search(text):
        problems.append(f"{rel}: looks like recompiled game code")
    return text, problems


class DuplicateKey(ValueError):
    pass


def _no_duplicates(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in pairs:
        if k in out:
            raise DuplicateKey(f"the key {k!r} appears twice in one object")
        out[k] = v
    return out


def parse_json(text: str) -> Any:
    """json.loads that refuses repeated keys (NookKit's reader does) and NaN or Infinity (not JSON)."""

    def no_constants(name: str) -> Any:
        raise ValueError(f"{name} isn't JSON")

    return json.loads(text, object_pairs_hook=_no_duplicates, parse_constant=no_constants)


def check_nookkit_patch(rel: str, kind: str, doc: Any) -> list[str]:
    """The shape of a NookKit patch file (one patch or an array of them), as Project Dodo's reader wants it."""
    patches = doc if isinstance(doc, list) else [doc]
    if not patches:
        return [f"{rel}: an empty list has no patch"]
    fields = NOOKKIT_KINDS[kind]
    problems = []
    for i, p in enumerate(patches):
        where = f"{rel} (patch {i + 1})" if isinstance(doc, list) else rel
        if not isinstance(p, dict):
            problems.append(f"{where}: a patch must be a JSON object")
            continue
        extra = sorted(set(p) - set(fields) - ({"archive"} if kind == "Message" else set()))
        if extra:
            problems.append(f"{where}: unknown field(s) {', '.join(extra)} for a {kind} patch")
        for f in fields:
            if f == "archive" and kind == "Message":
                continue
            if f not in p:
                problems.append(f"{where}: a {kind} patch needs \"{f}\"")
        if not isinstance(p.get("file", ""), str) or not p.get("file"):
            problems.append(f"{where}: \"file\" must be a non-empty string")
        if "archive" in p and not isinstance(p["archive"], str):
            problems.append(f"{where}: \"archive\" must be a string")
        if kind == "Message" and isinstance(p.get("messages"), list):
            for m in p["messages"]:
                if not isinstance(m, dict) or not isinstance(m.get("label"), str) or not isinstance(m.get("text"), dict):
                    problems.append(f"{where}: each message needs a \"label\" (text) and a \"text\" object")
                    break
                if set(m) - {"label", "text", "attributes"}:
                    problems.append(f"{where}: a message has unknown fields {sorted(set(m) - {'label', 'text', 'attributes'})}")
                    break
                if not all(isinstance(v, str) for v in m["text"].values()):
                    problems.append(f"{where}: every text of message {m['label']!r} must be a string")
                    break
        elif kind == "Message" and "messages" in p:
            problems.append(f"{where}: \"messages\" must be a list")
        if kind == "Bcsv" and "rows" in p and (
            not isinstance(p["rows"], list) or not all(isinstance(r, dict) for r in p["rows"])
        ):
            problems.append(f"{where}: \"rows\" must be a list of objects")
    return problems


def image_size(data: bytes) -> tuple[str, int, int] | None:
    """("png" | "jpg", width, height) of a PNG or baseline/progressive JPEG, None when it is neither."""
    if data.startswith(b"\x89PNG\r\n\x1a\n") and len(data) >= 24 and data[12:16] == b"IHDR":
        w, h = struct.unpack(">II", data[16:24])
        return "png", w, h
    if data.startswith(b"\xff\xd8"):
        i = 2
        while i + 9 < len(data):
            if data[i] != 0xFF:
                return None
            marker = data[i + 1]
            if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
                i += 2
                continue
            seg = struct.unpack(">H", data[i + 2 : i + 4])[0]
            if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                h, w = struct.unpack(">HH", data[i + 5 : i + 9])
                return "jpg", w, h
            i += 2 + seg
    return None


# ---- one mod folder --------------------------------------------------------------------------------------------------


@dataclass
class ModReport:
    folder: str
    manifest: dict[str, Any] | None = None
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    files: list[dict[str, str]] = field(default_factory=list)  # what "files" should be: path + sha256, sorted
    total_bytes: int = 0

    @property
    def ok(self) -> bool:
        return not self.errors

    def files_block(self) -> str:
        """The "files" list to paste into mod.json, as JSON."""
        return json.dumps({"files": self.files}, indent=2)


def where_allowed(rel: str, kind: str) -> str | None:
    """Why a file can't be at this place in a mod of this kind, or None when it can."""
    parts = rel.split("/")
    ext = extension(rel)
    top = parts[0]
    if len(parts) == 1:
        if rel in THUMBNAILS:
            return None
        if DOC_NAMES.match(rel) or ext in (".md", ".txt"):
            return None
        return f"{rel}: at the top of the folder only mod.json, thumbnail.png or .jpg, and .md or .txt notes may go"
    if ext not in TEXT_EXTENSIONS:
        return f"{rel}: '{ext or '(no extension)'}' files aren't accepted; see the list in docs/RULES.md"
    if top == "NookKit":
        if kind not in ("nookkit", "luau"):
            return f"{rel}: NookKit patches belong in a mod of kind \"nookkit\""
        if len(parts) < 3 or parts[1] not in NOOKKIT_KINDS or ext != ".json":
            return f"{rel}: NookKit patches go in NookKit/Message/, NookKit/Bcsv/ or NookKit/Pack/ as .json files"
        return None
    if top == "scripts":
        if kind != "luau":
            return f"{rel}: scripts belong in a mod of kind \"luau\""
        if ext not in (".luau", ".md", ".txt", ".json"):
            return f"{rel}: only Luau scripts (.luau) and notes go in scripts/"
        return None
    if top == "config":
        if kind not in ("config", "luau"):
            return f"{rel}: configuration files belong in a mod of kind \"config\""
        if ext == ".luau":
            return f"{rel}: Luau scripts go in scripts/, in a mod of kind \"luau\""
        return None
    return f"{rel}: put files in NookKit/, scripts/ or config/ (see docs/RULES.md)"


def list_files(folder: Path) -> tuple[list[str], list[str]]:
    """(the files under `folder` except mod.json, '/' separated and sorted; problems such as links and odd entries)."""
    files, problems = [], []
    for p in sorted(folder.rglob("*")):
        rel = p.relative_to(folder).as_posix()
        if p.is_symlink():
            problems.append(f"{rel}: links aren't allowed; upload the file itself")
        elif p.is_dir():
            continue
        elif not p.is_file():
            problems.append(f"{rel}: not a regular file")
        elif rel != "mod.json":
            files.append(rel)
    return files, problems


def check_mod(folder: Path, config: Config, mod_schema: dict[str, Any]) -> ModReport:
    """Every rule for one mods/<id>/ folder. Reads only that folder; never follows links."""
    rep = ModReport(folder=folder.name)
    limits = config.limits
    manifest_path = folder / "mod.json"
    if folder.is_symlink() or not folder.is_dir():
        rep.errors.append(f"mods/{folder.name}: must be a folder")
        return rep
    if manifest_path.is_symlink() or not manifest_path.is_file():
        rep.errors.append(f"mods/{folder.name}: there is no mod.json (copy one from templates/)")
        return rep
    raw = manifest_path.read_bytes()
    if len(raw) > 64 * 1024:
        rep.errors.append("mod.json: bigger than 64 KiB")
        return rep
    text, problems = check_text("mod.json", raw)
    rep.errors += problems
    if text is None:
        return rep
    if text.startswith("﻿"):
        rep.errors.append("mod.json: starts with a byte order mark; save it as UTF-8 without BOM")
        text = text[1:]
    try:
        manifest = parse_json(text)
    except (ValueError, DuplicateKey) as e:
        rep.errors.append(f"mod.json: isn't valid JSON ({e})")
        return rep
    rep.errors += [f"mod.json: {e}" for e in jsonschema.validate(manifest, mod_schema)]
    if not isinstance(manifest, dict):
        return rep
    rep.manifest = manifest
    mod_id = manifest.get("id")
    if mod_id != folder.name:
        rep.errors.append(f"mod.json: \"id\" is {mod_id!r} but the folder is mods/{folder.name}; they must be the same")
    if folder.name.lower() in config.blocked_ids:
        rep.errors.append(f"mods/{folder.name}: this id can't be used")
    if manifest.get("game_version") not in (None, config.game_version):
        rep.errors.append(f"mod.json: the store is for game version {config.game_version}")
    if parse_version(str(manifest.get("min_dodo_version", "0.0.0"))) is None:
        rep.errors.append("mod.json: \"min_dodo_version\" must look like 0.12.1")
    kind = manifest.get("kind")

    files, problems = list_files(folder)
    rep.errors += problems
    if len(files) > limits["max_files"]:
        rep.errors.append(f"mods/{folder.name}: {len(files)} files; at most {limits['max_files']}")
        return rep
    seen_lower: dict[str, str] = {}
    content_files = 0
    for rel in files:
        path_problems = check_path(rel, limits)
        if path_problems:
            rep.errors += path_problems
            continue
        if rel.lower() in seen_lower:
            rep.errors.append(f"{rel}: differs from {seen_lower[rel.lower()]} only in upper/lower case")
        seen_lower[rel.lower()] = rel
        why = forbidden_extension(rel)
        if why:
            rep.errors.append(why)
            continue
        why = where_allowed(rel, str(kind))
        if why:
            rep.errors.append(why)
            continue
        data = (folder / rel).read_bytes()
        rep.total_bytes += len(data)
        rep.files.append({"path": rel, "sha256": sha256_bytes(data)})
        if rel in THUMBNAILS:
            if len(data) > limits["max_thumbnail_bytes"]:
                rep.errors.append(f"{rel}: bigger than {limits['max_thumbnail_bytes'] // 1024} KiB")
            info = image_size(data)
            want = "png" if rel.endswith(".png") else "jpg"
            if not info or info[0] != want:
                rep.errors.append(f"{rel}: isn't a {want.upper()} picture")
            elif max(info[1], info[2]) > limits["max_thumbnail_pixels"] or min(info[1], info[2]) < 16:
                rep.errors.append(f"{rel}: {info[1]}x{info[2]}; use 16 to {limits['max_thumbnail_pixels']} pixels a side")
            continue
        if len(data) > limits["max_file_bytes"]:
            rep.errors.append(f"{rel}: bigger than {limits['max_file_bytes'] // 1024} KiB")
            continue
        text, problems = check_text(rel, data)
        rep.errors += problems
        if text is None:
            continue
        parts = rel.split("/")
        if len(parts) > 1:
            content_files += 1
        if extension(rel) == ".json":
            if text.startswith("﻿"):
                rep.errors.append(f"{rel}: starts with a byte order mark; save it as UTF-8 without BOM")
                continue
            try:
                doc = parse_json(text)
            except (ValueError, DuplicateKey) as e:
                rep.errors.append(f"{rel}: isn't valid JSON ({e})")
                continue
            if parts[0] == "NookKit":
                rep.errors += check_nookkit_patch(rel, parts[1], doc)

    if rep.total_bytes + len(raw) > limits["max_mod_bytes"]:
        rep.errors.append(f"mods/{folder.name}: {rep.total_bytes + len(raw)} bytes in all; at most {limits['max_mod_bytes']}")
    if kind == "link":
        if content_files:
            rep.errors.append("a \"link\" mod lists a mod hosted elsewhere: only mod.json, a thumbnail and notes go here")
    elif kind == "nookkit" and not any(f["path"].startswith("NookKit/") for f in rep.files):
        rep.errors.append("a \"nookkit\" mod needs at least one patch in NookKit/Message/, NookKit/Bcsv/ or NookKit/Pack/")
    elif kind == "luau":
        # What the launcher installs: the folder of main.luau (scripts/), its .luau files and its metadata. Anything
        # beside it would be left out without a word, so it isn't taken here either.
        if not any(f["path"] == "scripts/main.luau" for f in rep.files):
            rep.errors.append("a \"luau\" mod needs scripts/main.luau, the script Project Dodo starts")
        for f in rep.files:
            if f["path"].startswith(("NookKit/", "config/")):
                rep.errors.append(f"{f['path']}: a \"luau\" mod has its files in scripts/ only (put patches in a "
                                  "separate \"nookkit\" mod)")
    elif kind == "config" and not any(f["path"].startswith("config/") for f in rep.files):
        rep.errors.append("a \"config\" mod needs at least one file in config/")

    thumbs = [f["path"] for f in rep.files if f["path"] in THUMBNAILS]
    if len(thumbs) > 1:
        rep.errors.append("use one thumbnail: thumbnail.png or thumbnail.jpg, not both")
    if manifest.get("thumbnail") and manifest["thumbnail"] not in thumbs:
        rep.errors.append(f"mod.json: \"thumbnail\" names {manifest['thumbnail']}, which isn't in the folder")
    if thumbs and manifest.get("thumbnail") != thumbs[0]:
        rep.errors.append(f"mod.json: add \"thumbnail\": \"{thumbs[0]}\"")

    listed = manifest.get("files")
    if isinstance(listed, list):
        want = {f["path"]: f["sha256"] for f in rep.files}
        have = {f.get("path"): f.get("sha256") for f in listed if isinstance(f, dict)}
        for p in sorted(set(want) - set(have)):
            rep.errors.append(f"mod.json: \"files\" doesn't list {p}")
        for p in sorted(set(have) - set(want)):
            if p not in seen_lower.values():
                rep.errors.append(f"mod.json: \"files\" lists {p}, which isn't in the folder")
        for p in sorted(set(want) & set(have)):
            if want[p] != have[p]:
                rep.errors.append(f"mod.json: the sha256 of {p} doesn't match the file")
    return rep
