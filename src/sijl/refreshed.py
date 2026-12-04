"""When a repository's remote branches were last refreshed: how old the picture of the remote
is that Sijl reads (issue #6, ADR 0006).

Sijl decides what was pushed and what was delivered from the remote-tracking branches on disk,
and never fetches. A clone last fetched months ago misses every merge and push since, so the
report's *Caveats* and `sijl repos` say when that picture was taken.

**Last refreshed** is the newest of two dates, both only read:

- the modification time of `FETCH_HEAD` in the repository's git dir and in every linked
  worktree's own git dir: every `git fetch` and `git pull` writes it again, even when nothing
  changed. The file is looked at (`lstat`), never read;
- the newest entry a fetch, a pull or a clone wrote in the remote-tracking branches' reflogs.
  git filters the entries and prints only their dates (`--grep-reflog`, `--format=%gd`): a
  message never reaches Sijl, and a clone's names the remote's URL, which can hold a secret.

A push (`update by push`) moves one remote-tracking branch but refreshes nothing else, so it
does not count. **Unknown**, never "fresh": no remote-tracking branch at all (`NO_REMOTE`:
nothing to refresh), or some but neither date (`NO_FETCH`: reflogs off and no `FETCH_HEAD`).
"""

from __future__ import annotations

import os
import stat
from contextlib import suppress
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path

from sijl.git import GitError, GitRunner
from sijl.models import Repo
from sijl.window import resolve

NO_REMOTE = "no remote branches"
NO_FETCH = "no fetch recorded"
NOT_READ = "its references could not be read"  # git failed: one repository, not the run

# The reflog entries that refresh: git's own words at the start of the message, never read here.
_REFRESHED_BY = ("--grep-reflog=^fetch", "--grep-reflog=^pull", "--grep-reflog=^clone:")


@dataclass(frozen=True)
class Refreshed:
    """When the remote branches were last refreshed (UTC), or why that is unknown."""

    at: datetime | None
    unknown: str = ""  # NO_REMOTE, NO_FETCH or NOT_READ when `at` is None


def refreshed(git: GitRunner, repo: Repo) -> Refreshed:
    """`repo`'s last refresh (module docstring): two read-only git commands and a `stat` of
    each `FETCH_HEAD`. A git error makes it unknown (NOT_READ), never fails the run."""
    try:
        if not git.run(
            repo.path, "for-each-ref", "--count=1", "--format=%(refname)", "refs/remotes"
        ):
            return Refreshed(None, NO_REMOTE)
        out = git.run(
            repo.path, "log", "--walk-reflogs", "--glob=refs/remotes", "--basic-regexp",
            *_REFRESHED_BY, "--format=%gd", "--date=unix",
        )  # fmt: skip
    except GitError:
        return Refreshed(None, NOT_READ)
    stamps = [_stamp(line) for line in out.decode("utf-8", "replace").splitlines()]
    stamps += [_fetch_head(folder) for folder in _git_dirs(repo.common_dir)]
    found = [s for s in stamps if s is not None]
    if not found:
        return Refreshed(None, NO_FETCH)
    return Refreshed(datetime.fromtimestamp(max(found), UTC))


def out_of_date(last: Refreshed, stale_after: str, today: date) -> bool:
    """Last refreshed before the period `--last stale_after` would start today, or unknown
    while there are remote branches to refresh."""
    if last.at is None:
        return last.unknown != NO_REMOTE
    return last.at.astimezone().date() < resolve(today=today, last=stale_after).start


def age(at: datetime, today: date) -> str:
    """How long ago, in whole days of this computer's time zone: "today", "1 day ago", "30 days
    ago". A refresh after `today` (a clock behind) is "today"."""
    days = (today - at.astimezone().date()).days
    if days <= 0:
        return "today"
    return "1 day ago" if days == 1 else f"{days} days ago"


def described(last: Refreshed, today: date, stale_after: str) -> str:
    """One line of `sijl repos`: when, how long ago, and whether it is older than
    `scan.stale_after`."""
    if last.unknown == NO_REMOTE:
        return "no remote branches: nothing to refresh"
    if last.at is not None:
        day = last.at.astimezone().date().isoformat()
        when = f"remote branches refreshed {day}, {age(last.at, today)}"
    else:
        when = f"remote branches: {last.unknown}"
    if not out_of_date(last, stale_after, today):
        return when
    older = f"older than {stale_after} (scan.stale_after), " if last.at is not None else ""
    return f"{when}: {older}run git fetch there"


def _stamp(line: str) -> float | None:
    """`origin/main@{1796392582}` (`%gd` with `--date=unix`) → its seconds. A ref name cannot
    hold `@{`, so the last one starts the date."""
    _, _, rest = line.strip().rpartition("@{")
    digits = rest.removesuffix("}")
    return float(digits) if digits.isascii() and digits.isdigit() else None


def _git_dirs(common_dir: Path) -> list[Path]:
    """The repository's git dir and every linked worktree's own (`worktrees/<id>`), where a
    fetch there writes its FETCH_HEAD. Folders only, never through a link."""
    found = [common_dir]
    with suppress(OSError), os.scandir(common_dir / "worktrees") as entries:
        found += [Path(e.path) for e in entries if e.is_dir(follow_symlinks=False)]
    return found


def _fetch_head(folder: Path) -> float | None:
    """When FETCH_HEAD in `folder` was last written: looked at, never read, never followed."""
    try:
        found = os.lstat(folder / "FETCH_HEAD")
    except OSError:
        return None
    return found.st_mtime if stat.S_ISREG(found.st_mode) else None
