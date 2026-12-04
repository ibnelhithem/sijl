# `refreshed.py`: when a repository's remote branches were last refreshed

User pages: [`docs/report.md`](../../report.md#how-old-that-picture-is) and
[`docs/repos.md`](../../repos.md). Issue #6, [ADR 0006](../decisions/0006-how-old-the-remote-picture-is.md).

## What it does

```
refreshed(git, repo)             → Refreshed(at, unknown)   two git commands + a stat per git dir
out_of_date(last, stale_after, today) → bool                 scan.stale_after, written as --last
age(at, today)                   → "today", "1 day ago", "63 days ago"
described(last, today, stale_after) → the line `sijl repos` prints under a repository
```

`report.build_report()` asks it for every repository read (`Report.refreshed`), and
`report.refresh_caveats()` turns that into at most two *Caveats* lines. `cli.repos()` asks it for
every repository found and passes the answers to `discover.listing()` / `render_listing()`.

## Why it is built this way

### Two dates, because each misses something

- `FETCH_HEAD`'s modification time: every `git fetch` and `git pull` writes it, **even when
  nothing changed**, but a fresh clone has none, and `fetch.writeFetchHEAD=false` or
  `--no-write-fetch-head` skips it. A fetch in a linked worktree writes that worktree's own
  (`<common dir>/worktrees/<id>/FETCH_HEAD`), so every git dir is looked at (`_git_dirs()`:
  `scandir`, folders only, never through a link).
- The remote-tracking reflogs: a clone writes `clone: from <url>` and a fetch or pull that moves
  a branch writes `fetch …` / `pull …`, but a fetch that brings nothing writes no entry, and a
  bare repository keeps no reflogs by default.

The newest of all of them is the answer. Neither date alone would do: a clone never fetched
since has only the reflog; a clone fetched every day with nothing new has only `FETCH_HEAD`.

### git prints the dates; the messages never reach Sijl

`git log --walk-reflogs --glob=refs/remotes --basic-regexp --grep-reflog=^fetch
--grep-reflog=^pull --grep-reflog=^clone: --format=%gd --date=unix` lets git choose the entries
and print only `origin/main@{1796392582}`. A clone's message names the remote's URL, which can
hold a password or a token (the danger-zone rule: remote URLs are hostile and may hold secrets),
so Sijl never asks for it. `--basic-regexp` is given because a repository's own config can
change the pattern type (`grep.patternType`); `--date=unix` and `--format` override `log.date` and
`format.pretty` the same way. A ref name cannot hold `@{`, so the last one starts the date
(`_stamp()`).

- `--glob` that matches nothing prints nothing: `git log --walk-reflogs` with no revision would
  walk HEAD's reflog instead, whose `pull:` entries are not a refresh of the remote branches.
  Checked by hand (git 2.43); the `for-each-ref` check runs first anyway, so a repository with
  no remote branch never reaches that command (`test_no_remote_branches_is_unknown`).
- A push writes `update by push`: it moves one remote-tracking branch and refreshes nothing else,
  so the filter leaves it out (`test_a_push_is_not_a_refresh`).
- `FETCH_HEAD` is `lstat`ed, never opened: its content names remote branches and URLs too.

### Unknown is never "fresh"

`NO_REMOTE` (no remote-tracking branch: nothing to refresh, never named as out of date),
`NO_FETCH` (remote branches, but no date), `NOT_READ` (git failed on this repository: the run
goes on). The last two count as out of date: a picture of unknown age is the one to check.

### The threshold is a length, written as `--last`

`out_of_date()` compares the refresh's day in this computer's time zone with the first day of
the period `--last <stale_after>` would choose today (`window.resolve()`), so `30d`, `6w`, `6m`
and `1y` mean exactly what they mean for the period, and the validation is the same
(`config._PARSE`). A refresh "after today" (a test's frozen today, or a clock behind) is "today",
never a negative age.

## Gotchas

- **Cost:** two git commands per repository, in `report` and in `repos`. Both read refs only:
  no object is read, nothing is written, no network (`GIT_OPTIONAL_LOCKS=0`, as for every git
  call). The tests assert the exact argv.
- **Caveats are not changed by a repository with no remote**: the existing "No remote-tracking
  branches in …" line already names those with commits.
- **The report's age is measured from `generated_on`**, the repos listing's from `_today()`.
