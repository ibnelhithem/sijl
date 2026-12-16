# 0013. A personal mailmap: git's `mailmap.file` from a Sijl setting, checked before the scan

**Status:** proposed
**Date:** 2026-12-16
**Issue:** #15

## Context

Sijl counts a commit as yours when its author address, as written or after the repository's
`.mailmap`, is one of `identity.emails`. Commits made under an old address (an old laptop, a
former employer's address on a personal project) count only where a repository's `.mailmap`
maps them, and most repositories have none. Sijl never writes into a repository, so it cannot
add one; the user can list every old address in `identity.emails`, but then each address is
its own row everywhere, and the names written with them stay as they were.

git has the mechanism already: `mailmap.file` names an extra mailmap applied on top of the
repository's own. Checked with git 2.43 in a throwaway repository:

- `git -c mailmap.file=FILE log --format=%aE` reads the repository's `.mailmap` first, then
  FILE; for an address both map, FILE's line wins, and every other line of both applies;
- a `-c mailmap.file=` replaces a `mailmap.file` from `~/.gitconfig` (one value of the key);
- a FILE that does not exist, or is a folder, is skipped silently with exit code 0;
- a `mailmap.file` in `~/.gitconfig` is already applied to Sijl's reads today, since Sijl keeps
  `HOME` and the user's global config.

## Decision

1. **A Sijl setting**, `identity.mailmap` (and `$SIJL_MAILMAP`; no flag): the path to a file in
   git's mailmap format. `sijl config show` lists it with its source.
2. **git applies it**: `GitRunner(mailmap=path)` adds `-c mailmap.file=<path>` to every command,
   after the fixed safe settings. Sijl never reads the file's text.
3. **git's precedence, unchanged and documented**: the repository's `.mailmap`, then yours,
   yours winning for an address both map. Matching stays exact: the address as written or
   after the mailmaps.
4. **Checked before the scan**: the path must be a regular file that opens for reading; a
   missing file, a folder or one without permission stops the run with exit code 2, naming
   the setting and where it was set.
5. **Absolute paths only** (after `~` is expanded): a relative path is refused when the settings
   are read.
6. **Every command that reads authors uses it**, the digest's redactor included: `cli._git()`
   builds that runner for `report`, `digest`, `ask` and `identities`.
7. **`sijl identities` keeps its words**: "`.mailmap`" in its lines covers your file too, which
   the docs say; the JSON's `mailmap` list already shows each address as mapped.

## Alternatives considered

- **Document `mailmap.file` in `~/.gitconfig` and add nothing.** Rejected: it already works, but
  it changes every `git log` the user runs, `sijl config show` cannot show it, and a typo in its
  path is silent, so a report quietly misses commits. It stays documented as what
  `identity.mailmap` replaces.
- **Parse the mailmap in Sijl and map addresses in Python.** Rejected: git's format has four
  line forms, comments and name-specific entries, and git already applies it everywhere Sijl
  reads names (`%aN`, `%aE`, `%cN`, `%cE`); a second parser could disagree with git, and the
  danger zone says git's formats are git's to parse.
- **Apply it only to the report.** Rejected: `identities` would then list addresses the report
  counts, and the redactor would not know names only the file gives, so the digest sent to
  Claude could keep a colleague's name.
- **Let git skip a missing file.** Rejected: the user set the path to count more commits; a typo
  that silently counts none is the worst outcome ("No silent loss").
- **Accept a relative path, relative to the config file.** Rejected: one more rule to learn for
  a path written once; `~/…` covers the usual place.
- **Combine it with a `mailmap.file` from git config.** Not possible: git reads one value of the
  key, and the command line's wins.

## Consequences

- With `identity.mailmap` set, a `mailmap.file` in `~/.gitconfig` no longer applies to Sijl's
  reads; the docs say so.
- A mailmap that maps a colleague's address onto one of yours makes their commits yours, exactly
  as a repository's `.mailmap` would: the file is the user's own statement.
- The file is personal data: Sijl reads it only through git and never writes or copies it. A
  colleague's name it gives is replaced in the digest like any other name, before anything is
  sent to Claude.
- Any later setting git would ignore silently when wrong gets the same check before the scan
  (`docs/dev/code/git.md`).
