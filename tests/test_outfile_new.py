"""`outfile.check_new()` and `create_new()` (issue #3, `sijl ask --preview-file`): a new file,
never an existing one — not a file, a link, a dangling link or a hard link — created owner-only
(0600) and exclusively in the folder opened without following links, under the `--out` rules
(ADR 0009), each refusal naming the flag it came from."""

import os
import stat
from pathlib import Path

import pytest

from sijl.outfile import OutRefused, check_new, create_new
from tests.gitfactory import RepoBuilder

FLAG = "--preview-file"


def test_a_new_file_is_created_owner_only_and_empty(tmp_path) -> None:
    target = tmp_path / "kept" / "request.txt"
    target.parent.mkdir()
    check_new(target, [], cwd=tmp_path, flag=FLAG)
    with create_new(target, [], cwd=tmp_path, flag=FLAG) as file:
        assert stat.S_IMODE(os.fstat(file.fileno()).st_mode) == 0o600
        file.write(b"request 1\n")
    assert target.read_bytes() == b"request 1\n"
    assert stat.S_IMODE(target.stat().st_mode) == 0o600


@pytest.mark.parametrize("kind", ["file", "link", "dangling link", "hard link", "folder"])
def test_an_existing_name_is_never_written(kind, tmp_path) -> None:
    other = tmp_path / "other.txt"
    other.write_text("keep me\n")
    target = tmp_path / "request.txt"
    if kind == "file":
        target.write_text("mine\n")
    elif kind == "link":
        target.symlink_to(other)
    elif kind == "dangling link":
        target.symlink_to(tmp_path / "nowhere.txt")
    elif kind == "hard link":
        os.link(other, target)
    else:
        target.mkdir()
    for step in (check_new, create_new):
        with pytest.raises(OutRefused, match=r"--preview-file .* already exists: Sijl never"):
            step(target, [], cwd=tmp_path, flag=FLAG)
    assert other.read_text() == "keep me\n" and not (tmp_path / "nowhere.txt").exists()


def test_a_file_that_appears_after_the_check_is_never_written(tmp_path) -> None:
    target = tmp_path / "request.txt"
    check_new(target, [], cwd=tmp_path, flag=FLAG)
    target.write_text("someone else's\n")  # between the check and the creation
    with pytest.raises(OutRefused, match="already exists"):
        create_new(target, [], cwd=tmp_path, flag=FLAG)
    assert target.read_text() == "someone else's\n"


def test_the_out_rules_apply_and_name_the_flag(tmp_path) -> None:
    repo = RepoBuilder(tmp_path / "app")
    with pytest.raises(OutRefused, match=r"^--preview-file .* is in git's own files"):
        check_new(repo.path / ".git" / "request.txt", [], cwd=tmp_path, flag=FLAG)
    with pytest.raises(OutRefused, match=r"^--preview-file request\.txt would write into the repo"):
        check_new(Path("request.txt"), [], cwd=repo.path, flag=FLAG)
    exact = repo.path / "request.txt"  # the exact path, as for --out
    check_new(exact, [], cwd=tmp_path, flag=FLAG)
