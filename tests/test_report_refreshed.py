"""The report's *Caveats* says how old the picture of each remote is (issue #6): the oldest
refresh, and the repositories not refreshed within `scan.stale_after` or with no fetch recorded,
at most REFRESH_NAMED named. A repository with no remote branches has nothing to refresh."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from sijl.git import GitRunner
from sijl.identity import IdentitySet
from sijl.report import REFRESH_NAMED, build_report, caveats
from tests.gitfactory import ME, REVIEW_PERIOD, RepoBuilder, run_git

TODAY = date(2026, 12, 3)


def clone_at(upstream: Path, dest: Path, stamp: str) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    run_git(dest.parent, "clone", "-q", str(upstream), str(dest), env={"GIT_COMMITTER_DATE": stamp})


def lines(root: Path, stale_after: str = "30d") -> list[str]:
    report = build_report(
        roots=[root], paths=[], identities=IdentitySet.from_emails([ME.email]),
        window=REVIEW_PERIOD, git=GitRunner(), generated_on=TODAY, stale_after=stale_after,
    )  # fmt: skip
    return [line for line in caveats(report) if "`git fetch`" in line]


def upstream(tmp_path: Path) -> Path:
    repo = RepoBuilder(tmp_path / "up" / "app")
    repo.commit("feat: one", at="2026-05-04T10:00:00+00:00")
    return repo.path


def test_the_oldest_refresh_and_the_clones_older_than_the_setting_are_named(tmp_path):
    up = upstream(tmp_path)
    clone_at(up, tmp_path / "code" / "api", "2026-10-01T10:00:00+00:00")  # 63 days before
    clone_at(up, tmp_path / "code" / "web", "2026-11-30T10:00:00+00:00")  # 3 days before
    oldest, stale = lines(tmp_path / "code")
    assert "63 days ago, in api" in oldest and "never fetches" in oldest
    assert stale.startswith("1 repository not refreshed within `30d` (`scan.stale_after`)")
    assert "api (63 days ago)" in stale and "web" not in stale and "`git fetch`" in stale
    assert len(lines(tmp_path / "code", stale_after="1y")) == 1  # none older than a year


def test_a_repository_with_no_remote_branches_has_nothing_to_refresh(tmp_path):
    repo = RepoBuilder(tmp_path / "code" / "alone")
    repo.commit("feat: one", at="2026-05-04T10:00:00+00:00")
    assert lines(tmp_path / "code") == []


def test_no_fetch_recorded_is_named_too(tmp_path):
    repo = RepoBuilder(tmp_path / "code" / "quiet")
    repo.commit("feat: one", at="2026-05-04T10:00:00+00:00")
    repo.git("-c", "core.logAllRefUpdates=false", "update-ref", "refs/remotes/origin/main", "HEAD")
    [stale] = lines(tmp_path / "code")
    assert "quiet (no fetch recorded)" in stale


def test_at_most_ten_are_named_the_rest_counted(tmp_path):
    up = upstream(tmp_path)
    for i in range(REFRESH_NAMED + 2):
        clone_at(up, tmp_path / "code" / f"clone{i:02}", "2026-10-01T10:00:00+00:00")
    _, stale = lines(tmp_path / "code")
    assert stale.startswith(f"{REFRESH_NAMED + 2} repositories not refreshed within")
    assert "clone09" in stale and "clone10" not in stale
    assert "and 2 more (`sijl repos` shows each one's)" in stale
