# `outfile.py`: where `--out` may write, and how it writes

User pages: [`docs/report.md`](../../report.md#where---out-writes) and
[`docs/digest.md`](../../digest.md). Issue #49 (every repository found, read or not). The
module's docstring states the rules; this page covers how the pieces fit and what a change
must keep.

## What it does

```
places(repos, git)              → [Place]   each repository's work trees and git dirs, by identity
check(given, places, cwd=…)     → None, or OutRefused   decides, writes nothing
write(given, text, places, cwd=…)                       decides again, then writes
open_folder(folder)             → (fd, identities)      the same walk, for configedit.py
```

`cli.report()` and `cli.digest_command()` call `places(summary.discovered, …)` once, only when
`--out` is given, then `check()` **before** rendering (a refusal costs nothing) and `write()`
after. `cli.identities()` builds the same places for `--add` from `Listing.repos`, and
`configedit.write()` opens the config file's folder with `open_folder()`.

## Why it is built this way

### Every repository found, not only the ones read (issue #49)

`places()` describes the repositories it is given; the caller decides which. It must be every
repository **discovery** found (`Report.discovered`, `Listing.repos`), not the ones whose
history was read (`Collection.repos`). A repository whose history failed (a missing object, a
git command that timed out, a parse error) is listed under *Not scanned* but is still a
repository: its work tree is someone's project, and its hooks still run. In 1.0.x the report
and the digest gave only the repositories read, so `--out <broken>/.git/hooks/pre-commit`
was written; `tests/test_cli_out.py::test_a_repository_that_could_not_be_read_is_still_never_written_into`
holds the fix for both commands.

`places()` itself only asks git for the linked worktrees (`git worktree list`, which needs no
commit to be readable), and a `GitError` there is ignored: a repository that cannot answer still counts with
its main work tree and its git dir.

**Known limit:** a folder discovery could not open as a repository at all (git refused it,
say for another user's ownership; a `.git` file pointing nowhere; a `.git` folder git cannot
open) gives no `Repo`, only a `Skipped` path, so it has no `Place`. A file named `.git` is still
never written, whatever the folder; anything else in such a folder follows the rule for a
folder outside every repository.

### Identities, never spellings

A `Place` holds `(st_dev, st_ino)` of each work tree, each git dir and each work tree's `.git`
entry (`lstat`: a linked worktree's `.git` is a file). The path to write is compared by what
the file system says each folder **is**: on a case-insensitive file system `.GIT` is `.git`,
and a name can come in another Unicode normalisation, so comparing strings would miss both.
`Place.work_trees` and `git_dirs` (real paths) are kept only for messages.

### Decided on the folders it opened

`_decide()` opens the target's folder one component at a time from `/` with `O_NOFOLLOW`
(`_walk()`), so every folder it compares is the one it will write into. A link on the way
raises `_Link` with the folders opened so far:

- a link **inside** a work tree (one the repository committed: `reports/` → another
  repository's `.git/hooks`) is refused, because the repository decided where the file lands;
- a link **outside** every work tree (`~/notes` → `~/code/app/notes`) is followed by opening
  where it leads (`realpath`), again without links, and the file may then only land outside a
  work tree: inside one it needs the exact path, with no link.

`write()` calls `_decide()` again rather than trusting `check()`: a link swapped in between
the check and the write lands on the second decision. The file is a new temporary file in the
opened folder (`O_CREAT | O_EXCL | O_NOFOLLOW`, 0600 while written, 0644 when done, `fsync`),
then `os.replace()` over the name, which replaces a link or a hard link at that name rather
than writing through it.

## What a change must keep

- **A new command with `--out`** (the planned `sijl ask --preview-file`, #3) builds its places
  from every repository discovered, never from the ones read.
- **`check()` before any expensive work**, `write()` with the same places at the end.
- **No path string comparison** for "inside a repository": identities only.
- The messages name the full path to give instead (`_into()`), never a guess at what the user
  meant.
