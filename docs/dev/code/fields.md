# `render/fields.py`: the fields a template can read

User page: [`docs/template-fields.md`](../../template-fields.md). Issue #7,
[ADR 0007](../decisions/0007-versioned-template-fields.md).

## What it does

```
CONTEXT_VERSION   1: raised only when a field is renamed, removed or re-meant
FIELDS            path → (kind, the Sijl version that added it)        157 paths
CHANGED           path → (replacement or "", the CONTEXT_VERSION that changed it)
GROUPS            top-level name → what it holds (the docs page's first table)

paths(values)     every (path, value) in a context: `name`, `group.field`, `list[]`
label(values)     gives each View its path (`safety.set_path()`), called by context()
kind(value)       the kind a value is, as FIELDS writes it
changed(path)     the words a missing field's message adds when it was renamed or removed
page()            the field tables of docs/template-fields.md
```

`render/context.py` adds `context_version` to the values and calls `label()` last.
`render/safety.FieldUndefined` asks `changed()` (imported where it is used: `fields.py`
imports `safety.py`) for a missing top-level name or a missing field of a labelled `View`. A
`View` with no path (one `masked()` built for the second, masked pass) is not looked up: its
bare field name is not a top-level path.

## Why it is built this way

- **A registry, checked from both sides.** The walk of a full report's context must equal
  `FIELDS` (nothing unregistered can reach templates), and the committed snapshot must equal
  `FIELDS` after the rule is checked (nothing leaves unannounced). The snapshot is the memory of
  what was public: without it, deleting a field and its `FIELDS` line together would pass.
- **Paths, not names, in `CHANGED`.** `name` exists in several groups (`repositories[].name`,
  `not_pushed.repos[].name`); a rename of one must not be reported for the others. A `View`
  holds its path in a slot templates cannot read (the sandbox refuses `_` names).
- **Kinds come from the values**, so a field that turns from a number into a sentence is a
  change in meaning: the snapshot holds the kind as a stable id (`text`, `markdown`, `number`,
  `bool`, `list`, `group`, `…|none`), and a new kind needs a raised version. `WORDS` is how the
  docs say them, so rewording the docs changes nothing public.
- **An empty report is walked too.** In the golden report most optional fields hold a value;
  the same history for an identity with no commit there makes them none, so a field that starts
  being none without being registered so fails the kind test.
- **Optional fields** (`…, or none`) are the ones `context()` sets to `None` when a report has
  nothing there: `highlights.month`, `streak.first`, `streak.last`, `kinds.breaking`, the shares
  of kinds and categories, `tickets.sentence`, `not_pushed.sentence`, and a delivery's
  `your_commits` and `merged_by`.

## Gotchas

- **The golden scenario must show every field**: a list that is empty there hides its items'
  fields from the walk, and the test then names them (it prints the paths in one place only). Extend
  `tests/test_report_golden.scenario()` rather than the registry.
- **`caveats` and `footer` are registered** although a custom template cannot read them (Sijl
  appends both after it): the built-in templates do, and the docs say so.
- Adding a field: a `FIELDS` line with the release it ships in, `UPDATE_GOLDEN=1 uv run pytest
  tests/test_template_fields.py`, and the docs page from `page()`.
