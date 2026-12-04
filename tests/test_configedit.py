"""`sijl identities --add` writes the config file (decision D7 of issue #1, ADR 0005).

The addresses go into the file's text where a person would put them, so comments and layout stay;
the new text must re-read as the old data with only `identity.emails` grown, or nothing is
written. A link, a file inside a scanned repository and a file changed since it was read are
refused, and the file is left as it was.
"""

from __future__ import annotations

import os
import re
import stat
import tomllib
from pathlib import Path

import pytest

from sijl import configedit
from sijl.configedit import EditRefused, diff, plan, write
from sijl.outfile import Place

ALEX = "alex@example.test"
LAPTOP = "alex@old-laptop.example.test"
NOREPLY = "40400001+alexgh@users.noreply.github.com"


def config(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "sijl" / "config.toml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode())
    return path


def added(path: Path, *addresses: str) -> str:
    """The file's text after `--add` and a yes."""
    write(plan(path, addresses, []), [])
    return path.read_bytes().decode()


def emails(text: str) -> list[str]:
    return tomllib.loads(text)["identity"]["emails"]


def test_a_missing_file_is_created_private_with_the_address(tmp_path):
    path = tmp_path / "sijl" / "config.toml"
    assert added(path, ALEX) == f'[identity]\nemails = ["{ALEX}"]\n'
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert stat.S_IMODE(path.parent.stat().st_mode) == 0o700


def test_a_one_line_list_grows_and_every_other_byte_stays(tmp_path):
    before = (
        '# Alex\'s settings\n[scan]\nroots = ["~/code"]  # work\n\n'
        f'[identity]\nemails = ["{ALEX}"]  # mine\n\n[window]\nlast = "6m"\n'
    )
    after = added(config(tmp_path, before), LAPTOP)
    assert after == before.replace(f'["{ALEX}"]', f'["{ALEX}", "{LAPTOP}"]')


def test_a_list_over_several_lines_gets_one_line_per_address_and_keeps_its_comments(tmp_path):
    before = f'[identity]\nemails = [\n    "{ALEX}",  # work\n]\n'
    after = added(config(tmp_path, before), LAPTOP, NOREPLY)
    assert after == (
        f'[identity]\nemails = [\n    "{ALEX}",  # work\n    "{LAPTOP}",\n    "{NOREPLY}",\n]\n'
    )


def test_a_list_over_several_lines_without_a_last_comma_keeps_that_style(tmp_path):
    before = f'[identity]\nemails = [\n  "{ALEX}"  # work\n]\n'
    after = added(config(tmp_path, before), LAPTOP)
    assert after == f'[identity]\nemails = [\n  "{ALEX}",  # work\n  "{LAPTOP}"\n]\n'


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        ("emails = []", f'emails = ["{LAPTOP}"]'),
        (f'emails = [ "{ALEX}", ]', f'emails = [ "{ALEX}", "{LAPTOP}", ]'),
        (f"emails = ['{ALEX}']", f"emails = ['{ALEX}', \"{LAPTOP}\"]"),
        (f'emails = ["{ALEX}",\n          "a]b@example.test"]', None),  # a `]` inside a string
    ],
)
def test_one_line_lists_of_every_shape(tmp_path, line, expected):
    after = added(config(tmp_path, f"[identity]\n{line}\n"), LAPTOP)
    assert emails(after)[-1] == LAPTOP
    if expected is not None:
        assert after == f"[identity]\n{expected}\n"


def test_an_identity_table_without_emails_gets_the_line_under_its_header(tmp_path):
    before = '[identity]  # who I am\n# none yet\n\n[scan]\nroots = ["~/code"]\n'
    after = added(config(tmp_path, before), ALEX)
    assert after == before.replace("# who I am\n", f'# who I am\nemails = ["{ALEX}"]\n')


def test_a_file_without_an_identity_table_gets_one_at_its_end(tmp_path):
    before = '[scan]\nroots = ["~/code"]'  # no newline at the end
    after = added(config(tmp_path, before), ALEX)
    assert after == f'{before}\n\n[identity]\nemails = ["{ALEX}"]\n'


def test_windows_line_ends_stay(tmp_path):
    before = f'[identity]\r\nemails = [\r\n  "{ALEX}",\r\n]\r\n'
    after = added(config(tmp_path, before), LAPTOP)
    assert after == f'[identity]\r\nemails = [\r\n  "{ALEX}",\r\n  "{LAPTOP}",\r\n]\r\n'


def test_an_address_already_there_in_any_case_is_named_and_not_added_again(tmp_path):
    path = config(tmp_path, f'[identity]\nemails = ["{ALEX}"]\n')
    edit = plan(path, [ALEX.upper(), LAPTOP, LAPTOP.upper(), f"  {LAPTOP} "], [])
    assert (edit.added, edit.already) == ((LAPTOP,), (ALEX.upper(),))
    nothing = plan(path, [ALEX], [])
    assert (nothing.added, nothing.new) == ((), nothing.old)


def test_an_address_with_quotes_or_controls_is_escaped_and_reads_back_as_given(tmp_path):
    odd = 'al"ex\\\x1b[2J@example.test'
    after = added(config(tmp_path, f'[identity]\nemails = ["{ALEX}"]\n'), odd)
    assert emails(after) == [ALEX, odd]
    assert "\x1b" not in after


def test_an_empty_address_is_refused(tmp_path):
    with pytest.raises(EditRefused, match="empty"):
        plan(config(tmp_path, ""), ["  "], [])


@pytest.mark.parametrize(
    "before",
    [
        f'identity.emails = ["{ALEX}"]\n',  # a dotted key at the top
        f'identity = {{ emails = ["{ALEX}"] }}\n',  # an inline table
        f'[identity]\nemails = ["""{ALEX}"""]\n',  # a string over several lines
    ],
)
def test_a_layout_the_edit_does_not_know_is_refused_with_the_line_to_add_by_hand(tmp_path, before):
    path = config(tmp_path, before)
    with pytest.raises(EditRefused) as refused:
        plan(path, [LAPTOP], [])
    assert f'emails = ["{ALEX}", "{LAPTOP}"]' in str(refused.value)
    assert path.read_bytes().decode() == before


def test_a_wrong_edit_is_caught_by_reading_the_new_text_back(tmp_path, monkeypatch):
    """The proof is what makes a text edit safe: an edit that changes anything else is refused."""
    path = config(tmp_path, f'[identity]\nemails = ["{ALEX}"]\n[window]\nlast = "6m"\n')
    monkeypatch.setattr(
        configedit,
        "_edited",
        lambda text, quoted: text.replace('"6m"', '"1y"').replace(
            f'"{ALEX}"]', f'"{ALEX}", {quoted[0]}]'
        ),
    )
    with pytest.raises(EditRefused, match="by hand"):
        plan(path, [LAPTOP], [])


def test_a_file_that_is_not_toml_is_refused(tmp_path):
    with pytest.raises(EditRefused, match="not valid TOML"):
        plan(config(tmp_path, "[identity\n"), [LAPTOP], [])


def test_a_linked_config_file_is_refused_and_names_the_file_to_give(tmp_path):
    real = config(tmp_path, f'[identity]\nemails = ["{ALEX}"]\n')
    link = tmp_path / "link.toml"
    link.symlink_to(real)
    with pytest.raises(EditRefused, match=re.escape(f"--config {os.path.realpath(real)}")):
        plan(link, [LAPTOP], [])
    assert link.is_symlink() and emails(real.read_text()) == [ALEX]


def _scanned(folder: Path) -> Place:
    found = folder.stat()
    tree = frozenset({(found.st_dev, found.st_ino)})
    return Place("dotfiles", (folder,), (folder / ".git",), tree)


def test_a_config_file_inside_a_scanned_repository_is_refused(tmp_path):
    path = config(tmp_path / "code" / "dotfiles", f'[identity]\nemails = ["{ALEX}"]\n')
    scanned = [_scanned(tmp_path / "code" / "dotfiles")]
    with pytest.raises(EditRefused, match="scanned repository dotfiles"):
        plan(path, [LAPTOP], scanned)
    edit = plan(path, [LAPTOP], [])
    with pytest.raises(EditRefused, match="scanned repository dotfiles"):
        write(edit, scanned)  # decided again when written
    assert emails(path.read_text()) == [ALEX]


def test_a_file_changed_since_it_was_read_is_left_as_the_other_change_made_it(tmp_path):
    path = config(tmp_path, f'[identity]\nemails = ["{ALEX}"]\n')
    edit = plan(path, [LAPTOP], [])
    path.write_text(f'[identity]\nemails = ["{ALEX}", "{NOREPLY}"]\n')
    with pytest.raises(EditRefused, match="changed"):
        write(edit, [])
    assert emails(path.read_text()) == [ALEX, NOREPLY]


def test_a_file_created_since_sijl_looked_is_not_replaced(tmp_path):
    path = tmp_path / "sijl" / "config.toml"
    edit = plan(path, [LAPTOP], [])
    config(tmp_path, f'[identity]\nemails = ["{ALEX}"]\n')
    with pytest.raises(EditRefused, match="changed"):
        write(edit, [])
    assert emails(path.read_text()) == [ALEX]


def test_the_file_keeps_its_permissions_and_no_temporary_file_is_left(tmp_path):
    path = config(tmp_path, f'[identity]\nemails = ["{ALEX}"]\n')
    os.chmod(path, 0o640)
    added(path, LAPTOP)
    assert stat.S_IMODE(path.stat().st_mode) == 0o640
    assert sorted(p.name for p in path.parent.iterdir()) == ["config.toml"]


def test_the_diff_shows_the_changed_line_with_the_file_named(tmp_path):
    path = config(tmp_path, f'[scan]\nroots = ["~/code"]\n\n[identity]\nemails = ["{ALEX}"]\n')
    lines = diff(plan(path, [LAPTOP], []))
    assert lines[:2] == [f"--- {path}", f"+++ {path}"]
    assert f'-emails = ["{ALEX}"]' in lines
    assert f'+emails = ["{ALEX}", "{LAPTOP}"]' in lines


def test_the_diff_of_a_new_file_says_it_is_new(tmp_path):
    path = tmp_path / "sijl" / "config.toml"
    lines = diff(plan(path, [ALEX], []))
    assert lines[:2] == ["--- (no file yet)", f"+++ {path}"]
    assert lines[-1] == f'+emails = ["{ALEX}"]'


def test_an_address_that_is_not_text_is_refused_before_anything_is_written(tmp_path):
    """A byte that is not UTF-8 on the command line reaches Python as a lone surrogate: it can
    be shown, but never written as UTF-8."""
    with pytest.raises(EditRefused, match="UTF-8"):
        plan(
            config(tmp_path, f'[identity]\nemails = ["{ALEX}"]\n'), ["alex\udcff@example.test"], []
        )


def test_characters_that_hide_what_text_is_are_written_escaped(tmp_path):
    """A right-to-left override or a C1 control would turn a `cat` of the file into a lie."""
    odd = "evil\x9b2J‮@example.test"
    after = added(config(tmp_path, f'[identity]\nemails = ["{ALEX}"]\n'), odd)
    assert emails(after) == [ALEX, odd]
    assert "\x9b" not in after and "‮" not in after


def test_a_line_separator_inside_a_comment_does_not_cut_the_comment(tmp_path):
    """TOML allows U+2028 in a comment; only a newline ends a line."""
    before = f"[identity] # who I am{chr(0x2028)}still the same comment\n[scan]\nmax_depth = 3\n"
    after = added(config(tmp_path, before), ALEX)
    assert after == before.replace("comment\n", f'comment\nemails = ["{ALEX}"]\n')
    lines = diff(plan(config(tmp_path, before), [LAPTOP], []))
    assert lines[-4:] == [
        f" [identity] # who I am{chr(0x2028)}still the same comment",  # one line, as it is
        f'+emails = ["{LAPTOP}"]',
        " [scan]",
        " max_depth = 3",
    ]


@pytest.mark.parametrize("kind", ["folder", "fifo"])
def test_a_config_path_that_is_not_a_regular_file_is_refused(tmp_path, kind):
    path = tmp_path / "sijl" / "config.toml"
    path.parent.mkdir()
    if kind == "folder":
        path.mkdir()
    else:
        os.mkfifo(path)  # reading it would wait for a writer forever
    with pytest.raises(EditRefused, match="not a regular file"):
        plan(path, [ALEX], [])
