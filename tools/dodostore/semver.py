"""MAJOR.MINOR.PATCH versions, as mod.json has them (no pre-release or build parts: they become Git tags)."""

from __future__ import annotations

import re

_VERSION = re.compile(r"^v?(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})$")


def parse_version(text: str) -> tuple[int, int, int] | None:
    m = _VERSION.match(text.strip()) if isinstance(text, str) else None
    return (int(m[1]), int(m[2]), int(m[3])) if m else None


def is_newer(new: str, old: str) -> bool:
    a, b = parse_version(new), parse_version(old)
    return a is not None and b is not None and a > b
