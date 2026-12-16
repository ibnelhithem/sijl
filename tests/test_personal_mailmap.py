"""`identity.mailmap` (issue #15): one mailmap file of your own, applied to every repository
Sijl reads, as `git -c mailmap.file=…` does. git parses it; Sijl only checks that it is a file it
can read, since git ignores a missing one without a word (ADR 0013).

The scenario: Alex once committed from an old laptop under another address. No repository's
own `.mailmap` says so, so those commits are missed unless Alex's personal mailmap maps them.
"""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest
from typer.testing import CliRunner

from sijl import ai
from sijl.cli import app
from sijl.config import InvalidSetting, Settings, load_settings
from sijl.git import PEOPLE_FORMAT, GitRunner, parse_people_z
from tests.gitfactory import COLLEAGUE, ME, PERIOD_ARGS, RepoBuilder, Who
from tests.test_cli_ask import KEY, QUESTION, FakeClaude, claude  # noqa: F401

OLD_LAPTOP = Who("Alex Example", "alex@old-laptop.example.test")
OLD_SAM = Who("S. C.", "sam.old@acme.test")  # Sam, under an address Sam no longer uses
runner = CliRunner()


def mailmap(tmp_path: Path, *lines: str) -> Path:
    path = tmp_path / "personal" / "mailmap"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(f"{line}\n" for line in lines), encoding="utf-8")
    return path


def config(tmp_path: Path, mailmap_path: str) -> Path:
    path = tmp_path / "config.toml"
    path.write_text(f'[identity]\nmailmap = "{mailmap_path}"\n', encoding="utf-8")
    return path


MINE = f"{ME.name} <{ME.email}> <{OLD_LAPTOP.email}>"  # the old laptop is Alex


@pytest.fixture
def repos(tmp_path) -> Path:
    app_repo = RepoBuilder(tmp_path / "repos" / "app")
    app_repo.commit("feat: from the work laptop", at="2026-05-04T10:00:00+02:00")
    app_repo.commit("feat: from the old laptop", at="2026-05-05T10:00:00+02:00", who=OLD_LAPTOP)
    return tmp_path / "repos"


def counted(*args: str) -> int:
    result = runner.invoke(app, ["report", *args, "--format", "json", *PERIOD_ARGS])
    assert result.exit_code == 0, result.output
    return json.loads(result.stdout)["totals"]["commits"]


def report_args(repos: Path) -> list[str]:
    return ["--root", str(repos), "--author-email", ME.email]


# ------------------------------------------------------------------------------- the setting


def test_the_setting_is_read_from_the_file_and_the_environment(tmp_path):
    file = config(tmp_path, "~/sijl/mailmap")
    loaded = load_settings(config=file, env={}, flags={})
    assert loaded.settings.mailmap == "~/sijl/mailmap"  # as written; ~ is expanded where used
    assert loaded.sources["identity.mailmap"] == "file"
    loaded = load_settings(config=file, env={"SIJL_MAILMAP": "/etc/m"}, flags={})
    assert loaded.settings.mailmap == "/etc/m"


@pytest.mark.parametrize("path", ["mailmap", "./mailmap", "conf/mailmap", "../mailmap"])
def test_a_relative_path_is_refused(path):
    """git reads the file from inside each repository: a relative path would name a different
    file in each."""
    with pytest.raises(InvalidSetting, match=r"identity\.mailmap") as caught:
        Settings(mailmap=path)
    assert caught.value.key == "identity.mailmap"


@pytest.mark.parametrize("path", ["/opt/sijl/mailmap", "~/.config/sijl/mailmap"])
def test_a_whole_path_or_one_from_home_is_taken(path):
    assert Settings(mailmap=path).mailmap == path


# -------------------------------------------------------------------------------- the runner


def test_the_runner_hands_the_file_to_git_after_the_safe_settings(tmp_path):
    seen: list[list[str]] = []

    def run(args, **kwargs):
        seen.append(args)
        return subprocess.CompletedProcess(args, 0, b"", b"")

    file = mailmap(tmp_path, MINE)
    GitRunner(runner=run, mailmap=file).run(tmp_path, "log")
    GitRunner(runner=run).run(tmp_path, "log")
    with_file, without = seen
    at = with_file.index(f"mailmap.file={file}")
    assert with_file[at - 1] == "-c" and with_file.index("core.fsmonitor=false") < at
    assert with_file[-1] == "log"  # the command's own arguments come last
    assert not any(arg.startswith("mailmap.file=") for arg in without)


# ------------------------------------------------------------------------------ the report


def test_a_commit_only_the_personal_mailmap_maps_is_counted_as_yours(tmp_path, repos):
    assert counted(*report_args(repos)) == 1  # the old laptop's commit is missed
    file = config(tmp_path, str(mailmap(tmp_path, MINE)))
    assert counted(*report_args(repos), "--config", str(file)) == 2


def test_home_is_expanded(tmp_path, repos, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    mailmap(tmp_path, MINE)
    file = config(tmp_path, "~/personal/mailmap")
    assert counted(*report_args(repos), "--config", str(file)) == 2


def test_the_repositorys_own_mailmap_still_applies_beside_it(tmp_path, repos):
    phone = Who("Alex Example", "alex@phone.example.test")
    app_repo = RepoBuilder.existing(repos / "app")
    app_repo.commit("fix: from the phone", at="2026-05-06T10:00:00+02:00", who=phone)
    (repos / "app" / ".mailmap").write_text(f"<{ME.email}> <{phone.email}>\n")
    file = config(tmp_path, str(mailmap(tmp_path, MINE)))
    assert counted(*report_args(repos), "--config", str(file)) == 3


def test_for_an_address_both_map_the_personal_mailmap_wins(tmp_path, repos):
    """git's own order: the repository's `.mailmap`, then `mailmap.file`, whose line replaces
    the repository's line for the same address."""
    (repos / "app" / ".mailmap").write_text(f"{COLLEAGUE.name} <{COLLEAGUE.email}> "
                                            f"<{OLD_LAPTOP.email}>\n")  # fmt: skip
    assert counted(*report_args(repos)) == 1
    file = config(tmp_path, str(mailmap(tmp_path, MINE)))
    assert counted(*report_args(repos), "--config", str(file)) == 2


def test_a_line_that_also_names_the_old_name_beats_one_that_names_the_address_alone(
    tmp_path, repos
):
    """git prefers the line matching a commit's name and address over one matching its address
    only, wherever each comes from: a repository line `… Alex Example <old>` keeps the commit
    from a personal line `… <old>`. Writing the old name in yours too wins again (the docs say
    so)."""
    old = f"{OLD_LAPTOP.name} <{OLD_LAPTOP.email}>"
    (repos / "app" / ".mailmap").write_text(f"{COLLEAGUE.name} <{COLLEAGUE.email}> {old}\n")
    file = config(tmp_path, str(mailmap(tmp_path, MINE)))
    assert counted(*report_args(repos), "--config", str(file)) == 1  # the repository's line won
    file = config(tmp_path, str(mailmap(tmp_path, f"{ME.name} <{ME.email}> {old}")))
    assert counted(*report_args(repos), "--config", str(file)) == 2


def test_a_mailmap_file_in_git_config_applies_until_identity_mailmap_replaces_it(tmp_path, repos):
    """git reads one `mailmap.file`: the one in your git config applies to Sijl's reads today,
    and `identity.mailmap` (on git's command line) replaces it, never adds to it."""
    global_config = Path(os.environ["GIT_CONFIG_GLOBAL"])
    in_git_config = mailmap(tmp_path / "git", MINE)
    global_config.write_text(f"[mailmap]\n\tfile = {in_git_config}\n")
    try:
        assert counted(*report_args(repos)) == 2
        file = config(tmp_path, str(mailmap(tmp_path, "# nothing mapped")))
        assert counted(*report_args(repos), "--config", str(file)) == 1
    finally:
        global_config.write_text("")


def test_git_itself_skips_a_mailmap_file_that_is_not_there(tmp_path, repos):
    """Why Sijl checks the file: git maps nothing and says nothing, with exit code 0."""
    git = GitRunner(mailmap=tmp_path / "no-such-mailmap")
    out = git.run(repos / "app", "log", "-z", "--format=%aE")
    assert OLD_LAPTOP.email in out.decode()


# ---------------------------------------------------------------- a file git would ignore


def _unusable(tmp_path: Path, how: str) -> str:
    if how == "missing":
        return str(tmp_path / "no-such-mailmap")
    if how == "folder":
        (tmp_path / "a-folder").mkdir()
        return str(tmp_path / "a-folder")
    if how == "fifo":  # opening one would wait for a writer: refused before any open
        os.mkfifo(tmp_path / "a-fifo")
        return str(tmp_path / "a-fifo")
    if how == "too long":
        return str(tmp_path / ("m" * 300))
    locked = mailmap(tmp_path, MINE)
    if how == "folder not searchable":
        locked.parent.chmod(0o600)
    else:
        locked.chmod(0)
    return str(locked)


@pytest.mark.parametrize(
    ("how", "reason"),
    [
        ("missing", "it does not exist"),
        ("folder", "it is a folder"),
        ("fifo", "it is not a regular file"),
        ("unreadable", "Permission denied"),
        ("folder not searchable", "Permission denied"),
        ("too long", "File name too long"),
    ],
)
def test_a_file_git_would_ignore_is_a_configuration_error(tmp_path, repos, how, reason):
    if "Permission" in reason and os.geteuid() == 0:
        pytest.skip("root reads any file")
    given = _unusable(tmp_path, how)
    file = config(tmp_path, given)
    result = runner.invoke(app, ["report", *report_args(repos), "--config", str(file),
                                 *PERIOD_ARGS])  # fmt: skip
    assert result.exit_code == 2, result.output
    if (tmp_path / "personal").exists():
        (tmp_path / "personal").chmod(0o700)  # so pytest can remove it
    said = " ".join(result.stderr.split())
    assert "identity.mailmap" in said and "is not a file Sijl can read" in said
    assert f"({reason})" in said and f"set in {file}" in said and result.stdout == ""


def test_a_nul_in_the_path_is_a_configuration_error(tmp_path, repos):
    file = tmp_path / "config.toml"
    file.write_text('[identity]\nmailmap = "/tmp/mail\\u0000map"\n', encoding="utf-8")
    result = runner.invoke(app, ["report", *report_args(repos), "--config", str(file),
                                 *PERIOD_ARGS])  # fmt: skip
    assert result.exit_code == 2, result.output
    assert "is not a file Sijl can read" in " ".join(result.stderr.split())


def test_the_error_shows_where_home_led(tmp_path, repos, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    file = config(tmp_path, "~/missing-mailmap")
    result = runner.invoke(app, ["report", *report_args(repos), "--config", str(file),
                                 *PERIOD_ARGS])  # fmt: skip
    assert result.exit_code == 2, result.output
    said = " ".join(result.stderr.split())
    assert f"~/missing-mailmap ({tmp_path / 'home' / 'missing-mailmap'})" in said


def test_a_home_folder_that_cannot_be_found_is_a_configuration_error():
    with pytest.raises(InvalidSetting, match=r"identity\.mailmap") as caught:
        Settings(mailmap="~no-such-user-sijl-test/mailmap")
    assert caught.value.key == "identity.mailmap"


def test_the_error_names_the_environment_variable_when_it_set_the_path(tmp_path, repos):
    missing = str(tmp_path / "no-such-mailmap")
    result = runner.invoke(app, ["report", *report_args(repos), *PERIOD_ARGS],
                           env={"SIJL_MAILMAP": missing})  # fmt: skip
    assert result.exit_code == 2, result.output
    said = " ".join(result.stderr.split())
    assert "is not a file Sijl can read" in said and "set by $SIJL_MAILMAP" in said


# ------------------------------------------------------------- identities and the digest


def test_identities_shows_the_address_as_written_and_as_mapped(tmp_path, repos):
    file = config(tmp_path, str(mailmap(tmp_path, MINE)))
    result = runner.invoke(app, ["identities", *report_args(repos), "--config", str(file),
                                 "--json", "--all-time"])  # fmt: skip
    assert result.exit_code == 0, result.output
    rows = {row["address"]: row for row in json.loads(result.stdout)["rows"]}
    old = rows[OLD_LAPTOP.email]
    assert old["mailmap"] == [{"address": ME.email, "repository": "app"}]


def test_the_digest_redacts_a_name_only_the_personal_mailmap_gives(tmp_path, repos):
    """Sam once committed as "S. C.", before the period; Alex's mailmap gives Sam's name. The
    digest's redactor reads every name in the whole history after the mailmaps, with its own
    runner, so "Sam Colleague" in Alex's subject is replaced too."""
    app_repo = RepoBuilder.existing(repos / "app")
    app_repo.commit("docs: setup notes", at="2025-01-07T10:00:00+02:00", who=OLD_SAM)
    app_repo.commit(f"fix: the review notes from {COLLEAGUE.name}", at="2026-05-08T10:00:00+02:00")
    sams = f"{COLLEAGUE.name} <{COLLEAGUE.email}> <{OLD_SAM.email}>"

    def digest(*more: str) -> str:
        result = runner.invoke(app, ["digest", *report_args(repos), *PERIOD_ARGS, *more])
        assert result.exit_code == 0, result.output
        return result.stdout

    assert COLLEAGUE.name in digest()  # unknown to Sijl: no commit carries the name
    file = config(tmp_path, str(mailmap(tmp_path, MINE, sams)))
    assert COLLEAGUE.name not in digest("--config", str(file))


def test_ask_sends_no_name_only_the_personal_mailmap_gives(
    tmp_path,
    repos,
    claude,  # noqa: F811
):
    """`ask` builds its redactor's runner as `digest` does: the request never holds the name."""
    app_repo = RepoBuilder.existing(repos / "app")
    app_repo.commit("docs: setup notes", at="2025-01-07T10:00:00+02:00", who=OLD_SAM)
    app_repo.commit(f"fix: the review notes from {COLLEAGUE.name}", at="2026-05-08T10:00:00+02:00")
    sams = f"{COLLEAGUE.name} <{COLLEAGUE.email}> <{OLD_SAM.email}>"
    file = config(tmp_path, str(mailmap(tmp_path, MINE, sams)))
    claude.replies = [("Nothing to cite.", "end_turn", 0, 0)]
    result = runner.invoke(app, ["ask", QUESTION, *report_args(repos), *PERIOD_ARGS,
                                 "--config", str(file)], env=KEY, input="y\n")  # fmt: skip
    assert result.exit_code in (0, 3), result.output  # 3: the answer cites nothing
    (sent,) = claude.sent
    exact = ai.render_exact(sent, destination=claude.destination)
    assert "the review notes from" in exact and COLLEAGUE.name not in exact


# ------------------------------------------------ a mailmap line that maps an address alone


PAIRING = Who(COLLEAGUE.name, "pair@station.test")  # a shared pairing station, Sam at the keys


def test_a_line_mapping_an_address_alone_does_not_make_a_name_yours(tmp_path, repos):
    """`<alex@…> <pair@station.test>` gives Alex the station's commits, and git keeps the name
    as written: "Sam Colleague", now with Alex's address. A name is the user's only when it was
    written with one of their addresses, or a mailmap line gave it with one: Sam's stays Sam's,
    and the digest replaces it."""
    app_repo = RepoBuilder.existing(repos / "app")
    app_repo.commit("feat: at the pairing station", at="2026-05-07T10:00:00+02:00", who=PAIRING)
    app_repo.commit(f"fix: the review notes from {COLLEAGUE.name}", at="2026-05-08T10:00:00+02:00")
    file = config(tmp_path, str(mailmap(tmp_path, MINE, f"<{ME.email}> <{PAIRING.email}>")))
    result = runner.invoke(app, ["digest", *report_args(repos), *PERIOD_ARGS, "--config",
                                 str(file)])  # fmt: skip
    assert result.exit_code == 0, result.output
    assert "at the pairing station" in result.stdout  # counted: the user's own statement
    assert COLLEAGUE.name not in result.stdout


def test_a_person_after_the_mailmaps_keeps_a_name_only_a_mailmap_gave():
    """`parse_people_z`, one commit: author as written, author after the mailmaps (the address
    changed, the name not), committer twice the same, no trailer."""
    record = "\x1f".join(
        [
            COLLEAGUE.name,
            PAIRING.email,
            COLLEAGUE.name,
            ME.email,
            COLLEAGUE.name,
            PAIRING.email,
            COLLEAGUE.name,
            PAIRING.email,
            "",
        ]
    )
    people = parse_people_z(f"{record}\x00".encode())
    assert (COLLEAGUE.name, PAIRING.email) in people  # as written: Sam's name, Sam's commit
    assert (COLLEAGUE.name, ME.email) not in people  # the mailmap never gave Alex this name
    assert ("", ME.email) in people  # the address after the mailmap, no name
    assert PEOPLE_FORMAT.startswith("%an%x1f%ae%x1f%aN%x1f%aE")  # the order read above
