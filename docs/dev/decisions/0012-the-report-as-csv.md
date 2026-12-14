# 0012. The report as CSV: one table per run, the JSON's columns, formulas shown as text

**Status:** proposed
**Date:** 2026-12-14
**Issue:** #5

## Context

The JSON export (ADR 0010) serves programs. A spreadsheet wants a flat table instead, and the
issue asks for `--format csv` with "one flat table per run, chosen with `--table
commits|deliveries|tickets`", cells starting with `=`, `+`, `-`, `@`, a tab or a carriage return
neutralised against formula injection, totals equal to the Markdown's, and only the data on
standard output.

Commit subjects, merge request titles and folder names are text other people may have written.
A spreadsheet runs a cell that starts with `=` (and in some programs `+`, `-`, `@`, or those after
a tab or carriage return) as a formula: `=HYPERLINK("https://…","click")` becomes a link, and some
programs once ran commands from such cells. OWASP's advice for CSV injection is to make every such
cell start with a `'`, which spreadsheets show as text.

## Decision

1. **One table per run** (`--table commits|deliveries|tickets`, required with `--format csv`, a
   usage error otherwise): a CSV file holds one table, and three files are clearer than one file
   with three header rows.
2. **The JSON's list, the JSON's names**: `report_csv()` writes `report_data()`'s list (every
   counted commit with its repository's name and path; every delivery; every ticket), so its
   totals are the JSON's and the Markdown's. A nested object is flattened (`lines.added` →
   `lines_added`), a list joined with a space; a test compares the columns with the schema.
3. **Plain values**: `null` an empty cell, booleans `true`/`false`, RFC 4180 quoting with `\r\n`
   line ends, UTF-8 with no byte order mark.
4. **Text**: `printable()` first (one line per cell, nothing a terminal acts on), then the
   formula rule: a cell starting with `=`, `+`, `-`, `@`, a tab or a carriage return gets a
   leading `'`. Nothing else is changed: `=` inside a cell stays as written.
5. **The caveats go to the error stream** as `sijl: caveat: …` lines, after the table: standard
   output is only the table, and nothing the report left out goes unsaid.
6. **Versioning follows the JSON**: a column is renamed or removed only when its field is, with a
   raised `schema_version`; a new column goes at the end of its table.

## Alternatives considered

- **All three tables in one file, or a zip of three.** Rejected: a spreadsheet opens one table per
  CSV file; a zip is another format to read, and the JSON already carries everything at once.
- **A tab or a space instead of `'`** before a formula-like cell. Rejected: a tab is itself on
  the list of risky first characters in some programs, and a space changes the text a script
  reads back; `'` is what spreadsheets treat as "this is text" and what OWASP recommends.
- **Quote every cell and rely on that.** Rejected: quoting is a CSV matter; a spreadsheet still
  evaluates a quoted `"=1+1"`.
- **Drop the risky characters.** Rejected: it changes the evidence (`-fixed the build` is a real
  subject); a leading `'` is visible and reversible.
- **A byte order mark for Excel.** Rejected: Python's `csv` and many other readers then see it
  as part of the first column's name (`\ufeffrepository`). Excel may show non-ASCII text wrongly
  when it opens a UTF-8 file without one; importing the file as UTF-8 reads it correctly, and
  `docs/export.md` says so.
- **Caveats as a last row, or a fourth table.** Rejected: a prose row breaks every reader that
  expects data, and a fourth `--table` would be easy to forget; the error stream is where the
  command's other notes go.

## Consequences

- A reader of a CSV cell starting with `'` must know it was added: `docs/export.md` says so, and
  the JSON carries the text without it.
- A script that wants the caveats with a table saves the error stream (`2> caveats.txt`).
- Columns are a public interface like the JSON's fields; the golden tables in
  `tests/golden/report_*.csv` make every change visible in review.
