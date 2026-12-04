# `configedit.py` — how `sijl identities --add` writes the config file

User page: [`docs/identities.md`](../../identities.md#adding-your-addresses---add). Issue #1,
decision D7 of [ADR 0005](../decisions/0005-sijl-identities.md). The command around it:
`cli.identities()` (`_plan_add()`, `_add()`).

## What it does

```
plan(path, addresses, scanned) → Edit(path, old, new, added, already)   reads only
diff(edit)                     → the unified diff shown before the question
write(edit, scanned)           → the new text in place, decided again   only after a yes
```

- `plan()` reads the file (no file yet: `old` is `None`), parses it with `tomllib`, splits the
  given addresses into `added` and `already` (ignoring case, as `identity.emails` is matched; a
  repeat is one address), edits the text (`_edited()`) and **proves** the edit: the new text,
  parsed, must equal the old data with only `identity.emails` grown by `added`. Anything else
  raises `EditRefused` with the line to add by hand.
- `write()` checks again that the file is not inside a scanned repository and that it still
  holds `old`, then writes a new file beside it and moves it over the name.

## Why it is built this way

### A text edit, proven, instead of a TOML library

The config file is the user's: it holds comments ("# work laptop", "# keep this period"). A
writer that rebuilds the file from parsed data (`tomli-w`) drops every comment; a library that
keeps them (`tomlkit`) is a new dependency for one list, and still needs a check that it wrote
what was meant. So the edit is text, where a person would type it:

1. `emails = [...]` under `[identity]`: the addresses go before its `]` (`_list_end()` finds it,
   skipping strings and comments), on one line if the list is on one line, one per line with
   the list's own indent and comma style if it is written over several;
2. no `emails` line: one under the `[identity]` header;
3. no `[identity]` table: one at the end, after a blank line.

Line ends (`\r\n`) are kept: the file is read and written as bytes, never through Python's
newline translation, and cut into lines at `\n` only (`_lines()`): `str.splitlines()` also cuts
at U+2028 and the like, which TOML allows inside a comment, and the edit would split the
comment.

The proof is what makes this safe: whatever the layout, a wrong edit cannot be written. A
dotted `identity.emails = [...]` at the top, an inline table, a string over several lines or
anything the scanner misreads makes the new text parse differently (or not at all), so
`plan()` refuses before anything is shown. `test_a_wrong_edit_is_caught_by_reading_the_new_text_back`
replaces `_edited()` with one that also changes another setting, and the proof catches it.

### Addresses written as TOML strings

`_quoted()` escapes `"` and `\` and writes control characters and every character
`text.hides()` flags (C1 controls, a right-to-left override) as `\uXXXX`, so any address a
history holds is written as a valid string that reads back as given, and a `cat` of the file
shows what it holds. A byte that is not UTF-8 on the command line reaches Python as a lone
surrogate: `plan()` refuses it, since it cannot be written. The diff and every message go
through `printable()` in `cli.py`.

### Refused, and the file left as it was

- **Anything but a regular file**: opened with `O_NONBLOCK` and checked with `fstat`, so a FIFO
  in its place is refused instead of waiting forever for a writer.
- **A symbolic link** (`O_NOFOLLOW` when reading, in `plan()` and again in `write()`).
  `os.replace()` would replace the link itself with a file, cutting the link a dotfiles setup
  relies on; following it could lead anywhere. The refusal names the file it leads to, to give
  with `--config`.
- **Inside a scanned repository.** The config file's folder and every folder above it are
  compared with each repository's work trees and git dirs **by identity**
  (`(st_dev, st_ino)`, `outfile.Place`), as `--out` is, so `.GIT`, another Unicode spelling or a
  link to the folder cannot pass. The repositories are every one discovery found
  (`Listing.repos`), not only those read: one whose history could not be read is still a
  repository. Unlike `--out`, there is no "exactly given" exception: Sijl never writes into a
  repository it reads. Checked in `plan()` (before anything is printed) and again in `write()`,
  on the folder it opened (below).
- **Changed since it was read** (or made since Sijl looked): `write()` reads it again and
  compares with `old`. The user may have edited it while the question waited.

### Written as `--out` writes

`write()` opens the folder from `/` down, one component at a time, never through a link
(`outfile.open_folder()`, the walk `--out` uses), and decides on what it opened: the identities
of every folder on the way are compared with the repositories, and the file is read again and
replaced relative to that descriptor. A folder swapped for a link after `plan()` is refused.
A temporary file in the same folder (`O_CREAT | O_EXCL | O_NOFOLLOW`, 0600 while written),
flushed to disk, given the old file's permissions (a new file stays 0600: it holds your
addresses), then `os.replace()` over the name, relative to the opened folder. A crash leaves the
old file or the new one, never half of either; a failure removes the temporary file. A missing
folder is made 0700.

## Gotchas

- **The CLI decides what may be asked for; this module decides what may be written.** "Not you"
  (D5) and `--author-email` are refused in `cli.py`, which has the listing; a link, a scanned
  repository and an unknown layout here.
- **`already` is compared with the file's list**, not with the addresses configured for this
  run: with `$SIJL_EMAILS` set, the run's list is the variable's, and the command says so.
- **Keep the patterns anchored on a literal.** `_TABLE` and `_EMAILS` match a line with its
  indent cut off (`_indent()`): a pattern starting with `[ \t]*` restarts at every blank of a
  long run (`tests/test_regex_budget.py`).
- Tests: `tests/test_configedit.py` (every layout, every refusal, permissions, line ends, the
  proof) and `tests/test_cli_identities_add.py` (the question, no terminal, "not you",
  `$SIJL_EMAILS`, a config file inside a scanned repository, a hostile address).
