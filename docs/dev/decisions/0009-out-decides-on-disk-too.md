# 0009. `--out` decides by what is on disk, not only by what discovery found

**Status:** proposed
**Date:** 2026-12-07
**Issue:** #49

## Context

`report --out` and `digest --out` promise never to write into a repository (unless the path is
given exactly) and never into git's own files, where a file can change what git does. Since
1.0.0 the promise was kept by comparing the target's folders, by identity, with the
repositories discovery found (`outfile.places()`); the only check that did not depend on
discovery was the file's own name (a file named `.git`).

Issue #49 found that the places were built from the repositories whose history was read, not
from every one found. Its fix (`Report.discovered`) closed that case, and the independent review
of the fix then showed, on throwaway repositories, that discovery itself cannot be the source of
truth. Each of these was written with exit code 0, by both commands:

- a path through the `.git` folder of a clone inside a work tree Sijl read
  (`app/vendor/lib/.git/hooks/pre-commit`): discovery never searches inside a repository;
- a repository under a pruned folder, or outside every root (`.archive/old/.git/config`:
  overwritten, and git then refused that repository with "bad config line");
- a repository git refused to open, so discovery recorded a skipped path and no repository: a
  corrupt HEAD, a hollow `.git` folder, a `.git` file pointing nowhere, a bare repository under
  `safe.bareRepository=explicit` and, from reading the code (it could not be simulated there),
  another user's repository; a relative `--out review.md` from inside each was written too;
- a linked worktree moved with `mv`: git still lists its old path, so its new folder was no
  repository's work tree.

## Decision

`outfile._walk()`, which already opens the target's folder one component at a time from `/`
without following links, also looks into every folder it opens: five `lstat`s inside it
(`_looked_at()`), nothing read, no link followed.

1. **A git dir is refused whatever discovery found**: a folder named `.git` in any spelling, or
   one with git's own layout, as git's own test (`is_git_directory()`) finds one — a HEAD that
   is not a folder, and either `objects` and `refs` (folders, or links: git follows them) or a
   `commondir` file (git reads the rest from the git dir it names) — so a bare repository, a
   separate git dir or a linked worktree's own git dir, under any name. The second review
   found the first version of this test narrower than git's (links and `commondir` missed).
2. **A folder holding a `.git` entry** (folder, file or link) is the top of a work tree, found
   or not. Under the nearest such folder the work-tree rule applies: a relative path, or one a
   link leads into, is refused with the exact path to give; the exact path is written.
3. **The found repositories still count**, by identity and first, so their messages name them
   (`of the repository app`), and a linked worktree git lists outside every walked folder is
   still known.
4. The messages say "the repository", not "the scanned repository": a repository found but not
   read, or never found, was not scanned.

## Alternatives considered

- **Refuse only the folders named `.git`.** Rejected: a bare repository (`mirror.git`) or a
  separate git dir has git's files under another name, and a hook there runs as any other.
- **Make discovery report every folder holding a `.git`, readable or not, and keep comparing
  identities only.** Rejected: discovery prunes folders by rule, stops at a repository and
  stops at a depth, on purpose, for the report; `--out` would still miss a clone inside a
  project or a repository outside every root. What is on disk along the one path to be written
  is both complete for that path and cheap.
- **Ask git about each folder on the way (`git rev-parse` per folder).** Rejected: a process per
  folder, git's refusals (another user's repository) answer nothing, and a crafted repository's
  config would run inside git for a question `lstat` answers.
- **Treat a folder holding `.git` as git's own files (never write there).** Rejected: a project's
  work tree is the user's own, and writing a report there on purpose, by its exact path, is
  allowed for found repositories already.

## Consequences

- "Never into git's own files" is now true of every git dir on the path that git would find by
  its files, found by Sijl or not, and the user docs say so without exceptions for repositories
  Sijl could not read.
- A home folder that holds a `.git` (settings kept in git) makes every relative `--out` under it
  "inside a repository": the refusal gives the full path, and the docs name the case.
- What remains unseen has nothing on disk to see: a folder with none of that layout and no
  `.git` name, which git uses only when told to by environment variables (`GIT_DIR`,
  `GIT_OBJECT_DIRECTORY`), and a work tree with no `.git` entry at all, used only through
  `GIT_DIR`.
- `configedit.py` (`identities --add`) still compares by identity only; it writes the config
  file the user named, a different decision.
- The cost is five `lstat`s per folder of the target's path, a few dozen system calls a run.
