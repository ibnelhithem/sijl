# 0010. The report as JSON: data from the model, one versioned schema, checked without a dependency

**Status:** proposed
**Date:** 2026-12-07
**Issue:** #5

## Context

People want the report's numbers in a spreadsheet, a script or another tool. The Markdown is
written for people: its cells are escaped, its numbers sit in sentences, and its SHAs are links;
a scraper breaks the first time a sentence changes. Issue #5 asks for `--format json` with
"every number and piece of evidence the report shows", a JSON Schema kept in the repository,
and a `schema_version` that a test holds in step with the data.

Two versioned interfaces already exist: `sijl identities --json` (`schema_version`, ADR 0005,
D8) and the fields a template reads (`context_version`, ADR 0007). Both follow one rule: a new
field keeps the version; a renamed, removed or re-meant field raises it, only in a major
release.

The golden report's history (`tests/test_report_golden.scenario()`, four synthetic
repositories) gives a JSON of 598 lines and 155 field paths (`tests/golden/report.json`,
`tests/golden/report_json_fields.txt`).

## Decision

1. **Built from `Report`, not from the template context.** Raw values: ISO 8601 dates (author
   dates with their own offset), full SHAs, integers, booleans, `null` for "none" or "not
   recorded", repository text exactly as written. Written by `text.json_text()`, as
   `identities --json` is (sorted keys, two-space indent, terminal controls and invisible
   characters as `\uNNNN`).
2. **Everything the report counts, nothing it cuts**: totals, breakdowns, every counted commit by
   repository, not-pushed commits, every delivery (yours, then merged for others), tickets with
   **every** list the Markdown names only the first 10 of (suggested prefixes, ids refused as
   keys, tickets named only by merge requests), quiet, not scanned, not searched, each
   repository's refresh, and the Caveats lines exactly as the report prints them (`printable()`:
   a newline in a folder name cannot start a block). *Highlights* are left out: a selection from
   the data by a fixed rule.
3. **Colleagues no more than in the Markdown.** A merge's exact time is the merger's local time
   and time zone, and a source branch is named by whoever opened the request: the Markdown and
   the digest show neither, so the JSON gives a delivery's day (`merged_on`) and its merge
   commit's SHA, not its time, and no branch. Your own commits keep their exact author date (D2
   of the issue): it is your own data. The first version of this PR wrote both; the review
   caught it.
4. **One schema, `src/sijl/schemas/report.schema.json`**, shipped in the package: JSON Schema
   2020-12, every object with all properties `required` and `additionalProperties: false`,
   every field described, no `$id` (a URL on a moving branch would name different schemas over
   time). `schema_version` starts at 1 and follows ADR 0005's rule, made concrete: a field
   renamed, removed, retyped or re-meant — an enum gaining or losing a value included, since a
   program may handle only the values it knows — raises it.
5. **Three tests hold code, schema and docs together**: the output validates against the
   schema; a snapshot of the schema's paths and types fails when one leaves or changes type
   without a raised `schema_version`; the field list in `docs/export.md` is generated from the
   schema's descriptions, which every field must have.
6. **Validated in the tests by a small checker** (`tests/jsonschema_lite.py`) for the eight
   keywords the schema uses, with a test that fails on any other keyword, or on a form of a
   known one it does not apply (`additionalProperties` other than `false`, `items` other than a
   schema object). The review checked every output, and 7,200 random mutations, against the real
   `jsonschema` 4.26: they disagree only on whole-number floats, which the checker rejects.
7. **`--format markdown|json`** on `sijl report`, Markdown the default; `--template` and
   `--allow-template-links` with JSON are usage errors; `--out` keeps its rules (ADR 0009).
   CSV (`--format csv --table …`) follows in a second pull request under the same issue.

## Alternatives considered

- **Serialise the template context.** Rejected: its values are Markdown (escaped text, SHAs as
  links, sentences), so a reader would have to un-escape them, and its shape follows what the
  built-in templates print, not what a program needs.
- **Optional fields instead of `null`, and extra fields allowed.** Rejected: with every field
  required and none extra, a change on either side fails a test at once; a reader still ignores
  unknown fields, which the rule promises across versions.
- **`jsonschema` as a dev dependency.** Rejected for now: since 4.18 it pulls in `referencing`
  and `rpds-py`, a compiled package, to check eight keywords. The small checker states exactly
  what it applies, and a test stops anyone from using a keyword it ignores. If the schema ever
  needs `anyOf` or `pattern`, the dependency is the better trade.
- **A `since` version per field, as the template fields have.** Rejected for version 1: every
  field ships in the same release. A later field can say "since" in its description.
- **Each commit's review category.** Left out: `categorise` is the user's code, called once by
  `aggregate()`; calling it again could answer differently. `categories` carries the totals.

## Consequences

- A program can rely on `schema_version == 1` until a major release says otherwise, and can
  validate a file with the schema of the Sijl that wrote it.
- Adding a field is three diffs to review (golden JSON, snapshot, docs list), produced by one
  `UPDATE_GOLDEN=1` run.
- Repository paths and names are in the file, as in the Markdown report. Beyond the report it
  holds only your own exact times: each commit's, and each repository's last `git fetch`
  (`docs/export.md` says so).
- The CSV export (#5, second part) flattens these lists; its columns follow the JSON's names.
