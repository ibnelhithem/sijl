# `outfile.py`: where `--out` may write, and how it writes

User pages: [`docs/report.md`](../../report.md#where---out-writes) and
[`docs/digest.md`](../../digest.md). Issue #49 (every repository found, read or not, and what is
on disk), [ADR 0009](../decisions/0009-out-decides-on-disk-too.md). The module's docstring
states the rules; this page covers how the pieces fit and what a change must keep.

## What it does

```
places(repos, git)              → [Place]   each repository's work trees and git dirs, by identity
check(given, places, cwd=…)     → None; OutRefused, or OSError (a missing folder, say)
write(given, text, places, cwd=…)                       decides again, then writes
open_folder(folder)             → (fd, identities)      the same walk, for configedit.py
check_new(given, places, cwd=…, flag=…)    → None, or OutRefused: the rules, and no such name yet
create_new(given, places, cwd=…, flag=…)   → an open binary file, made O_EXCL | O_NOFOLLOW, 0600
_looked_at(fd, path)            → _Folder   five lstats in each folder walked: git dir? work tree?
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
commit to be readable), and a `GitError` there is ignored: a repository that cannot answer still
counts with its main work tree and its git dir. That call runs only with `--out`, and is bounded
by Sijl's probe timeout (`git.PROBE_TIMEOUT`, 10 s, `GitRunner.run_quick()`); a repository
where git hangs pays it once more after collection's, and its linked worktrees are then known
only by what is on disk (next section).

### What is on disk, whatever discovery found (ADR 0009)

Discovery cannot know every repository a path may lead into: a clone inside a work tree
(discovery never searches inside a repository), one under a pruned folder or outside every root, one git
refused to open (another user's, a corrupt HEAD, a hollow `.git`, a `.git` file pointing
nowhere: a `Skipped`, no `Repo`), a linked worktree moved with `mv` (git still lists its old
path). So `_walk()` also looks into every folder it opens (`_looked_at()`, five `lstat`s, nothing
read, no link followed):

- **a git dir**: named `.git` in any spelling, or git's own layout as git's
  `is_git_directory()` finds one — a HEAD that is not a folder, and either `objects` and `refs`
  (folders, or links: git follows them, so `lstat` must count a link) or a `commondir` file
  (git reads the rest from the git dir it names): a bare repository, a separate git dir, a
  linked worktree's own git dir. Nothing under one is written.
- **a work tree's top**: it holds a `.git` entry (folder, file or link). The nearest one above
  the file decides: a relative path or a link there is refused, the exact path is written.

Both are checked on the folders opened before a link too (`_Link.opened`), and the found
repositories' identities are checked first, so their messages name them. A home folder that
holds a `.git` (a settings repository) makes every relative path under it "inside a
repository": the docs say to give a full path.

**What is still not seen:** a folder with none of that layout and no `.git` name, which git
uses only when environment variables point it there (`GIT_DIR`, `GIT_OBJECT_DIRECTORY`), and a
work tree with no `.git` entry at all (one used only through `GIT_DIR`): nothing on disk says it
is a repository.

### Identities, never spellings

A `Place` holds `(st_dev, st_ino)` of each work tree, each git dir and each work tree's `.git`
entry (`lstat`: a linked worktree's `.git` is a file). The path to write is compared by what
the file system says each folder **is**: on a case-insensitive file system `.GIT` is `.git`,
and a name can come in another Unicode normalisation, so comparing strings would miss both.
`Place.work_trees[0]` names the repository's folder in messages (`_into()`); `git_dirs` is
kept beside it but never shown.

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

### A new file, never an existing one (`sijl ask --preview-file`, issue #3)

`check_new()` and `create_new()` take the same decision as `--out` (`_decide()`, with `flag` in
every message) and add one rule: nothing may exist at that name yet — a file, a link, a dangling
link, a hard link or a folder. `check_new()` runs before the scan (with no places) and again with
every repository found; `create_new()` decides a third time on the folder it opens, then creates
the file there with `O_CREAT | O_EXCL | O_NOFOLLOW` and mode 0600, so a name that appeared since
the check is refused (`FileExistsError` becomes `OutRefused`), and a link at the name is never
followed. It returns the open file: the caller (`cli._KeptRequests`) appends every request to
the very file created and never reopens it by name. [ADR 0011](../decisions/0011-keep-the-requests-sent.md).

## What a change must keep

- **A new command that writes a file the user names** (as `sijl ask --preview-file`, #3) builds its places
  from every repository discovered, never from the ones read.
- **`check()` before any expensive work**, `write()` with the same places at the end.
- **No path string comparison** for "inside a repository": identities and what `lstat` sees in
  each opened folder; the only name compared is `.git`, case-folded.
- **Both sources**: the found repositories (by identity) and what is on disk (`_looked_at()`).
  Dropping the second reopens every case ADR 0009 lists.
- The messages name the full path to give instead (`_into()`), never a guess at what the user
  meant.
