"""`sijl repos [--json]` shows when each repository's remote branches were last refreshed
(issue #6), and marks the ones older than `scan.stale_after`."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest
from typer.testing import CliRunner

from sijl import cli
from sijl.cli import app
from tests.gitfactory import RepoBuilder, run_git

runner = CliRunner()
TODAY = date(2026, 12, 3)


@pytest.fixture(autouse=True)
def frozen_today(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cli, "_today", lambda: TODAY)


@pytest.fixture
def code(tmp_path: Path) -> Path:
    up = RepoBuilder(tmp_path / "up" / "app")
    up.commit("feat: one", at="2026-05-04T10:00:00+00:00")
    (tmp_path / "code").mkdir()
    for name, stamp in (("api", "2026-10-01T10:00:00+00:00"), ("web", "2026-12-02T10:00:00+00:00")):
        run_git(tmp_path / "code", "clone", "-q", str(up.path), name,
                env={"GIT_COMMITTER_DATE": stamp})  # fmt: skip
    RepoBuilder(tmp_path / "code" / "alone").commit("feat: one", at="2026-05-04T10:00:00+00:00")
    return tmp_path / "code"


def test_each_repository_says_when_its_remote_branches_were_refreshed(code):
    result = runner.invoke(app, ["repos", "--root", str(code)])
    assert result.exit_code == 0, result.output
    text = result.stdout
    assert (
        f"- api — {code / 'api'}\n  remote branches refreshed 2026-10-01, 63 days ago: "
        "not refreshed within 30d (scan.stale_after), run git fetch there\n"
    ) in text
    assert f"- web — {code / 'web'}\n  remote branches refreshed 2026-12-02, 1 day ago\n" in text
    assert f"- alone — {code / 'alone'}\n  no remote branches: nothing to refresh\n" in text


def test_the_threshold_comes_from_the_settings(code, monkeypatch):
    monkeypatch.setenv("SIJL_STALE_AFTER", "1y")
    text = runner.invoke(app, ["repos", "--root", str(code)]).stdout
    assert "  remote branches refreshed 2026-10-01, 63 days ago\n" in text


def test_the_json_gives_the_time_in_utc_or_why_it_is_unknown(code):
    result = runner.invoke(app, ["repos", "--json", "--root", str(code)])
    assert result.exit_code == 0, result.output
    repos = {r["name"]: r for r in json.loads(result.stdout)["repositories"]}
    assert (repos["api"]["remote_refreshed"], repos["api"]["remote_refreshed_unknown"]) == (
        "2026-10-01T10:00:00+00:00",
        None,
    )
    assert (repos["alone"]["remote_refreshed"], repos["alone"]["remote_refreshed_unknown"]) == (
        None,
        "no remote branches",
    )
