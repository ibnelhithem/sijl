"""A JSON Schema check for the keywords Sijl's schemas use, and only those (issue #5, ADR 0010).

The report's JSON is checked against `src/sijl/schemas/report.schema.json` without a new
dependency (`jsonschema` brings a compiled package). `unknown_keywords()` lists every keyword
this module does not apply, so a test fails the day the schema uses one: no rule is skipped
silently. That includes the forms of a known keyword it does not apply: `additionalProperties`
other than `false`, and `items` other than a schema object. Semantics follow JSON Schema 2020-12
for these keywords: a boolean is never an integer, and `const` and `enum` compare nested values
by their JSON type. One difference, stricter: a whole-number float (`1.0`) is not an integer.
"""

from __future__ import annotations

from collections.abc import Iterator

APPLIED = frozenset(
    {"type", "properties", "required", "additionalProperties", "items", "enum", "const", "$ref"}
)
NOT_RULES = frozenset({"$schema", "$id", "$defs", "title", "description"})  # change no answer
_TYPES = {
    "null": lambda v: v is None,
    "boolean": lambda v: isinstance(v, bool),
    "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
    "string": lambda v: isinstance(v, str),
    "array": lambda v: isinstance(v, list),
    "object": lambda v: isinstance(v, dict),
}


def subschemas(schema: dict) -> Iterator[dict]:
    """`schema` and every schema inside it."""
    yield schema
    for name in ("properties", "$defs"):
        for inner in schema.get(name, {}).values():
            yield from subschemas(inner)
    for name in ("items", "additionalProperties"):
        if isinstance(schema.get(name), dict):
            yield from subschemas(schema[name])


def unknown_keywords(schema: dict) -> set[str]:
    """Every keyword, or form of one, that `errors()` would not apply."""
    found: set[str] = set()
    for part in subschemas(schema):
        found |= set(part) - APPLIED - NOT_RULES
        if "additionalProperties" in part and part["additionalProperties"] is not False:
            found.add("additionalProperties other than false")
        if "items" in part and not isinstance(part["items"], dict):
            found.add("items other than a schema object")
    return found


def errors(value: object, schema: dict, root: dict | None = None, at: str = "$") -> list[str]:
    """Every way `value` breaks `schema`, each with where; [] when it is valid."""
    root = schema if root is None else root
    found: list[str] = []
    if "$ref" in schema:
        name = schema["$ref"].removeprefix("#/$defs/")
        found += errors(value, root["$defs"][name], root, at)
    if "type" in schema:
        allowed = [schema["type"]] if isinstance(schema["type"], str) else schema["type"]
        if not any(_TYPES[t](value) for t in allowed):
            return [*found, f"{at}: {type(value).__name__} is not {'|'.join(allowed)}"]
    if "const" in schema and not _same(value, schema["const"]):
        found.append(f"{at}: {value!r} is not {schema['const']!r}")
    if "enum" in schema and not any(_same(value, option) for option in schema["enum"]):
        found.append(f"{at}: {value!r} is not one of {schema['enum']!r}")
    if isinstance(value, dict):
        properties = schema.get("properties", {})
        found += [f"{at}: {name!r} is missing" for name in schema.get("required", ())
                  if name not in value]  # fmt: skip
        if schema.get("additionalProperties") is False:
            found += [f"{at}: {name!r} is not in the schema" for name in value
                      if name not in properties]  # fmt: skip
        for name, inner in properties.items():
            if name in value:
                found += errors(value[name], inner, root, f"{at}.{name}")
    if isinstance(value, list) and isinstance(schema.get("items"), dict):
        for index, item in enumerate(value):
            found += errors(item, schema["items"], root, f"{at}[{index}]")
    return found


def _same(a: object, b: object) -> bool:
    """JSON equality: the same type at every level (`True` is not `1`, nested either)."""
    if type(a) is not type(b):
        return False
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_same(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_same(x, y) for x, y in zip(a, b, strict=True))
    return a == b
