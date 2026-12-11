"""`sijl ask --preview-file PATH` (issue #3, ADR 0011): every request of the command kept in one
new file, written before the question so it exists when the answer is no; owner-only, never
overwritten, under the `--out` rules; each later request after its own heading; the screen gives
each request's sha256. Without the flag nothing outlives the command (test_cli_ask)."""

import errno
import hashlib
import re
import stat
import tempfile

from typer.testing import CliRunner

from sijl import ai, cli
from sijl.cli import app
from tests.gitfactory import RepoBuilder
from tests.test_cli_ask import KEY, QUESTION, FakeClaude, args, claude, repos  # noqa: F401

runner = CliRunner()
HEADING = "───── request 2 ─────\n"


def kept_sha(stderr: str, n: int = 1) -> str:
    return re.search(rf", request {n}: .* sha256 ([0-9a-f]{{64}})", stderr).group(1)


def test_a_request_answered_no_is_kept_whole_and_owner_only(
    claude,  # noqa: F811
    repos,  # noqa: F811
    tmp_path,
) -> None:
    target = tmp_path / "kept" / "request.txt"
    target.parent.mkdir()
    result = runner.invoke(app, args(repos, QUESTION, "--preview-file", str(target)), env=KEY,
                           input="n\n")  # fmt: skip
    assert result.exit_code == 0, result.output
    assert claude.sent == [] and result.stderr.rstrip().endswith("Nothing was sent to Claude.")
    data = target.read_bytes()
    assert data.startswith(b"What Sijl will send to Claude\n") and QUESTION.encode() in data
    assert hashlib.sha256(data).hexdigest() == kept_sha(result.stderr)
    assert f"Kept in {target}, request 1: " in result.stderr
    assert stat.S_IMODE(target.stat().st_mode) == 0o600


def test_the_kept_request_is_byte_for_byte_what_is_sent(
    claude,  # noqa: F811
    repos,  # noqa: F811
    tmp_path,
) -> None:
    target = tmp_path / "request.txt"
    claude.replies = [("PROJ-12.", "end_turn", 0, 0)]
    result = runner.invoke(app, args(repos, QUESTION, "--preview-file", str(target)), env=KEY,
                           input="y\n")  # fmt: skip
    assert result.exit_code == 0, result.output
    (sent,) = claude.sent
    assert target.read_text(encoding="utf-8") == ai.render_exact(
        sent, destination=claude.destination
    )


def test_each_request_of_a_session_follows_its_own_heading(
    claude,  # noqa: F811
    repos,  # noqa: F811
    tmp_path,
) -> None:
    target = tmp_path / "request.txt"
    claude.replies = [("PROJ-12.", "end_turn", 2_000, 0), ("Done.", "end_turn", 0, 2_000)]
    result = runner.invoke(app, args(repos, QUESTION, "-i", "--preview-file", str(target)),
                           env=KEY, input="y\nWhich tickets?\n\n")  # fmt: skip
    assert result.exit_code == 0, result.output
    first, second = (ai.render_exact(p, destination=claude.destination) for p in claude.sent)
    assert target.read_text(encoding="utf-8") == first + HEADING + second
    assert kept_sha(result.stderr, 2) == hashlib.sha256(second.encode()).hexdigest()


def test_an_existing_file_is_never_overwritten_and_nothing_is_read(
    claude,  # noqa: F811
    repos,  # noqa: F811
    tmp_path,
) -> None:
    target = tmp_path / "request.txt"
    target.write_text("mine\n")
    result = runner.invoke(app, args(repos, QUESTION, "--preview-file", str(target)), env=KEY,
                           input="y\n")  # fmt: skip
    assert result.exit_code == 2, result.output
    assert "already exists: Sijl never overwrites a file" in result.stderr
    assert "What Sijl will send" not in result.stderr  # stopped before the scan
    assert target.read_text() == "mine\n" and claude.sent == [] and claude.closed


def test_a_relative_path_inside_a_repository_is_refused(
    claude,  # noqa: F811
    repos,  # noqa: F811
    tmp_path,
    monkeypatch,
) -> None:
    inside = RepoBuilder(tmp_path / "notes")
    monkeypatch.chdir(inside.path)
    result = runner.invoke(app, args(repos, QUESTION, "--preview-file", "request.txt"), env=KEY,
                           input="y\n")  # fmt: skip
    assert result.exit_code == 2, result.output
    assert "--preview-file request.txt would write into the repository" in result.stderr
    assert not (inside.path / "request.txt").exists() and claude.sent == []


def test_a_long_request_is_summarised_with_the_kept_file_and_no_temporary_copy(
    claude,  # noqa: F811
    repos,  # noqa: F811
    monkeypatch,
    tmp_path,
) -> None:
    folder = tmp_path / "tmp"
    folder.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(folder))
    monkeypatch.setattr(ai, "PREVIEW_MAX_CHARS", 1_000)
    target = tmp_path / "request.txt"
    claude.replies = [("PROJ-12.", "end_turn", 0, 0)]
    result = runner.invoke(app, args(repos, QUESTION, "--preview-file", str(target)), env=KEY,
                           input="y\n")  # fmt: skip
    assert result.exit_code == 0, result.output
    assert "too long to read here" in result.stderr
    assert f"  {target}, request 1" in result.stderr
    assert hashlib.sha256(target.read_bytes()).hexdigest() in result.stderr
    assert list(folder.iterdir()) == []  # no temporary folder was ever made


class FullDisk:
    """A kept file on a full disk: every write fails, as the kernel says ENOSPC."""

    def __init__(self) -> None:
        self.closed = False

    def write(self, data) -> int:
        raise OSError(errno.ENOSPC, "No space left on device")

    def flush(self) -> None:
        raise OSError(errno.ENOSPC, "No space left on device")

    def fileno(self) -> int:
        raise OSError(errno.EBADF, "not a real file")

    def close(self) -> None:
        self.closed = True
        raise OSError(errno.ENOSPC, "No space left on device")


def test_a_request_that_cannot_be_kept_ends_cleanly_and_nothing_is_sent(
    claude,  # noqa: F811
    repos,  # noqa: F811
    monkeypatch,
    tmp_path,
) -> None:
    disk = FullDisk()
    monkeypatch.setattr(cli, "create_new", lambda *args, **kwargs: disk)
    result = runner.invoke(app, args(repos, QUESTION, "--preview-file", str(tmp_path / "r.txt")),
                           env=KEY, input="y\n")  # fmt: skip
    assert result.exit_code == 4, result.output
    assert "could not keep the request (No space left on device): nothing was sent" in (
        result.stderr
    )
    assert isinstance(result.exception, SystemExit)  # a clean exit, not an OSError at the end
    assert claude.sent == [] and claude.closed and disk.closed


def test_a_name_taken_after_the_checks_is_never_written_and_nothing_is_sent(
    claude,  # noqa: F811
    repos,  # noqa: F811
    monkeypatch,
    tmp_path,
) -> None:
    target = tmp_path / "request.txt"
    real, calls = cli.check_new, []

    def check_then_taken(*a, **k):
        real(*a, **k)
        calls.append(1)
        if len(calls) == 2:  # after the scan's check, before the file is made
            target.write_text("someone else's\n")

    monkeypatch.setattr(cli, "check_new", check_then_taken)
    result = runner.invoke(app, args(repos, QUESTION, "--preview-file", str(target)), env=KEY,
                           input="y\n")  # fmt: skip
    assert result.exit_code == 4, result.output
    assert "already exists" in result.stderr and "nothing was sent" in result.stderr
    assert target.read_text() == "someone else's\n" and claude.sent == []


def test_a_folder_that_cannot_be_written_is_refused_before_the_scan(
    claude,  # noqa: F811
    repos,  # noqa: F811
    tmp_path,
) -> None:
    folder = tmp_path / "locked"
    folder.mkdir()
    folder.chmod(0o500)
    try:
        result = runner.invoke(app, args(repos, QUESTION, "--preview-file",
                                         str(folder / "r.txt")), env=KEY, input="y\n")  # fmt: skip
    finally:
        folder.chmod(0o700)
    assert result.exit_code == 2, result.output
    assert "cannot be written" in result.stderr and "What Sijl will send" not in result.stderr


def test_the_path_is_shown_on_one_line_however_it_is_named(
    claude,  # noqa: F811
    repos,  # noqa: F811
    monkeypatch,
    tmp_path,
) -> None:
    monkeypatch.setattr(ai, "PREVIEW_MAX_CHARS", 1_000)  # the summary, a block of lines
    target = tmp_path / "x\nFAKE LINE.txt"
    claude.replies = [("PROJ-12.", "end_turn", 0, 0)]
    result = runner.invoke(app, args(repos, QUESTION, "--preview-file", str(target)), env=KEY,
                           input="y\n")  # fmt: skip
    assert result.exit_code == 0, result.output
    assert "\nFAKE LINE.txt" not in result.stderr and "x\\x0aFAKE LINE.txt" in result.stderr
