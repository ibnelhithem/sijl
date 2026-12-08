"""The small JSON Schema check the export's tests use (`tests/jsonschema_lite.py`, ADR 0010):
what it applies agrees with JSON Schema 2020-12, and every form it does not apply is reported by
`unknown_keywords()`, so a schema can never lean on a rule the tests skip."""

import pytest

from tests.jsonschema_lite import errors, unknown_keywords


@pytest.mark.parametrize(
    "schema",
    [
        {"type": "object", "additionalProperties": {"type": "integer"}},  # a schema, not false
        {"type": "object", "additionalProperties": True},
        {"type": "array", "items": False},  # a boolean schema, not an object
        {"type": "object", "properties": {"a": {"additionalProperties": {"pattern": "x"}}}},
        {"type": "string", "pattern": "^x$"},
        {"anyOf": [{"type": "string"}]},
    ],
)
def test_a_form_the_check_does_not_apply_is_reported(schema) -> None:
    assert unknown_keywords(schema)


def test_the_forms_the_schema_uses_are_known() -> None:
    schema = {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "type": "object",
        "description": "x",
        "properties": {
            "a": {"type": ["string", "null"]},
            "b": {"type": "array", "items": {"$ref": "#/$defs/c"}},
            "d": {"enum": ["x", None]},
            "e": {"const": 1},
        },
        "required": ["a"],
        "additionalProperties": False,
        "$defs": {"c": {"type": "integer"}},
    }
    assert unknown_keywords(schema) == set()


@pytest.mark.parametrize(
    ("value", "schema", "valid"),
    [
        ({"a": True}, {"const": {"a": 1}}, False),  # JSON: true is not 1, nested too
        ([1, True], {"const": [1, 1]}, False),
        ({"a": 1}, {"const": {"a": 1}}, True),
        (True, {"type": "integer"}, False),
        (None, {"enum": ["x", None]}, True),
        (0, {"enum": [False]}, False),
        ("x", {"type": ["string", "null"]}, True),
        (None, {"type": ["object", "null"], "required": ["a"]}, True),  # required: objects only
        ({}, {"type": ["object", "null"], "required": ["a"]}, False),
        ({"b": 1}, {"type": "object", "properties": {}, "additionalProperties": False}, False),
        ([1, "x"], {"type": "array", "items": {"type": "integer"}}, False),
    ],
)
def test_what_it_applies_agrees_with_json_schema(value, schema, valid) -> None:
    assert (errors(value, schema) == []) is valid
