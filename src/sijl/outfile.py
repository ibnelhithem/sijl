"""Where `report --out` and `digest --out` may write, and how they write (ADR 0009).

Sijl never writes into a repository it reads. It writes three kinds of files, each where the
user said: the report or digest (`--out`), the config file (only with `identities --add`, after a
yes: configedit.py) and the kept requests of `sijl ask --preview-file` (`check_new()`,
`create_new()`: a new file only). Two sources say where repositories are, and `--out` and
`--preview-file` listen to both (configedit.py compares identities only, ADR 0009):

- **every repository discovery found** (`places()`): its git dir, its main work tree and the
  linked worktrees git lists, known by identity, whether its history could be read or not (one
  under *Not scanned*, a missing object say, is still a repository: issue #49);
- **what is on disk along the path**, whatever discovery found: a folder named `.git` (any
  spelling) or with git's own layout (a HEAD, and `objects/` and `refs/` or a `commondir` file:
  a bare repository, a separate git dir) is a git dir; a folder holding a `.git` entry is the top
  of a work tree. That covers what discovery never opened: a clone inside a work tree, a
  repository outside every root or under a pruned folder, one git refused to open, a linked
  worktree moved with `mv`.

The rules:

- **Git's own files** — every git dir, and the `.git` entry at the top of every found work tree
  (a linked worktree's is a file pointing at its git dir) — are never written to: a report has no
  business there, and a file there can change what git does, or cut a worktree off from its
  repository. No file named `.git` is ever written either.
- **A work tree** is written to only when the path is **exactly given**: written in full on the
  command line — absolute, or from `~` — with **no symbolic link anywhere on the way**, the file
  itself included. A relative path (the folder the command runs in decided where it lands), a
  path a link leads into a repository, and a link inside the repository (one it committed, say:
  `reports/review.md` → another repository's hook) are refused, with the full path to give.

How it is decided and written: the folder the file goes into is **opened
one component at a time with `O_NOFOLLOW`**, from `/` down, so no link is followed unnoticed; each
folder opened is identified by `(st_dev, st_ino)` and compared with the found repositories'
folders by identity, never by spelling — on a case-insensitive file system `.GIT` is `.git`, and
a name may come in another Unicode normalisation — and looked at with five `lstat`s inside it
(`_looked_at()`: nothing read, no link followed). The file is then written **into that opened
folder**: a new temporary file (`O_CREAT | O_EXCL | O_NOFOLLOW`, mode 0600 while written, 0644
when done, flushed to disk) moved over the name with `os.replace()` — which replaces a link or a
hard link instead of writing through it. The CLI checks before rendering (`check()`, so a refusal
costs nothing) and `write()` decides again on the folders it opens, so a link swapped in between
cannot redirect the file.
"""

from __future__ import annotations

import errno
import os
import secrets
import stat
from collections.abc import Sequence
from contextlib import suppress
from dataclasses import dataclass, field
from pathlib import Path
from typing import BinaryIO

from sijl.discover import linked_worktrees
from sijl.git import GitError, GitRunner
from sijl.models import Repo

Identity = tuple[int, int]  # (st_dev, st_ino): what a file system calls the same file


class OutRefused(Exception):
    """`--out` may not be written: why, and what to give instead."""


@dataclass(frozen=True)
class Place:
    """A repository discovery found, as `--out` sees it: its name and paths (for messages) and
    the identities of its work trees and of git's own files."""

    name: str
    work_trees: tuple[Path, ...]  # the main worktree (none for a bare repository) and linked ones
    git_dirs: tuple[Path, ...]  # the common git dir, which holds every worktree's own git dir
    tree_ids: frozenset[Identity] = field(default_factory=frozenset)
    git_ids: frozenset[Identity] = field(default_factory=frozenset)  # git dirs, each tree's .git


def _identity(path: Path, *, follow: bool = True) -> Identity | None:
    try:
        found = os.stat(path) if follow else os.lstat(path)
    except OSError:
        return None
    return (found.st_dev, found.st_ino)


def places(repos: Sequence[Repo], git: GitRunner) -> list[Place]:
    """Each repository's work trees and git's own files, by path and by identity: give every
    repository discovery found (`Report.discovered`), not only the ones whose history was read.
    Only git's worktree list is asked for; a repository that cannot answer still counts with its
    main work tree and its git dir."""
    found = []
    for repo in repos:
        trees = [] if repo.bare else [repo.path]
        with suppress(GitError):  # unlisted: the main work tree and the git dir still count
            trees += [worktree.path for worktree in linked_worktrees(git, repo)]
        git_dirs = [repo.common_dir, *([repo.path] if repo.bare else [])]
        own = [_identity(d) for d in git_dirs] + [
            _identity(tree / ".git", follow=False) for tree in trees
        ]
        found.append(
            Place(
                repo.name,
                tuple(dict.fromkeys(Path(os.path.realpath(tree)) for tree in trees)),
                tuple(dict.fromkeys(Path(os.path.realpath(d)) for d in git_dirs)),
                frozenset(i for i in (_identity(tree) for tree in trees) if i is not None),
                frozenset(i for i in own if i is not None),
            )
        )
    return found


@dataclass(frozen=True)
class _Folder:
    """A folder `_walk()` opened, and what is on disk there: whatever discovery found, a folder
    with git's own layout is a git dir, and one holding a `.git` entry is a work tree's top."""

    identity: Identity
    path: Path  # as walked from `/`, for messages
    git_dir: bool  # named `.git` (any spelling), or HEAD, objects/ and refs/ in it
    work_tree: bool  # it holds a `.git` entry: a folder, a file or a link


class _Link(Exception):
    """A component of the path is a symbolic link; `opened` are the folders before it."""

    def __init__(self, opened: list[_Folder]) -> None:
        self.opened = opened


def _walk(folder: Path) -> tuple[int, list[_Folder]]:
    """`folder` (absolute) opened from `/` down, one component at a time, never through a link:
    its file descriptor, and every folder on the way, itself included."""
    fd = os.open("/", os.O_RDONLY | os.O_DIRECTORY)
    opened = [_looked_at(fd, Path("/"))]
    try:
        for part in folder.parts[1:]:
            try:
                nxt = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            except OSError as exc:
                if exc.errno in (errno.ELOOP, errno.ENOTDIR) and _is_link(fd, part):
                    raise _Link(opened) from None
                raise
            os.close(fd)
            fd = nxt
            opened.append(_looked_at(fd, opened[-1].path / part))
    except BaseException:
        os.close(fd)
        raise
    return fd, opened


def _looked_at(fd: int, path: Path) -> _Folder:
    """What the open folder `fd` is: five `lstat`s inside it, nothing read, no link followed.

    A git dir as git's own test (`is_git_directory()`) finds one: a HEAD that is not a folder,
    and either `objects` and `refs` — folders, or links, which git follows — or a `commondir`
    file, which sends git to another git dir for them (a linked worktree's own git dir)."""
    head, objects, refs, common, dot_git = (
        _mode(fd, n) for n in ("HEAD", "objects", "refs", "commondir", ".git")
    )
    layout = (
        head is not None and not stat.S_ISDIR(head)
        and ((_folder_or_link(objects) and _folder_or_link(refs))
             or (common is not None and stat.S_ISREG(common)))
    )  # fmt: skip
    named = path.name.casefold() == ".git"  # any spelling: `.GIT` is `.git` on macOS
    return _Folder(_fd_identity(fd), path, named or layout, dot_git is not None)


def _folder_or_link(mode: int | None) -> bool:
    return mode is not None and (stat.S_ISDIR(mode) or stat.S_ISLNK(mode))


def _mode(fd: int, name: str) -> int | None:
    try:
        return os.lstat(name, dir_fd=fd).st_mode
    except OSError:
        return None


def open_folder(folder: Path) -> tuple[int, list[Identity]]:
    """`folder` (absolute, its links already resolved) opened from `/` down, never through a
    link, and the identity of every folder on the way, itself included: where configedit.py
    writes the config file, decided on what it opened as `write()` here decides. A link on the
    way (one swapped in since the path was resolved) raises OSError(ELOOP). The caller closes
    the descriptor."""
    try:
        fd, opened = _walk(folder)
    except _Link:
        raise OSError(errno.ELOOP, "a symbolic link is on the way", str(folder)) from None
    return fd, [f.identity for f in opened]


def _fd_identity(fd: int) -> Identity:
    found = os.fstat(fd)
    return (found.st_dev, found.st_ino)


def _is_link(fd: int, name: str) -> bool:
    try:
        return stat.S_ISLNK(os.lstat(name, dir_fd=fd).st_mode)
    except OSError:
        return False


def _decide(
    given: Path, places: Sequence[Place], *, cwd: Path, flag: str = "--out"
) -> tuple[int, str]:
    """The opened folder `--out given` would be written into, and the file's name there — or
    `OutRefused` (module docstring), naming `flag`. The caller closes the descriptor."""
    typed = Path(os.path.abspath(cwd / given))  # `..` folded by name; links not followed
    name = typed.name
    real = Path(os.path.realpath(typed.parent)) / name
    trees = {i: place for place in places for i in place.tree_ids}
    own = {i: place for place in places for i in place.git_ids}
    if not name:
        raise OutRefused(f"{flag} {given} names a folder, not a file")
    if name.casefold() == ".git":  # any spelling: `.GIT` is `.git` where case does not count
        raise OutRefused(f"{flag} {given} is in git's own files (a .git): Sijl never writes there")
    via_link = False
    try:
        fd, opened = _walk(typed.parent)
    except _Link as link:
        _git_s_own(f"{flag} {given}", link.opened, own)
        inside = _inside(link.opened, trees)
        if inside is not None:  # a link inside a work tree: the repository decides where it lands
            raise OutRefused(_into(f"{flag} {given}", inside, real, flag)) from None
        via_link = True
        try:  # where the links lead, itself opened without links
            fd, opened = _walk(real.parent)
        except _Link:  # a loop: realpath() leaves it in place
            raise OSError(errno.ELOOP, "a symbolic link loop is on the way") from None
    try:
        entry = os.lstat(name, dir_fd=fd) if _exists(fd, name) else None
        _git_s_own(
            f"{flag} {given}", opened, own, entry=(entry.st_dev, entry.st_ino) if entry else None
        )
        inside = _inside(opened, trees)
        linked = via_link or (entry is not None and stat.S_ISLNK(entry.st_mode))
        if inside is not None and (not given.is_absolute() or linked):
            raise OutRefused(_into(f"{flag} {given}", inside, real, flag))
    except BaseException:
        os.close(fd)
        raise
    return fd, name


def _git_s_own(
    given: str, opened: list[_Folder], own: dict[Identity, Place], *, entry: Identity | None = None
) -> None:
    """Refuse a path through any git dir: a found repository's (by identity, the file already
    there included: a linked worktree's `.git` file), or any folder named `.git` or with git's
    layout, whichever repository it belongs to."""
    ids = [*(f.identity for f in opened), *([entry] if entry is not None else [])]
    mine = next((own[i] for i in ids if i in own), None)
    if mine is not None:
        raise OutRefused(
            f"{given} is in git's own files of the repository {mine.name}: Sijl never writes there"
        )
    git_dir = next((f for f in opened if f.git_dir), None)
    if git_dir is not None:
        raise OutRefused(f"{given} is in git's own files ({git_dir.path}): Sijl never writes there")


def _inside(opened: list[_Folder], trees: dict[Identity, Place]) -> Place | Path | None:
    """The work tree the folders lead into: a found repository's (its Place), else the nearest
    folder holding a `.git` entry (its path), else None."""
    found = next((trees[f.identity] for f in opened if f.identity in trees), None)
    if found is not None:
        return found
    return next((f.path for f in reversed(opened) if f.work_tree), None)


def _exists(fd: int, name: str) -> bool:
    try:
        os.lstat(name, dir_fd=fd)
    except FileNotFoundError:
        return False
    return True


def _into(given: str, inside: Place | Path, real: Path, flag: str) -> str:
    if isinstance(inside, Place):
        where = inside.name + (f" ({inside.work_trees[0]})" if inside.work_trees else "")
    else:
        where = f"at {inside}"
    return (
        f"{given} would write into the repository {where}, and Sijl does not write into "
        "a repository unless you give the file's full path, with no symbolic link on the way: "
        f"{flag} {real}"
    )


def check(given: Path, places: Sequence[Place], *, cwd: Path) -> None:
    """Whether `--out given` may be written — `OutRefused` if not; nothing is written."""
    fd, _ = _decide(given, places, cwd=cwd)
    os.close(fd)


def write(given: Path, text: str, places: Sequence[Place], *, cwd: Path) -> None:
    """Write the report at `--out given`, deciding again on the folder it is written into
    (module docstring): a new file there, moved over the name — never through a link."""
    fd, name = _decide(given, places, cwd=cwd)
    temporary = f".{name}.sijl-{secrets.token_hex(6)}"
    try:
        out = os.open(
            temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=fd
        )
        try:
            with os.fdopen(out, "w", encoding="utf-8") as file:
                file.write(text)
                file.flush()
                os.fsync(file.fileno())
                os.fchmod(file.fileno(), 0o644)
            os.replace(temporary, name, src_dir_fd=fd, dst_dir_fd=fd)
        except BaseException:
            with suppress(OSError):
                os.unlink(temporary, dir_fd=fd)
            raise
    finally:
        os.close(fd)


def check_new(given: Path, places: Sequence[Place], *, cwd: Path, flag: str) -> None:
    """Whether a new file may be made at `flag given` (`sijl ask --preview-file`, issue #3): the
    `--out` rules, no file, link or folder of that name yet, and a folder this user may write
    in — `OutRefused`, naming `flag`, if not. Nothing is written."""
    fd, name = _decide(given, places, cwd=cwd, flag=flag)
    try:
        if _exists(fd, name):
            raise OutRefused(_taken(given, flag))
        if not os.access(".", os.W_OK, dir_fd=fd):  # the opened folder itself
            raise OutRefused(f"{flag} {given}: its folder cannot be written")
    finally:
        os.close(fd)


def create_new(given: Path, places: Sequence[Place], *, cwd: Path, flag: str) -> BinaryIO:
    """A new file at `flag given`, open for writing in binary and unbuffered (a write that fails
    leaves nothing waiting to be written later): decided again on the folder it is made in, then
    created there exclusively and owner-only (`O_CREAT | O_EXCL | O_NOFOLLOW`, 0600), so no
    file, link or hard link already at that name is ever written through — not even one that
    appeared since `check_new()`. The caller keeps it open and closes it."""
    fd, name = _decide(given, places, cwd=cwd, flag=flag)
    try:
        made = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
        out = os.open(name, made, 0o600, dir_fd=fd)
    except FileExistsError:  # O_EXCL: a file, a link (dangling or not) or a folder
        raise OutRefused(_taken(given, flag)) from None
    finally:
        os.close(fd)
    return os.fdopen(out, "wb", buffering=0)


def _taken(given: Path, flag: str) -> str:
    return f"{flag} {given} already exists: Sijl never overwrites a file; give a new name"
