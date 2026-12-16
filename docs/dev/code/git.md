# `git.py`: the command line every git call gets

User page for the mailmap: [`docs/configuration.md`](../../configuration.md#your-own-mailmap-identitymailmap).
Issue #15, [ADR 0013](../decisions/0013-a-personal-mailmap.md). The module's docstring lists the
protections; this page says how a command is put together and what a change must keep.

## One command, from left to right

```
git -C <repository> --no-pager --no-replace-objects
    -c core.fsmonitor=false -c core.quotePath=false -c log.showSignature=false -c color.ui=false
    [-c mailmap.file=<your mailmap>]
    <the command's own arguments>
```

with the environment `safe_env()` builds: every inherited `GIT_*` variable dropped but the five
in `_KEEP` (where config lives, how ssh runs), optional locks off, prompts off, no transport
(`GIT_ALLOW_PROTOCOL=none`), no lazy fetch, English messages.

- **`_SAFE_CONFIG` comes from the command line** because a command-line setting outranks every
  config file: a repository's own `.git/config` cannot turn `core.fsmonitor` back on (it names a
  program git would run).
- **`-c mailmap.file=…`** is there only when `identity.mailmap` is set: `GitRunner(mailmap=path)`
  stores it, and `_run()` puts it after the safe settings and before the command's arguments.
  `version()` does not get it (it reads no history).
- **Every command a runner runs gets the same line**, so the runner a command builds decides,
  once, whether your mailmap applies. `cli._git(loaded)` builds the runner of every command that
  reads authors (`report`, `digest`, `ask`, `identities`), and the digest's redactor gets that
  same kind of runner: a name only your mailmap gives must be found to be replaced.
  `sijl repos` and the `--out` checks (`places()`) read no authors and keep a plain
  `GitRunner()`.

## Your mailmap (issue #15)

What git does with `-c mailmap.file=FILE` (checked with git 2.43, and pinned by
`tests/test_personal_mailmap.py`):

- it reads the repository's `.mailmap` (or `mailmap.blob`, `HEAD:.mailmap` in a bare
  repository) first, then FILE; for an address both map, FILE's line wins;
- it replaces a `mailmap.file` from any git config (global or the repository's own): git keeps
  one value of the key, and the command line's is last;
- a FILE that does not exist, or is a folder, is skipped **without a word**, exit code 0.

That last point is why `cli._git()` checks the file before anything is read: it must exist, be a
regular file and open for reading, or the run stops with exit code 2, naming
`identity.mailmap` and where it was set (`set in <config file>` or `set by $SIJL_MAILMAP`). The
check opens the file and closes it; it never reads a line: the mailmap format is git's to parse
(the danger zone's "never parse git's formats yourself").

The path is absolute by then: `Settings` refuses a relative one (git runs in each repository's
folder, so a relative path would be a different file in each) and `_git()` expands `~`.

## What a change must keep

- **Nothing between `_SAFE_CONFIG` and the command may undo it.** A new `-c` goes after the safe
  settings only if it cannot run a program or reach the network; `mailmap.file` names a file git
  reads, nothing more.
- **One runner per command, the same for its redactor.** A second `GitRunner()` built without
  the mailmap would read the same history under other names, and redaction would miss them.
- **Check what git would skip silently.** A setting git ignores when it is wrong needs Sijl's
  own check, before the scan, with the setting's name in the message.
