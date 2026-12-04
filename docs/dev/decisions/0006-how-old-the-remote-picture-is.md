# 0006. Say how old each remote's picture is, from FETCH_HEAD and the reflogs, and never fetch

**Status:** proposed
**Date:** 2026-12-04
**Issue:** #6

## Context

Sijl decides what was pushed (`Reach.PUSHED`), what reached a default branch
(`Reach.MAINLINE`) and what a pull request delivered from the remote-tracking branches on disk,
and it never contacts GitHub or GitLab (the README's Privacy promise: no network of its own). A clone last
fetched months ago is a picture of the remote as it was then: merges since look "not delivered",
and work pushed from another computer is missing from the report. Until now nothing said so.

What constrained the answer: no network and no write (no `git fetch`, no lock files); no reading
of anything a remote's URL is in (remote URLs may hold secrets); every repository, bare and
worktrees included; a repository with no remote must not look "fresh".

Measured on synthetic repositories (`tests/gitfactory.py`, `tests/test_refreshed.py`, git
2.43): a clone writes a reflog entry `clone: from <path>` for `origin/HEAD` only, and no
`FETCH_HEAD`; a fetch that fails after git started it leaves an empty `FETCH_HEAD` with a new
time; a fetch that moves a branch
writes `fetch …` and `FETCH_HEAD`; a fetch with nothing new writes only `FETCH_HEAD`; a push
writes `update by push`; a fetch in a linked worktree writes `worktrees/<id>/FETCH_HEAD`; a reflog
entry's time is the committer date of the environment, so the tests set it exactly.

## Decision

1. **Last refreshed** = the newest of `FETCH_HEAD`'s modification time when it is not empty (the
   repository's git dir and every linked worktree's own) and the newest remote-tracking reflog
   entry written by a fetch, a pull or a clone. A push is not a refresh; a failed fetch is not
   either. A time no clock can hold (after the year 9999, or before 1970) is left out.
2. **git chooses and prints only the dates**: `git log --walk-reflogs --glob=refs/remotes
   --basic-regexp --grep-reflog=^fetch --grep-reflog=^pull --grep-reflog=^clone: --max-count=1
   --encoding=UTF-8 --format=%gd --date=unix`: the newest entry only, whatever the repository's
   own pattern type, date format or output encoding. No reflog message, and so no remote URL, reaches Sijl. `FETCH_HEAD` is only
   `lstat`ed. A `git for-each-ref --count=1 refs/remotes` first tells "no remote branches".
3. **Unknown, never fresh**: no remote branches (nothing to refresh, never named), no fetch
   recorded, or git failing on that repository (the run goes on); the last two count as out of
   date.
4. **The threshold** is `scan.stale_after` (`SIJL_STALE_AFTER`), default `30d`, written and
   checked as `--last` is: out of date when the refresh's day is before the first day of
   `--last <stale_after>`.
5. **Shown** in the report's *Caveats* (the oldest refresh always, when any repository read has
   remote branches; the out-of-date ones, oldest first, at most 10 named and the rest counted),
   in `sijl repos` (a line under each repository) and in `sijl repos --json`
   (`remote_refreshed`, an ISO time in UTC or `null`; `remote_refreshed_unknown`, the reason or
   `null`). Not in the digest's request to Claude beyond what *Caveats* already carries.
6. **Never fetch.** Refreshing stays the user's `git fetch`; a `--fetch` option is a separate,
   opt-in issue.

## Alternatives considered

- **`FETCH_HEAD` alone.** Rejected: a clone never fetched since has none, so a clone made last
  week would be "unknown".
- **The reflogs alone.** Rejected: a daily fetch that brings nothing writes no entry, so an
  up-to-date clone of a quiet project would look months old.
- **Reading the reflog files or `FETCH_HEAD` ourselves** (`logs/refs/remotes/…`). Rejected: the
  reftable backend has no such files, the messages hold remote URLs, and the rule is to ask git
  rather than parse its files.
- **Counting every reflog entry, pushes too.** Rejected: a push moves one branch; the others can
  be months old.
- **Reading the age from the newest commit on a remote branch.** Rejected: a commit's date says
  when it was written, not when this clone last heard from the remote; a quiet project would
  look stale and a rebased branch fresh.
- **Fetching, or asking GitHub.** Rejected: the network promise, and a write into every scanned
  repository.
- **Judging age against the period's end** (a report of last quarter needs only a fetch made
  after it ended). Rejected for now: pull requests opened in the period and merged after it ended
  still change what the report says was delivered, and one rule that the user can set is easier
  to read.

## Consequences

- Two read-only git commands per repository in `report` and `repos`. The reflog walk asks for
  the newest entry only: the review measured a full walk growing with refs × entries (18 s at
  32,000 remote branches with one entry each, on a synthetic repository) and 0.6 s with
  `--max-count=1`.
- What it cannot tell, named in the user docs: a fetch of something else (one pull request's
  ref, an address, a second remote) writes `FETCH_HEAD` and counts as a refresh although the
  remote branches read did not move, and with several remotes the newest counts (reading
  `FETCH_HEAD` would tell, but it names remote addresses); a single-branch clone of a
  non-default branch has no clone entry until its first fetch; a forged newest date makes the
  repository "no fetch recorded".
- Every report with remote branches has one more *Caveats* line, even when all is fresh ("was
  today"): the golden report changed by that line.
- `repos --json` gains two keys per repository; it has no `schema_version` yet (ADR 0005's D8
  noted that), so this is additive.
- A user with `fetch.writeFetchHEAD=false` and reflogs off sees "no fetch recorded" even after
  fetching: named in the docs as what it means.
