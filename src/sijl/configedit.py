"""How `sijl identities --add` writes the config file (decision D7 of issue #1, ADR 0005).

Besides the report `--out` writes (outfile.py), the config file is the one file Sijl writes, and
only here: the addresses the user named, after the change was shown and they said yes.

- **A text edit, proven.** The addresses go where a person would put them: into `[identity]`'s
  `emails = [...]`, else a new `emails` line under `[identity]`, else a new `[identity]` table at
  the end. So the user's comments and layout stay, with no new dependency. The new text is then
  read back with `tomllib` and must equal the old file's data with only `identity.emails` grown
  by the new addresses. If it does not (a layout the edit does not know, such as a dotted
  `identity.emails` key), nothing is written, and the refusal gives the line to add by hand.
- **Refused:** a config file that is a symbolic link (replacing it would cut the link; the refusal
  names the file it leads to), one inside a scanned repository (Sijl never writes into a
  repository it reads), and one changed since it was read.
- **Written as `--out` writes:** a new file in the same folder (`O_CREAT | O_EXCL | O_NOFOLLOW`),
  flushed to disk, moved over the name with `os.replace()`. It keeps the old file's permissions;
  a new file is 0600 (it holds your addresses), in a folder made 0700.
"""

from __future__ import annotations

import difflib
import errno
import os
import re
import secrets
import stat
import tomllib
from collections.abc import Callable, Iterable, Sequence
from contextlib import suppress
from dataclasses import dataclass
from itertools import accumulate
from pathlib import Path

from sijl.outfile import Identity, Place, open_folder
from sijl.text import hides

# Matched on a line without its indent (`_indent()`): a pattern that began with `[ \t]*` would
# restart at every blank of a long run (tests/test_regex_budget.py).
_TABLE = re.compile(r"\[[ \t]*identity[ \t]*\](?:[ \t]*#.*)?")  # fullmatch: `[identity]`
_EMAILS = re.compile(r"emails[ \t]*=[ \t]*\[")  # match: the list starts on this line
_STEP = "    "  # the indent of a first address in a list over several lines


class EditRefused(Exception):
    """`--add` may not change the config file: why, and what to do instead."""


@dataclass(frozen=True)
class Edit:
    """The change `--add` would make: the file's text as read (None: no file yet), the new text,
    the addresses it adds and the ones given that the file already holds."""

    path: Path
    old: str | None
    new: str
    added: tuple[str, ...]
    already: tuple[str, ...]


def plan(path: Path, addresses: Sequence[str], scanned: Sequence[Place]) -> Edit:
    """The config file at `path` with `addresses` added to `identity.emails`, proven by reading
    the new text back, or `EditRefused`. Reads only: nothing is written."""
    given = [a.strip() for a in addresses]
    if not all(given):
        raise EditRefused("an empty address cannot be added to identity.emails")
    for address in given:  # a byte that is not UTF-8 on the command line: a lone surrogate
        try:
            address.encode("utf-8")
        except UnicodeEncodeError:
            raise EditRefused(
                f"{address} holds a byte that is not UTF-8 text, so it cannot be written to the "
                "config file"
            ) from None
    folder = Path(os.path.realpath(path.parent))
    _refuse_inside(path, [i for f in (folder, *folder.parents) if (i := _identity(f))], scanned)
    old = _read(lambda: os.open(path, _READ), path)
    try:
        data = tomllib.loads(old or "")
    except tomllib.TOMLDecodeError as exc:
        raise EditRefused(f"{path} is not valid TOML ({exc}); nothing was changed") from None
    table = data.get("identity", {})
    current = table.get("emails", []) if isinstance(table, dict) else None
    if not isinstance(current, list) or not all(isinstance(e, str) for e in current):
        raise EditRefused(f"{path}: identity.emails must be a list of strings; nothing was changed")
    in_file = {e.strip().casefold() for e in current}
    added: list[str] = []
    already: list[str] = []
    seen: set[str] = set()
    for address in given:  # compared as identity.emails is matched: ignoring case
        key = address.casefold()
        if key not in seen:
            seen.add(key)
            (already if key in in_file else added).append(address)
    if not added:
        return Edit(path, old, old or "", (), tuple(already))
    new = _edited(old or "", [_quoted(a) for a in added])
    expected = {**data, "identity": {**table, "emails": [*current, *added]}}
    if new is None or _parsed(new) != expected:
        everything = ", ".join(_quoted(a) for a in [*current, *added])
        raise EditRefused(
            f"Sijl cannot add it safely to the layout of {path}, so nothing was changed. "
            f"Add it by hand under [identity]: emails = [{everything}]"
        )
    return Edit(path, old, new, tuple(added), tuple(already))


def diff(edit: Edit) -> list[str]:
    """The change as a unified diff, one line per item, the file named on both sides."""
    before = "(no file yet)" if edit.old is None else str(edit.path)
    return list(
        difflib.unified_diff(
            _shown(edit.old or ""), _shown(edit.new), before, str(edit.path), n=2, lineterm=""
        )
    )


def write(edit: Edit, scanned: Sequence[Place]) -> None:
    """Replace the file with `edit.new`, deciding again on the folder it goes into: opened from
    `/` down without following a link (`outfile.open_folder()`), compared with the scanned
    repositories by identity, the file read again through it, and a new file moved over the
    name there — never through a link, and never when the file changed since `plan()`."""
    if edit.old is None:
        edit.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    try:
        folder, opened = open_folder(Path(os.path.realpath(edit.path.parent)))
    except OSError as exc:
        if exc.errno != errno.ELOOP:
            raise
        raise EditRefused(
            f"a folder on the way to {edit.path} became a symbolic link; nothing was changed"
        ) from None
    try:
        _refuse_inside(edit.path, opened, scanned)
        name = edit.path.name
        if _read(lambda: os.open(name, _READ, dir_fd=folder), edit.path) != edit.old:
            raise EditRefused(f"{edit.path} changed since Sijl read it; nothing was changed")
        mode = 0o600  # a new file holds your addresses: yours alone
        with suppress(FileNotFoundError):
            mode = stat.S_IMODE(os.lstat(name, dir_fd=folder).st_mode)
        temporary = f".{name}.sijl-{secrets.token_hex(6)}"
        out = os.open(
            temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=folder
        )
        try:
            with os.fdopen(out, "wb") as file:
                file.write(edit.new.encode("utf-8"))
                file.flush()
                os.fsync(file.fileno())
                os.fchmod(file.fileno(), mode)
            os.replace(temporary, name, src_dir_fd=folder, dst_dir_fd=folder)
        except BaseException:
            with suppress(OSError):
                os.unlink(temporary, dir_fd=folder)
            raise
    finally:
        os.close(folder)


# Opening the config file: never through a link, and never waiting (a FIFO in its place).
_READ = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK


def _read(opening: Callable[[], int], path: Path) -> str | None:
    """The file `opening()` opens, as text with its line ends as they are; None when there is no
    file yet. A link, anything but a regular file, and bytes that are not UTF-8 are refused."""
    try:
        fd = opening()
    except FileNotFoundError:
        return None
    except OSError as exc:
        if exc.errno == errno.ELOOP:
            raise EditRefused(_link(path)) from None
        raise
    if not stat.S_ISREG(os.fstat(fd).st_mode):
        os.close(fd)
        raise EditRefused(f"{path} is not a regular file; nothing was changed")
    with os.fdopen(fd, "rb") as file:
        raw = file.read()
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        raise EditRefused(f"{path} is not UTF-8 text; nothing was changed") from None


def _link(path: Path) -> str:
    return (
        f"{path} is a symbolic link, and Sijl does not write through one; nothing was changed. "
        f"Give the file it leads to: --config {os.path.realpath(path)}"
    )


def _identity(folder: Path) -> Identity | None:
    try:
        found = os.stat(folder)
    except OSError:
        return None  # a folder not made yet
    return (found.st_dev, found.st_ino)


def _refuse_inside(path: Path, folders: Iterable[Identity], scanned: Sequence[Place]) -> None:
    """Refuse when one of `folders` (the file's folder and those above it) is a scanned
    repository's work tree or git's own files: compared by identity, never by spelling, as
    outfile.py compares them."""
    places = {i: place for place in scanned for i in place.tree_ids | place.git_ids}
    place = next((places[i] for i in folders if i in places), None)
    if place is not None:
        raise EditRefused(
            f"{path} is inside the scanned repository {place.name}, and Sijl never writes into "
            "a repository it reads; nothing was changed. Add the address by hand, or keep the "
            "config file elsewhere (--config)"
        )


def _parsed(text: str) -> dict[str, object] | None:
    try:
        return tomllib.loads(text)
    except tomllib.TOMLDecodeError:
        return None


def _quoted(address: str) -> str:
    """`address` as a TOML basic string: `"` and `\\` escaped, and as `\\uXXXX` every control
    character and every character `printable()` would show escaped (a right-to-left override
    would make a `cat` of the file lie)."""

    def one(char: str) -> str:
        if char in '"\\':
            return "\\" + char
        if ord(char) < 0x20 or ord(char) == 0x7F or hides(char):
            return f"\\u{ord(char):04X}" if ord(char) <= 0xFFFF else f"\\U{ord(char):08X}"
        return char

    return '"' + "".join(one(c) for c in address) + '"'


def _edited(text: str, quoted: list[str]) -> str | None:
    """`text` with the `quoted` addresses added where a person would add them, or None when the
    list could not be read (`plan()` proves the result either way)."""
    nl = "\r\n" if "\r\n" in text else "\n"
    lines = _lines(text)
    starts = list(accumulate((len(line) for line in lines), initial=0))
    bare = [line[len(_indent(line)) :].rstrip(" \t\r\n") for line in lines]
    table = next((n for n, line in enumerate(bare) if _TABLE.fullmatch(line)), None)
    if table is None:  # a new table at the end, after a blank line
        before = text if not text or text.endswith("\n") else text + nl
        return f"{before}{nl if before else ''}[identity]{nl}emails = [{', '.join(quoted)}]{nl}"
    end = next((n for n in range(table + 1, len(lines)) if bare[n].startswith("[")), len(lines))
    key = next((n for n in range(table + 1, end) if _EMAILS.match(bare[n])), None)
    if key is None:  # a new line under the header
        at = starts[table + 1]
        before = text[:at] if text[:at].endswith("\n") else text[:at] + nl
        return f"{before}emails = [{', '.join(quoted)}]{nl}{text[at:]}"
    opening = _EMAILS.match(bare[key])
    assert opening is not None  # found by the same pattern
    found = _list_end(text, starts[key] + len(_indent(lines[key])) + opening.end() - 1)
    if found is None:
        return None
    close, last = found
    if "\n" not in text[last:close]:  # the last address and the `]` share a line
        comma = text[last] == ","
        gap = "" if text[last] == "[" else " " if comma else ", "
        return f"{text[: last + 1]}{gap}{', '.join(quoted)}{',' if comma else ''}{text[last + 1 :]}"
    line_end = text.index("\n", last)  # after a comment on the last address's line
    if text[line_end - 1] == "\r":
        line_end -= 1
    indent = _indent(text[text.rfind("\n", 0, last) + 1 :])
    if text[last] == "[":
        indent += _STEP
    trailing = text[last] in "[,"  # the list ends each address with a comma
    added = "".join(
        f"{nl}{indent}{q}{',' if trailing or n < len(quoted) - 1 else ''}"
        for n, q in enumerate(quoted)
    )
    comma = "" if trailing else ","
    return f"{text[: last + 1]}{comma}{text[last + 1 : line_end]}{added}{text[line_end:]}"


def _lines(text: str) -> list[str]:
    """`text` cut after each newline, and only there: `str.splitlines()` would also cut at
    U+2028 and the like, which TOML allows inside a comment."""
    parts = text.split("\n")
    return [part + "\n" for part in parts[:-1]] + ([parts[-1]] if parts[-1] else [])


def _shown(text: str) -> list[str]:
    """`text`'s lines as the diff shows them: without their line ends."""
    return [line.rstrip("\r\n") for line in _lines(text)]


def _indent(line: str) -> str:
    """The blanks a line starts with (TOML's blanks: spaces and tabs)."""
    return line[: len(line) - len(line.lstrip(" \t"))]


def _list_end(text: str, start: int) -> tuple[int, int] | None:
    """For the `[` at `start`: the offset of its `]` and of the last character before it that is
    neither blank nor in a comment. Strings and comments are skipped; None if the list does not
    end, or holds a string over several lines."""
    depth, last, i = 0, start, start
    while i < len(text):
        char = text[i]
        if char == "#":
            i = text.find("\n", i)
            if i == -1:
                return None
            continue
        if char in "\"'":
            after = _string_end(text, i)
            if after is None:
                return None
            last, i = after - 1, after
            continue
        if char == "[":
            depth += 1
        elif char == "]":
            depth -= 1
            if depth == 0:
                return i, last
        if not char.isspace():
            last = i
        i += 1
    return None


def _string_end(text: str, start: int) -> int | None:
    """The offset just after the one-line string that starts at `start`; None for a string over
    several lines (`\"\"\"`, `'''`) or one that does not end on its line."""
    quote = text[start]
    if text.startswith(quote * 3, start):
        return None
    i = start + 1
    while i < len(text) and text[i] != "\n":
        if text[i] == "\\" and quote == '"':
            i += 2
            continue
        if text[i] == quote:
            return i + 1
        i += 1
    return None
