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
  FILE; a line of FILE replaces the repository's line for the same old address, field by field
  (a line without a new name keeps the name), and every other line of both applies. A line
  naming an old name and address is preferred over one naming the address alone, wherever each
  is (found by the independent review);
- a `-c mailmap.file=` replaces a `mailmap.file` from `~/.gitconfig` (one value of the key);
- a FILE that does not exist, or is a folder, is skipped silently with exit code 0, and one git
  cannot read only gets a warning on its error stream, which Sijl shows only when git fails;
- a `mailmap.file` in `~/.gitconfig` is already applied to Sijl's reads today, since Sijl keeps
  `HOME` and the user's global config.

## Decision

1. **A Sijl setting**, `identity.mailmap` (and `$SIJL_MAILMAP`; no flag): the path to a file in
   git's mailmap format. `sijl config show` lists it with its source.
2. **git applies it**: `GitRunner(mailmap=path)` adds `-c mailmap.file=<path>` to every command,
   after the fixed safe settings. Sijl never reads the file's text.
3. **git's precedence, unchanged and documented**: the repository's `.mailmap`, then yours,
   yours replacing its line for the same address, with git's two exceptions (a line naming the
   old name too wins; a line without a new name keeps the name) in the docs and pinned by
   tests. Matching stays exact: the address as written or after the mailmaps.
4. **Checked before the scan**: the path must be a regular file that opens for reading; a
   missing file, a folder or one without permission stops the run with exit code 2, naming
   the setting and where it was set.
5. **Absolute paths only** (after `~` is expanded): a relative path is refused when the settings
   are read.
6. **Every command that reads authors uses it**, the digest's redactor included: `cli._git()`
   builds that runner for `report`, `digest`, `ask` and `identities`.
7. **`sijl identities` keeps its words**: "`.mailmap`" in its lines covers your file too, which
   the docs say; the JSON's `mailmap` list already shows each address as mapped.
8. **A name rides on an address only when a mailmap gave it.** The review found that a line
   mapping an address alone (`<alex@…> <pair@station…>`) keeps the name as written, and the
   digest's redactor then took a colleague's name for the user's, because it came with the
   user's address. `git.mailmapped()` now gives the redactor the name after the mailmaps only
   when a mailmap changed it. The gap existed with a repository's `.mailmap` too; it is closed
   for both.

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
- **Only document "write your name in every line".** Rejected (decision 8): a privacy rule
  that depends on how a file is written fails silently the day one line is not.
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
- A user whose own name was only ever written under an address mapped by a line without a
  name sees it replaced in their own digest: the safe side of decision 8.
- Any later setting git would ignore silently when wrong gets the same check before the scan
  (`docs/dev/code/git.md`).
