"""`sijl identities --add` end to end (decision D7 of issue #1): the change to the config file is
shown on stderr, after the listing; it is written only after a yes at a terminal. Without a
terminal, after a "no", or when there is nothing to add, nothing is written and the exit code is
0 (D8). A "not you" address, `--author-email` with `--add` and a config file inside a scanned
repository are refused with exit code 2, before anything is printed."""

from __future__ import annotations

import json
import os
import tomllib
from pathlib import Path

import pytest
from typer.testing import CliRunner

from sijl import cli
from sijl.cli import app
from tests.gitfactory import COLLEAGUE, LOOKALIKE, ME, PERIOD_ARGS, RepoBuilder, Who
from tests.test_cli_identities import frozen_today  # noqa: F401  # autouse: the same today
from tests.test_config import config_file

runner = CliRunner()
LAPTOP = Who(ME.name, "alex@old-laptop.example.test")


@pytest.fixture
def code(tmp_path: Path) -> list[str]:
    repo = RepoBuilder(tmp_path / "code" / "app")
    repo.commit("feat: mine", at="2026-05-04T10:00:00+02:00")
    repo.commit("feat: on the old laptop", at="2026-05-05T10:00:00+02:00", who=LAPTOP)
    repo.commit("fix: theirs", at="2026-05-06T10:00:00+02:00", who=COLLEAGUE)
    repo.commit("fix: alike", at="2026-05-07T10:00:00+02:00", who=LOOKALIKE)
    return ["--root", str(repo.path.parent), *PERIOD_ARGS]


@pytest.fixture
def at_a_terminal(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cli, "_scripted", lambda: False)


def identities(*args: str, answer: str = ""):
    return runner.invoke(app, ["identities", *args], input=answer)


def emails(path: Path) -> list[str]:
    return tomllib.loads(path.read_text())["identity"]["emails"]


def configured_rows(code: list[str]) -> list[str]:
    result = identities("--json", *code)
    assert result.exit_code == 0, result.output
    return [r["address"] for r in json.loads(result.stdout)["rows"] if r["status"] == "configured"]


def test_a_yes_at_a_terminal_writes_the_address_and_the_next_run_counts_it(code, at_a_terminal):
    path = config_file(f'# mine\n[identity]\nemails = ["{ME.email}"]\n')
    result = identities(*code, "--add", LAPTOP.email, answer="y\n")
    assert result.exit_code == 0, result.output
    assert emails(path) == [ME.email, LAPTOP.email]
    assert path.read_text().startswith("# mine\n")
    assert "Configured (1)" in result.stdout and "Write this change" not in result.stdout
    assert f"+ {LAPTOP.email}: adds 1 commit to the report" in result.stderr
    assert f'+emails = ["{ME.email}", "{LAPTOP.email}"]' in result.stderr
    assert f"Added 1 address to identity.emails in {path}." in result.stderr
    assert configured_rows(code) == [ME.email, LAPTOP.email]


def test_a_no_writes_nothing_and_is_not_an_error(code, at_a_terminal):
    path = config_file(f'[identity]\nemails = ["{ME.email}"]\n')
    result = identities(*code, "--add", LAPTOP.email, answer="n\n")
    assert result.exit_code == 0, result.output
    assert "Nothing was written." in result.stderr
    assert emails(path) == [ME.email]


def test_without_a_terminal_the_change_is_shown_and_nothing_is_written(code):
    path = config_file(f'[identity]\nemails = ["{ME.email}"]\n')
    result = identities(*code, "--add", LAPTOP.email, answer="y\n")  # a pipe saying yes
    assert result.exit_code == 0, result.output
    assert f'+emails = ["{ME.email}", "{LAPTOP.email}"]' in result.stderr
    assert "no terminal" in result.stderr and "[y/N]" not in result.stderr
    assert emails(path) == [ME.email]


def test_with_no_config_file_yet_one_is_made(code, at_a_terminal):
    result = identities(*code, "--add", ME.email, answer="y\n")
    assert result.exit_code == 0, result.output
    assert "--- (no file yet)" in result.stderr
    assert emails(Path(os.environ["XDG_CONFIG_HOME"]) / "sijl" / "config.toml") == [ME.email]


def test_an_address_already_there_needs_no_question(code, at_a_terminal):
    config_file(f'[identity]\nemails = ["{ME.email}"]\n')
    result = identities(*code, "--add", ME.email.upper())
    assert result.exit_code == 0, result.output
    assert f"{ME.email.upper()} is already in identity.emails" in result.stderr
    assert "Nothing to add." in result.stderr and "[y/N]" not in result.stderr


def test_a_colleagues_address_is_flagged_but_left_to_the_user(code, at_a_terminal):
    config_file(f'[identity]\nemails = ["{ME.email}"]\n')
    result = identities(*code, "--add", COLLEAGUE.email, "--add", "nobody@example.test")
    assert result.exit_code == 0, result.output
    assert f"+ {COLLEAGUE.email}: adds 1 commit to the report; Sijl found no evidence" in (
        result.stderr
    )
    assert "+ nobody@example.test: no commits in this period" in result.stderr


def test_a_not_you_address_is_refused_before_anything_is_printed(code, at_a_terminal):
    path = config_file(f'[identity]\nemails = ["{ME.email}"]\n')
    result = identities(*code, "--add", LOOKALIKE.email.upper(), answer="y\n")
    assert result.exit_code == 2
    assert result.stdout == ""
    assert "marked not you" in result.stderr and "by hand" in result.stderr
    assert emails(path) == [ME.email]


def test_add_with_author_email_is_a_usage_error(code):
    path = config_file(f'[identity]\nemails = ["{ME.email}"]\n')
    result = identities(*code, "--author-email", ME.email, "--add", LAPTOP.email)
    assert result.exit_code == 2
    assert "--author-email" in result.stderr and result.stdout == ""
    assert emails(path) == [ME.email]


def test_sijl_emails_is_named_because_it_hides_the_files_list(code, at_a_terminal, monkeypatch):
    monkeypatch.setenv("SIJL_EMAILS", ME.email)
    path = config_file("[scan]\nmax_depth = 3\n")
    result = identities(*code, "--add", LAPTOP.email, answer="y\n")
    assert result.exit_code == 0, result.output
    assert "$SIJL_EMAILS is set" in result.stderr
    assert emails(path) == [LAPTOP.email]


def test_a_config_file_inside_a_scanned_repository_is_refused(code, at_a_terminal, tmp_path):
    inside = tmp_path / "code" / "app" / "sijl.toml"
    inside.write_text(f'[identity]\nemails = ["{ME.email}"]\n')
    result = identities(*code, "--config", str(inside), "--add", LAPTOP.email, answer="y\n")
    assert result.exit_code == 2
    assert "inside the scanned repository app" in result.stderr and result.stdout == ""
    assert emails(inside) == [ME.email]


def test_a_hostile_address_is_shown_escaped(code, at_a_terminal):
    config_file(f'[identity]\nemails = ["{ME.email}"]\n')
    result = identities(*code, "--add", "evil\x1b[2J@example.test", answer="n\n")
    assert result.exit_code == 0, result.output
    assert "\x1b" not in result.stderr and "evil\\x1b[2J@example.test" in result.stderr


def test_an_address_with_no_commits_in_the_period_is_not_judged(code, at_a_terminal):
    """Sijl looked only at the period: an address with no commit in it may be a look-alike's,
    so the line says it cannot tell, rather than saying nothing."""
    config_file(f'[identity]\nemails = ["{ME.email}"]\n')
    result = identities(*code, "--add", "alex.doee@mail.test")
    assert result.exit_code == 0, result.output
    assert (
        "+ alex.doee@mail.test: no commits in this period, so Sijl cannot tell whether it is "
        "yours" in result.stderr
    )


def test_a_config_file_inside_a_repository_that_could_not_be_read_is_refused(
    code, at_a_terminal, tmp_path
):
    """A repository found but not read (a missing object) is still a repository Sijl never
    writes into."""
    broken = RepoBuilder(tmp_path / "code" / "broken")
    sha = broken.commit("feat: mine", at="2026-05-04T10:00:00+02:00")
    (broken.path / ".git" / "objects" / sha[:2] / sha[2:]).unlink()
    inside = broken.path / "sijl.toml"
    inside.write_text(f'[identity]\nemails = ["{ME.email}"]\n')
    result = identities(*code, "--config", str(inside), "--add", LAPTOP.email, answer="y\n")
    assert result.exit_code == 2, result.output
    assert "inside the scanned repository broken" in result.stderr
    assert emails(inside) == [ME.email]
