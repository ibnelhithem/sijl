"""When a repository's remote branches were last refreshed (issue #6): the newest of FETCH_HEAD's
time (the repository's and every linked worktree's) and the remote-tracking reflog entries a
fetch, a pull or a clone wrote — asked of git, which prints only their dates. A push is not a
refresh; no remote branches, or no record, is "unknown", never "fresh"."""

from __future__ import annotations

import os
import subprocess
from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from sijl.discover import probe
from sijl.git import GitRunner
from sijl.refreshed import (
    NO_FETCH,
    NO_REMOTE,
    Refreshed,
    age,
    described,
    out_of_date,
    parse_stale_after,
    refreshed,
)
from tests.gitfactory import RepoBuilder, run_git

CLONED = "2026-11-03T10:00:00+00:00"
LATER = "2026-11-20T09:30:00+00:00"


def when(text: str) -> datetime:
    return datetime.fromisoformat(text).astimezone(UTC)


def at(stamp: str) -> dict[str, str]:
    """A reflog entry takes its time from the committer date in the environment."""
    return {"GIT_COMMITTER_DATE": stamp}


class RecordingGit(GitRunner):
    def __init__(self) -> None:
        super().__init__()
        self.calls: list[tuple[str, ...]] = []
        self.outputs: list[bytes] = []

    def run(self, cwd, *args, stdin=None):
        self.calls.append(args)
        out = super().run(cwd, *args, stdin=stdin)
        self.outputs.append(out)
        return out


@pytest.fixture
def upstream(tmp_path: Path) -> RepoBuilder:
    repo = RepoBuilder(tmp_path / "s3cret-token" / "upstream")  # a clone's message names this
    repo.commit("feat: one", at="2026-10-01T10:00:00+00:00")
    return repo


def cloned(upstream: RepoBuilder, dest: Path) -> RepoBuilder:
    run_git(dest.parent, "clone", "-q", str(upstream.path), str(dest), env=at(CLONED))
    return RepoBuilder.existing(dest)


def answer(repo: RepoBuilder, git: GitRunner | None = None) -> Refreshed:
    git = git or GitRunner()
    return refreshed(git, probe(git, repo.path))


def test_a_clone_is_refreshed_when_it_was_cloned(upstream, tmp_path):
    clone = cloned(upstream, tmp_path / "clone")
    assert not (clone.path / ".git" / "FETCH_HEAD").exists()
    assert answer(clone) == Refreshed(when(CLONED))


def test_a_fetch_counts_even_when_it_brings_nothing(upstream, tmp_path):
    """Nothing new: no reflog entry, but FETCH_HEAD is written again."""
    clone = cloned(upstream, tmp_path / "clone")
    clone.git("fetch", "-q", env=at(LATER))
    fetched = when(LATER).timestamp()
    os.utime(clone.path / ".git" / "FETCH_HEAD", (fetched, fetched))
    assert answer(clone) == Refreshed(when(LATER))


def test_a_fetch_that_moves_a_branch_is_in_the_reflog(upstream, tmp_path):
    clone = cloned(upstream, tmp_path / "clone")
    upstream.commit("feat: two", at="2026-11-10T10:00:00+00:00")
    clone.git("fetch", "-q", env=at(LATER))
    os.utime(clone.path / ".git" / "FETCH_HEAD", (0, 0))  # only the reflog tells, here
    assert answer(clone) == Refreshed(when(LATER))


def test_a_push_is_not_a_refresh(upstream, tmp_path):
    """A push moves one remote-tracking branch; every other one is as old as before."""
    clone = cloned(upstream, tmp_path / "clone")
    clone.commit("feat: mine", at=LATER)
    run_git(upstream.path, "config", "receive.denyCurrentBranch", "ignore")
    clone.git("push", "-q", "origin", "HEAD:refs/heads/side", env=at(LATER))
    assert answer(clone) == Refreshed(when(CLONED))


def test_a_fetch_in_a_linked_worktree_counts_for_its_repository(upstream, tmp_path):
    clone = cloned(upstream, tmp_path / "clone")
    linked = clone.add_worktree(tmp_path / "linked")
    linked.git("fetch", "-q", env=at(LATER))
    [own] = (clone.path / ".git" / "worktrees").iterdir()
    fetched = when(LATER).timestamp()
    os.utime(own / "FETCH_HEAD", (fetched, fetched))
    assert answer(clone) == answer(linked) == Refreshed(when(LATER))


def test_no_remote_branches_is_unknown(tmp_path):
    repo = RepoBuilder(tmp_path / "alone")
    repo.commit("feat: one", at="2026-10-01T10:00:00+00:00")
    assert answer(repo) == Refreshed(None, NO_REMOTE)


def test_remote_branches_with_no_record_are_unknown(tmp_path):
    repo = RepoBuilder(tmp_path / "quiet")
    repo.commit("feat: one", at="2026-10-01T10:00:00+00:00")
    repo.git("-c", "core.logAllRefUpdates=false", "update-ref", "refs/remotes/origin/main", "HEAD")
    assert answer(repo) == Refreshed(None, NO_FETCH)


def test_two_read_only_commands_and_no_reflog_message_reaches_sijl(upstream, tmp_path):
    """The clone's reflog message names the remote's path, which here holds a "secret"."""
    clone = cloned(upstream, tmp_path / "clone")
    git = RecordingGit()
    assert answer(clone, git) == Refreshed(when(CLONED))
    refresh_calls = [call for call in git.calls if call[0] in ("for-each-ref", "log")]
    assert refresh_calls == [
        ("for-each-ref", "--count=1", "--format=%(refname)", "refs/remotes"),
        ("log", "--walk-reflogs", "--glob=refs/remotes", "--basic-regexp",
         "--grep-reflog=^fetch", "--grep-reflog=^pull", "--grep-reflog=^clone:",
         "--max-count=1", "--encoding=UTF-8", "--format=%gd", "--date=unix"),
    ]  # fmt: skip
    assert not any(b"s3cret" in out for out in git.outputs[-2:])


@pytest.mark.parametrize(
    ("last", "stale_after", "expected"),
    [
        (date(2026, 11, 4), "30d", False),  # 30 days ago, today included: inside the 30 days
        (date(2026, 11, 3), "30d", True),
        (date(2026, 11, 26), "1w", True),
        (date(2026, 11, 27), "1w", False),
        (date(2026, 6, 3), "6m", True),
        (date(2026, 6, 4), "6m", False),  # `--last 6m` starts there
    ],
)
def test_out_of_date_means_last_refreshed_before_the_length_that_ends_today(
    last, stale_after, expected
):
    today = date(2026, 12, 3)
    noon = datetime(last.year, last.month, last.day, 12, tzinfo=UTC)
    assert out_of_date(Refreshed(noon), stale_after, today) is expected


def test_unknown_is_out_of_date_unless_there_is_nothing_to_refresh():
    today = date(2026, 12, 3)
    assert out_of_date(Refreshed(None, NO_FETCH), "30d", today)
    assert not out_of_date(Refreshed(None, NO_REMOTE), "30d", today)


def test_the_age_in_words():
    today = date(2026, 12, 3)
    noon = datetime(2026, 12, 3, 12, tzinfo=UTC)
    assert age(noon, today) == "today"
    assert age(noon.replace(day=2), today) == "1 day ago"
    assert age(noon.replace(month=11, day=3), today) == "30 days ago"
    assert age(noon.replace(day=9), today) == "today"  # a clock behind the fetch: not "-6 days"


def test_a_failed_fetch_is_not_a_refresh(upstream, tmp_path):
    """git empties FETCH_HEAD before it connects: a fetch that then fails (offline, no VPN, a
    remote gone) leaves an empty file with a new time, and the remote branches as old as they
    were."""
    clone = cloned(upstream, tmp_path / "clone")
    clone.git("remote", "set-url", "origin", str(tmp_path / "gone"))
    failed = subprocess.run(["git", "-C", str(clone.path), "fetch", "-q"], capture_output=True)
    assert failed.returncode != 0
    assert (clone.path / ".git" / "FETCH_HEAD").stat().st_size == 0
    assert answer(clone) == Refreshed(when(CLONED))


def test_a_date_no_clock_can_hold_makes_it_unknown_and_the_run_goes_on(upstream, tmp_path):
    """A hostile or corrupt reflog: year three million. Only the newest entry is asked for (a
    walk of every one costs refs times entries), so the repository is "unknown", which is out of
    date: never a crash, never "fresh"."""
    clone = cloned(upstream, tmp_path / "clone")
    log = clone.path / ".git" / "logs" / "refs" / "remotes" / "origin" / "HEAD"
    sha = clone.head()
    with log.open("a") as file:
        file.write(f"{sha} {sha} Mallory <m@example.test> 99999999999999 +0000\tfetch: forged\n")
    assert answer(clone) == Refreshed(None, NO_FETCH)


def test_the_repositorys_output_encoding_cannot_hide_the_dates(upstream, tmp_path):
    clone = cloned(upstream, tmp_path / "clone")
    clone.git("config", "i18n.logOutputEncoding", "UTF-16")
    assert answer(clone) == Refreshed(when(CLONED))


def test_a_linked_worktrees_folder_that_is_a_link_is_not_followed(upstream, tmp_path):
    clone = cloned(upstream, tmp_path / "clone")
    elsewhere = tmp_path / "elsewhere" / "x"
    elsewhere.mkdir(parents=True)
    (elsewhere / "FETCH_HEAD").write_text("forged\n")
    (clone.path / ".git" / "worktrees").symlink_to(elsewhere.parent, target_is_directory=True)
    assert answer(clone) == Refreshed(when(CLONED))


def test_a_length_longer_than_a_century_is_refused():
    with pytest.raises(ValueError, match="100 years"):
        parse_stale_after("2100y")
    assert parse_stale_after("100y") == (100, "y")


def test_the_line_says_within_as_the_caveats_do():
    today = date(2026, 12, 3)
    old = Refreshed(datetime(2026, 11, 3, 12, tzinfo=UTC))
    assert described(old, today, "30d") == (
        "remote branches refreshed 2026-11-03, 30 days ago: not refreshed within 30d "
        "(scan.stale_after), run git fetch there"
    )
