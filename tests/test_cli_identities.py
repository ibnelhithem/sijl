"""`sijl identities [--json]` end to end: every author address in the repositories Sijl reads,
also with no address configured yet (decision D3); usage errors exit 2, no repository exits 3
(D8); `--all-time` is one more way to choose the period (D1); git's `user.email` marks its row
and is never counted (D3); stdout carries the listing and nothing else."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest
from typer.testing import CliRunner

from sijl import cli
from sijl.cli import app
from tests.gitfactory import COLLEAGUE, ME, PERIOD_ARGS, RepoBuilder
from tests.test_cli_period import words
from tests.test_config import config_file

runner = CliRunner()
TODAY = date(2026, 10, 8)


@pytest.fixture(autouse=True)
def frozen_today(monkeypatch: pytest.MonkeyPatch) -> date:
    monkeypatch.setattr(cli, "_today", lambda: TODAY)
    return TODAY


def identities(*args: str):
    return runner.invoke(app, ["identities", *args])


def listing(*args: str) -> dict:
    result = identities("--json", *args)
    assert result.exit_code == 0, result.output
    assert result.stderr == ""
    return json.loads(result.stdout)


def by_address(data: dict) -> dict[str, dict]:
    return {row["address"]: row for row in data["rows"]}


@pytest.fixture
def app_repo(tmp_path: Path) -> RepoBuilder:
    repo = RepoBuilder(tmp_path / "code" / "app")
    repo.commit("feat: mine", at="2026-05-04T10:00:00+02:00")
    repo.commit("fix: theirs", at="2026-05-05T10:00:00+02:00", who=COLLEAGUE)
    return repo


@pytest.fixture
def code(app_repo: RepoBuilder) -> list[str]:
    return ["--root", str(app_repo.path.parent)]


def test_with_no_address_configured_every_address_is_listed_and_none_is_counted(code):
    data = listing(*code, *PERIOD_ARGS)
    assert data["schema_version"] == 1
    assert data["configured"] == []
    found = by_address(data)
    assert sorted(found) == sorted([ME.email, COLLEAGUE.email])
    for row in found.values():
        assert row["status"] == "not_counted"
        assert (row["commits"], row["already_counted"], row["would_add"]) == (1, 0, 1)


def test_a_configured_address_is_listed_as_configured(code):
    found = by_address(listing(*code, *PERIOD_ARGS, "--author-email", ME.email))
    assert found[ME.email]["status"] == "configured"
    assert found[COLLEAGUE.email]["status"] == "not_counted"


def test_the_text_listing_goes_to_stdout_and_nothing_else_does(code):
    result = identities(*code, *PERIOD_ARGS)
    assert result.exit_code == 0, result.output
    assert ME.email in result.stdout and COLLEAGUE.email in result.stdout
    assert result.stderr == ""


def test_no_folder_is_a_usage_error(app_repo):
    result = identities(*PERIOD_ARGS)
    assert result.exit_code == 2 and "--root" in words(result.output)


def test_no_period_is_a_usage_error_that_names_all_time(code):
    result = identities(*code)
    assert result.exit_code == 2
    assert "--all-time" in words(result.output)


def test_no_repository_found_exits_3(tmp_path):
    (tmp_path / "empty").mkdir()
    result = identities("--root", str(tmp_path / "empty"), *PERIOD_ARGS)
    assert result.exit_code == 3
    assert "no git repository found" in result.stderr


def test_all_time_reads_the_whole_history(tmp_path):
    repo = RepoBuilder(tmp_path / "code" / "app")
    repo.commit("feat: long ago", at="2001-05-04T10:00:00+02:00")
    repo.commit("feat: recently", at="2026-05-04T10:00:00+02:00")
    found = by_address(listing("--root", str(tmp_path / "code"), "--all-time"))
    assert found[ME.email]["commits"] == 2


def test_all_time_with_another_period_flag_is_a_usage_error(code):
    result = identities(*code, "--all-time", "--last", "6m")
    assert result.exit_code == 2
    assert "--all-time" in words(result.output) and "--last" in words(result.output)


def test_all_time_with_until_is_a_usage_error_too(code):
    result = identities(*code, "--all-time", "--until", "2026-06-30")
    assert result.exit_code == 2
    assert "--all-time" in words(result.output) and "--until" in words(result.output)


def test_all_time_replaces_a_period_from_the_config_file(tmp_path):
    config_file('[window]\nlast = "1d"\n')
    repo = RepoBuilder(tmp_path / "code" / "app")
    repo.commit("feat: long ago", at="2001-05-04T10:00:00+02:00")
    found = by_address(listing("--root", str(tmp_path / "code"), "--all-time"))
    assert found[ME.email]["commits"] == 1


def test_all_time_also_replaces_an_until_from_the_config_file(tmp_path):
    """A lower layer's `until` completes a higher layer's `since`: --all-time must end today."""
    config_file('[window]\nsince = "2026-01-01"\nuntil = "2026-03-31"\n')
    repo = RepoBuilder(tmp_path / "code" / "app")
    repo.commit("feat: after that until", at="2026-05-04T10:00:00+02:00")
    data = listing("--root", str(tmp_path / "code"), "--all-time")
    assert (data["period"]["start"], data["period"]["end"]) == ("1970-01-01", TODAY.isoformat())
    assert by_address(data)[ME.email]["commits"] == 1


def test_all_time_also_replaces_an_until_from_the_environment(tmp_path, monkeypatch):
    monkeypatch.setenv("SIJL_UNTIL", "2026-03-31")
    repo = RepoBuilder(tmp_path / "code" / "app")
    repo.commit("feat: after that until", at="2026-05-04T10:00:00+02:00")
    data = listing("--root", str(tmp_path / "code"), "--all-time")
    assert by_address(data)[ME.email]["commits"] == 1


def test_gits_user_email_marks_its_row_and_is_never_counted(app_repo, code):
    app_repo.git("config", "user.email", ME.email)
    found = by_address(listing(*code, *PERIOD_ARGS))
    mine, theirs = found[ME.email], found[COLLEAGUE.email]
    assert mine["marks"] == ["probably_yours", "user_email"]  # a suggestion, never counted
    assert (mine["status"], mine["already_counted"]) == ("not_counted", 0)
    assert mine["evidence"] == [
        {"rule": "user_email", "detail": "", "yours": "", "repositories": []}
    ]
    assert theirs["marks"] == []


def test_without_user_email_nothing_is_marked_and_the_listing_is_the_same(code):
    found = by_address(listing(*code, *PERIOD_ARGS))
    assert all(row["marks"] == [] for row in found.values())
