"""A small JSON Schema validator: the subset of draft 2020-12 that schema/*.schema.json use.

The store's workflows run with the Python standard library only (nothing installed from PyPI in a job that reads
pull requests), so this replaces the `jsonschema` package. A keyword it does not know is an error, never ignored: a
schema can't silently stop checking something.
"""

from __future__ import annotations

import re
from typing import Any

_ANNOTATIONS = {"$schema", "$id", "$comment", "title", "description", "examples", "default", "deprecated"}
_KNOWN = _ANNOTATIONS | {
    "type", "enum", "const", "pattern", "minLength", "maxLength", "minimum", "maximum", "properties", "required",
    "additionalProperties", "items", "minItems", "maxItems", "uniqueItems", "allOf", "anyOf", "oneOf", "not", "if",
    "then", "else", "format",
}


class SchemaError(Exception):
    """The schema itself uses something this validator does not support."""


def _type_ok(value: Any, t: str) -> bool:
    if t == "object":
        return isinstance(value, dict)
    if t == "array":
        return isinstance(value, list)
    if t == "string":
        return isinstance(value, str)
    if t == "boolean":
        return isinstance(value, bool)
    if t == "null":
        return value is None
    if t == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if t == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    raise SchemaError(f"unknown type {t!r}")


def _equal(a: Any, b: Any) -> bool:
    # JSON equality: 1 and true differ, 1 and 1.0 don't.
    if isinstance(a, bool) or isinstance(b, bool):
        return isinstance(a, bool) and isinstance(b, bool) and a == b
    return a == b


def _where(path: str) -> str:
    return path or "(top)"


def validate(value: Any, schema: Any, path: str = "") -> list[str]:
    """Every way `value` breaks `schema`, as readable messages ("author.github: ..."). Empty when it is valid."""
    if schema is True:
        return []
    if schema is False:
        return [f"{_where(path)}: not allowed here"]
    if not isinstance(schema, dict):
        raise SchemaError(f"a schema must be an object, at {_where(path)}")
    for k in schema:
        if k not in _KNOWN:
            raise SchemaError(f"unsupported keyword {k!r} at {_where(path)}")

    errors: list[str] = []
    t = schema.get("type")
    if t is not None:
        types = t if isinstance(t, list) else [t]
        if not any(_type_ok(value, x) for x in types):
            return [f"{_where(path)}: should be {' or '.join(types)}"]
    if "const" in schema and not _equal(value, schema["const"]):
        errors.append(f"{_where(path)}: should be {schema['const']!r}")
    if "enum" in schema and not any(_equal(value, e) for e in schema["enum"]):
        errors.append(f"{_where(path)}: should be one of {', '.join(map(str, schema['enum']))}")

    if isinstance(value, str):
        if "minLength" in schema and len(value) < schema["minLength"]:
            errors.append(f"{_where(path)}: too short (at least {schema['minLength']} characters)")
        if "maxLength" in schema and len(value) > schema["maxLength"]:
            errors.append(f"{_where(path)}: too long (at most {schema['maxLength']} characters)")
        if "pattern" in schema and not re.search(schema["pattern"], value):
            errors.append(f"{_where(path)}: {value!r} doesn't have the expected form")
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if "minimum" in schema and value < schema["minimum"]:
            errors.append(f"{_where(path)}: should be at least {schema['minimum']}")
        if "maximum" in schema and value > schema["maximum"]:
            errors.append(f"{_where(path)}: should be at most {schema['maximum']}")

    if isinstance(value, dict):
        props = schema.get("properties", {})
        for r in schema.get("required", []):
            if r not in value:
                errors.append(f"{_where(path)}: missing {r!r}")
        for k, v in value.items():
            sub = f"{path}.{k}" if path else k
            if k in props:
                errors += validate(v, props[k], sub)
            elif "additionalProperties" in schema:
                ap = schema["additionalProperties"]
                if ap is False:
                    errors.append(f"{_where(path)}: unknown field {k!r}")
                else:
                    errors += validate(v, ap, sub)

    if isinstance(value, list):
        if "minItems" in schema and len(value) < schema["minItems"]:
            errors.append(f"{_where(path)}: needs at least {schema['minItems']} items")
        if "maxItems" in schema and len(value) > schema["maxItems"]:
            errors.append(f"{_where(path)}: at most {schema['maxItems']} items")
        if schema.get("uniqueItems"):
            for i, a in enumerate(value):
                if any(_equal(a, b) for b in value[:i]):
                    errors.append(f"{_where(path)}[{i}]: repeated")
        if "items" in schema:
            for i, item in enumerate(value):
                errors += validate(item, schema["items"], f"{path}[{i}]")

    for sub in schema.get("allOf", []):
        errors += validate(value, sub, path)
    if "anyOf" in schema and not any(not validate(value, s, path) for s in schema["anyOf"]):
        errors.append(f"{_where(path)}: matches none of the allowed forms")
    if "oneOf" in schema and sum(1 for s in schema["oneOf"] if not validate(value, s, path)) != 1:
        errors.append(f"{_where(path)}: should match exactly one of the allowed forms")
    if "not" in schema and not validate(value, schema["not"], path):
        errors.append(f"{_where(path)}: not allowed")
    if "if" in schema:
        branch = "then" if not validate(value, schema["if"], path) else "else"
        if branch in schema:
            errors += validate(value, schema[branch], path)
    return errors
