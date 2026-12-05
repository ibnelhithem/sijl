# 0007. The fields a template reads are versioned, registered and checked against the code

**Status:** proposed
**Date:** 2026-12-05
**Issue:** #7

## Context

`--template` (since 1.0.0) gives a user's Jinja2 template the report's values by name: 156
paths such as `totals.commits` or `repositories[].rows[].sha`, built by `render/context.py`.
Users write those names into their own files, so they are a public interface: a rename in an
upgrade stops a template with "'commits' is not a field here", with no hint of what it became,
perhaps the day before a review. Nothing listed the names, said since when they existed, or
guarded them; the only reference was the built-in templates. No field changed between 1.0.0
and this decision (`git log v1.0.0.. -- src/sijl/render/context.py` is empty).

`sijl identities --json` already has a `schema_version` with a rule (ADR 0005, D8), and the
JSON export (#5) will have one.

## Decision

1. **`context_version`**, an integer a template can read, starts at 1 and follows ADR 0005's
   rule: a new field keeps it; a renamed, removed or re-meant field (another kind) raises it,
   only in a major release of Sijl, with a CHANGELOG line naming the field.
2. **One registry**, `src/sijl/render/fields.py`: `FIELDS` (every path, its kind, the Sijl
   version that added it) and `CHANGED` (every renamed or removed path, its replacement, the
   context version that changed it).
3. **The registry is checked against the code**: a full report built on the golden test's
   synthetic history is walked (`fields.paths()`), and the walk must hold exactly `FIELDS`;
   the walk of that report and of an empty one (an identity with no commit there, where the
   optional fields are none) must hold only values of the registered kinds. A committed
   snapshot (`tests/golden/template_fields.txt`, kinds as stable ids, so rewording the docs is
   not a change) makes a path that leaves fail unless `CONTEXT_VERSION` was raised and
   `CHANGED` names it with a replacement that exists, and a changed kind fail unless
   `CONTEXT_VERSION` was raised (the name stays, so there is no `CHANGED` entry); a field's
   "since" cannot change, and a new field's is a release after the current one.
4. **The message**: each `View` learns its path (`fields.label()`, after `context()` builds the
   values), so `FieldUndefined` can look a missing field up in `CHANGED` and say "'total' was
   renamed to 'totals.commits' in context version 2 (see the CHANGELOG)", for a field inside a
   list too. Otherwise the existing suggestion stays.
5. **The docs page is generated**: `docs/template-fields.md` holds `fields.page()` between two
   markers, and a test compares them; another checks every `CHANGED` path against the
   CHANGELOG.
6. **Separate from the JSON export's `schema_version` (#5), with the same rule.** The template
   context holds sentences Sijl wrote and escaped text, shaped for Markdown; the export will
   hold raw data for programs. A sentence can be reworded without touching the export, and a
   raw value added to the export means nothing to a template, so one number would be raised for
   changes that do not concern its readers.

## Alternatives considered

- **Sijl's own version as the contract** (a template checks `{{ version }}`). Rejected: every
  release changes it, so it cannot tell a template whether its names still exist.
- **Documenting the fields by hand only.** Rejected: a list nobody checks drifts from the code
  at the first new field; generating it and testing it costs one function.
- **Discovering the fields only from the code, with no registry.** Rejected: there would be no
  place for "since" and "renamed to", and a removal would pass unnoticed.
- **One version for the template context and the JSON export.** Rejected (decision 6).
- **Keeping old names working as aliases after a rename.** Rejected for now: a field read under
  two names hides which one a template uses, and the sandbox's field set stays smaller; the
  message gives the new name at once.
- **A template declaring the version it needs** (`{# sijl-context: 1 #}`). Not now: a template
  can test `context_version` itself; possible later if users ask.

## Consequences

- Adding a field means a line in `FIELDS` with the version it ships in, the snapshot updated
  (`UPDATE_GOLDEN=1`) and the docs page regenerated; the tests say so when one is missing.
- Renaming or removing one means a major release: `CONTEXT_VERSION` raised, a `CHANGED` entry,
  a CHANGELOG line naming both paths.
- The golden test's history must keep every field present: a field only some reports have
  needs the scenario to have it too, or the walk cannot see it.
- The JSON export (#5) should follow the same rule for its `schema_version`.
