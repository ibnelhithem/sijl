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
  reads authors (`report`, `digest`, `ask`, `identities`), and `digest` and `ask` build their
  redactor's runner the same way: a name only your mailmap gives must be found to be replaced.
  `digest.redactor_for(git=None)` still builds a plain `GitRunner()`, which tests rely on; both
  CLI callers pass `_git(loaded)`, and `tests/test_personal_mailmap.py` fails if either stops.
  `sijl repos` and the `--out` checks (`places()`) read no authors and keep a plain
  `GitRunner()`.

## Your mailmap (issue #15)

What git does with `-c mailmap.file=FILE` (checked with git 2.43; `tests/test_personal_mailmap.py`
pins the points Sijl depends on):

- it reads the repository's `.mailmap` (or `mailmap.blob`, `HEAD:.mailmap` in a bare
  repository) first, then FILE. A line of FILE replaces the repository's line for the same old
  address, field by field: a line without a new name changes only the address and keeps the
  name. A line naming an old name **and** address is preferred over one naming the address
  alone, wherever each is;
- it replaces a `mailmap.file` from any git config (global or the repository's own): git keeps
  one value of the key, and the command line's is last;
- a FILE that does not exist, or is a folder, is skipped **without a word**, exit code 0; one it
  cannot read gets a warning on git's error stream, which Sijl shows only when git fails.

That last point is why `cli._git()` checks the file before anything is read
(`_unreadable()`): one `stat()`, then a regular file opened and closed, never read, since the
mailmap format is git's to parse (the danger zone's "never parse git's formats yourself").
Every `OSError` becomes a reason (`it does not exist` for ENOENT and ENOTDIR, the system's words
otherwise), a FIFO is refused before any open could wait for a writer, and the run stops with
exit code 2, naming `identity.mailmap`, the path `~` led to, and where it was set
(`set in <config file>` or `set by $SIJL_MAILMAP`). A `~name` of no user is refused earlier, by
`Settings`.

The path is absolute by then: `Settings` refuses a relative one (git runs in each repository's
folder, so a relative path would be a different file in each) and `_git()` expands `~`.

## Names after the mailmaps (`git.mailmapped()`)

A mailmap line that maps an address alone (`<alex@example.test> <pair@station.test>`) makes git
keep the name as written: a colleague's commit at a shared station reads
`Sam Colleague <alex@example.test>` after the mailmaps. The digest's redactor keeps a name as
the user's when it comes with one of the user's addresses, so that pair would make Sam's name
the user's. `mailmapped(written, mapped)` gives the redactor a person after the mailmaps with
the name only when a mailmap changed it, and None when nothing changed; `parse_people_z()` (the
whole history, author and committer) and `collect.authors_of()` (pass 1) both use it. A name is
then the user's only when it was written with one of their addresses, or a mailmap line gave it
with one. The cost is on the safe side: the user's own name, if only ever written under an
address mapped this way, is replaced in their digest.

## What a change must keep

- **Nothing between `_SAFE_CONFIG` and the command may undo it.** A new `-c` goes after the safe
  settings only if it cannot run a program or reach the network; `mailmap.file` names a file git
  reads, nothing more.
- **Every runner of a command built by `_git(loaded)`, its redactor's included.** A
  `GitRunner()` built without the mailmap would read the same history under other names, and
  redaction would miss them.
- **A name rides on an address only when a mailmap gave it** (`mailmapped()`): a new place that
  collects people after the mailmaps uses it.
- **Check what git would skip silently.** A setting git ignores when it is wrong needs Sijl's
  own check, before the scan, with the setting's name in the message.
