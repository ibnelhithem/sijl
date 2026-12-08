# `export.py`: the report as data

User page: [`docs/export.md`](../../export.md). Issue #5,
[ADR 0010](../decisions/0010-the-report-as-json.md). The module's docstring states what the JSON
is; this page covers how it is built, checked and changed.

## What it does

```
report_data(report)   → dict      the report as plain data: every number, commit, delivery, ticket
report_json(report)   → str       that, through text.json_text(): sorted keys, escapes, newline
SCHEMA_VERSION = 1                the shape's version (ADR 0005's rule)
SCHEMA_PATH                       src/sijl/schemas/report.schema.json, shipped in the wheel
```

`cli.report()` checks `--format` before anything is read (`_check_format()`: `markdown` or
`json`; `--template` and `--allow-template-links` only with Markdown), builds the report once
(`_summary()`), then writes `report_json(summary)` instead of rendering Markdown. `--out` and
its rules are the same for both.

## Why it is built this way

### From the model, not from the template's fields

The template context (`render/context.py`, #7) is made for writing Markdown: cells already
escaped, sentences, SHAs as links. The JSON reads `Report` directly, so values stay raw
(full SHAs, ISO dates, `null`), and the numbers come from the same `Insights` the Markdown
counts from. `_totals()` repeats the expressions of the template's `totals` group, and
`test_the_totals_are_the_markdown_reports` compares the two field by field.

A commit's `kind`, `area`, `breaking` and `conventional` come from `parse_conventional()`, the
pure function `aggregate()` counts with, so the listed commits sum to `kinds`, `areas`,
`totals.breaking` and `totals.non_conventional` (a test checks each). Its *category* is not
listed: `categorise` is the user's own code (`categories.*`), and calling it a second time
could answer differently; `categories` carries the totals.

### The schema is the contract, and the tests hold three things together

`src/sijl/schemas/report.schema.json` (JSON Schema 2020-12) is hand-maintained. Every object
lists all its properties as `required` and sets `additionalProperties: false`, so:

- a field the code writes but the schema does not list fails validation, and so does a field
  the schema lists but the code stopped writing
  (`test_the_json_validates_against_the_committed_schema`);
- `tests/golden/report_json_fields.txt` is the schema's paths and types; a path that leaves or
  changes type fails unless `SCHEMA_VERSION` (and the schema's `const`) was raised
  (`test_a_field_leaves_or_changes_type_only_with_a_raised_schema_version`);
- `docs/export.md`'s field list is generated from the schema's descriptions, and every field
  must have one (`test_every_field_says_what_it_is`).

`tests/golden/report.json` is the golden report's JSON (`<tmp>`, `<version>` and
`<refreshed>` stand for what changes between machines and runs): a reviewer reads a change to
the JSON as a diff.

### Checked without `jsonschema`

`tests/jsonschema_lite.py` applies `type`, `properties`, `required`, `additionalProperties`,
`items`, `enum`, `const` and `$ref`, and nothing else; `unknown_keywords()` makes a test fail
the day the schema uses another keyword (`format`, `pattern`, `anyOf`…) or a form of a known
one it does not apply (`additionalProperties` as a schema, `items` as a boolean; nested ones
included), so no rule is skipped
silently. A nullable object is written `"type": ["object", "null"]` with its properties:
`properties` and `required` apply only to objects, in JSON Schema and here. `jsonschema` would
bring a compiled package (`rpds-py`) into the dev dependencies for this one use (ADR 0010).

## What a change must keep

- **A new field**: add it to `report_data()` and to the schema with a description, then
  `UPDATE_GOLDEN=1 uv run pytest tests/test_export_json.py` and review the three diffs (the
  snapshot, the golden JSON, the docs list). `SCHEMA_VERSION` stays.
- **A renamed, removed or retyped field**: only in a major release; raise `SCHEMA_VERSION` and
  the schema's `const` together, and name the field in the CHANGELOG.
- **Text from repositories** goes in as it is: `text.json_text()` escapes what a terminal acts
  on. Never pre-escape for Markdown here.
- **Colleagues no more than in the Markdown**: a delivery's day, never its merge time (the
  merger's local time and time zone), no source branch. Check a new field against that.
- **Caveats exactly as printed**: `printable()` on each line, as the Markdown report does.
- **No cap**: the JSON lists what the Markdown cuts (suggested prefixes, refused ids, tickets
  named only by merge requests). A list that must
  be cut needs a count beside it and a caveat, as in the Markdown.
