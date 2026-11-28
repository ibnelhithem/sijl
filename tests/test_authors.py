"""sijl.authors: every author address in the history, one row each (decision D2 of issue #1).

Pure rules over commits that were already counted the way the report counts them (collect +
collapse, for every author): no repository is needed, so every case is built with `raw_commit()`
and the fictional people of `tests/gitfactory.py`.
"""

from __future__ import annotations

from itertools import count
from pathlib import Path

from sijl.authors import Row, rows
from sijl.collect import Collection, RepoCommits
from sijl.identity import IdentitySet
from sijl.models import RawCommit, Repo
from tests.gitfactory import COLLEAGUE, LOOKALIKE, ME, ME_ALT_NAME, Who, raw_commit

_SHAS = count(1)


def repo(name: str) -> Repo:
    path = Path("/code") / name
    return Repo(name=name, path=path, common_dir=path / ".git", bare=False)


def held(name: str, *commits: RawCommit, **lists: tuple[RawCommit, ...]) -> RepoCommits:
    """One repository's commits as collect() hands them over: counted, plus `local_only` and
    `merges` when given."""
    return RepoCommits(repo=repo(name), commits=commits, **lists)


def collection(*repos: RepoCommits) -> Collection:
    return Collection(repos=repos, skipped=(), merges_left_out=0, seen_in_other_clones=0)


def made(who: Who, n: int, *, email: str = "", mapped_to: Who | None = None) -> list[RawCommit]:
    """`n` commits by `who` — written with `email` when given (another spelling) — each with its
    own SHA; `mapped_to`: the person the repository's .mailmap turns the author into."""
    written = email or who.email
    after = mapped_to or Who(who.name, written)
    return [
        raw_commit(
            who=who,
            sha=f"{next(_SHAS):040x}",
            author_email_raw=written,
            author_name=after.name,
            author_email=after.email,
        )
        for _ in range(n)
    ]


def by_address(found: list[Row]) -> dict[str, Row]:
    return {row.address: row for row in found}


MINE = IdentitySet.from_emails([ME.email])
OLD_LAPTOP = Who("alex", "alex@old-laptop.acme.test")  # a laptop's default name


def test_two_names_on_one_address_are_one_row_listing_both_names() -> None:
    history = collection(held("app", *made(ME, 45), *made(ME_ALT_NAME, 5)))
    [row] = rows(history, MINE)
    assert row.address == ME.email
    assert row.commits == 50
    assert row.names == ((ME.name, 45), (ME_ALT_NAME.name, 5))


def test_an_address_in_two_spellings_of_case_is_one_row_in_its_most_frequent_spelling() -> None:
    upper, lower = "Sam.Colleague@ACME.test", "sam.colleague@acme.test"
    history = collection(held("app", *made(COLLEAGUE, 3, email=upper), *made(COLLEAGUE, 7)))
    [row] = rows(history, MINE)
    assert (row.address, row.commits) == (lower, 10)
    assert not row.configured


def test_a_mailmapped_commit_stays_under_the_address_as_written_with_the_mapping_beside_it():
    history = collection(
        held("app", *made(OLD_LAPTOP, 30, mapped_to=ME)),  # its .mailmap maps the old laptop
        held("api", *made(OLD_LAPTOP, 12)),  # no .mailmap here
    )
    [row] = rows(history, MINE)
    assert (row.address, row.commits) == (OLD_LAPTOP.email, 42)
    assert row.mailmap == ((ME.email, "app"),)  # per repository where it differs
    assert row.names == ((OLD_LAPTOP.name, 42),)  # as written, not as .mailmap renames it
    assert [(r.name, n) for r, n in row.repositories] == [("app", 30), ("api", 12)]


def test_the_count_splits_into_already_counted_and_what_adding_it_adds() -> None:
    history = collection(
        held("app", *made(ME, 50), *made(OLD_LAPTOP, 30, mapped_to=ME)),
        held("api", *made(OLD_LAPTOP, 12)),
    )
    found = by_address(rows(history, MINE))
    mine, old = found[ME.email], found[OLD_LAPTOP.email]
    assert (mine.configured, mine.commits, mine.already_counted, mine.would_add) == (
        True,
        50,
        50,
        0,
    )
    assert (old.configured, old.commits, old.already_counted, old.would_add) == (
        False,
        42,
        30,
        12,
    )


def test_adding_an_address_also_adds_the_commits_a_mailmap_maps_onto_it() -> None:
    """D1's promise the other way round: with nothing configured, adding the work address makes
    the report count the old laptop's commits that `app`'s .mailmap turns into it, too. They stay
    in the old laptop's row (D2): only "adding it adds" includes them, and says how many."""
    history = collection(
        held("app", *made(ME, 50), *made(OLD_LAPTOP, 30, mapped_to=ME)),
        held("api", *made(OLD_LAPTOP, 12)),
    )
    found = by_address(rows(history, None))
    mine, old = found[ME.email], found[OLD_LAPTOP.email]
    assert (mine.commits, mine.would_add, mine.adds_through_mailmap) == (50, 50 + 30, 30)
    assert (old.commits, old.would_add, old.adds_through_mailmap) == (42, 42, 0)
    assert sum(row.commits for row in found.values()) == 50 + 42  # the rows still add up


def test_a_commit_already_counted_is_not_added_again_through_mailmap() -> None:
    """With the old laptop configured, its 30 mapped commits are counted already: adding the
    work address adds only its own 50."""
    history = collection(held("app", *made(ME, 50), *made(OLD_LAPTOP, 30, mapped_to=ME)))
    found = by_address(rows(history, IdentitySet.from_emails([OLD_LAPTOP.email])))
    mine = found[ME.email]
    assert (mine.already_counted, mine.would_add, mine.adds_through_mailmap) == (0, 50, 0)


def test_every_commit_is_in_exactly_one_row() -> None:
    history = collection(
        held("app", *made(ME, 4), *made(ME_ALT_NAME, 2), *made(COLLEAGUE, 3, email="SAM@x.test")),
        held("api", *made(LOOKALIKE, 5), *made(OLD_LAPTOP, 6, mapped_to=ME), *made(COLLEAGUE, 1)),
    )
    found = rows(history, MINE)
    assert sum(row.commits for row in found) == len(history.commits) == 21
    assert len({row.address.casefold() for row in found}) == len(found)  # one row per address


def merge_by(who: Who, sha: str) -> RawCommit:
    """A merge commit (two parents) by `who`."""
    return raw_commit(who=who, sha=sha, parents=("b" * 40, "d" * 40), subject="Merge branch 'x'")


def test_commits_not_pushed_yet_and_merges_are_counted_apart_in_their_row() -> None:
    unpushed = tuple(made(ME, 1))
    merge = merge_by(ME, "e" * 40)
    history = collection(held("app", *made(ME, 2), local_only=unpushed, merges=(merge,)))
    [row] = rows(history, MINE)
    assert (row.commits, row.not_pushed, row.merges) == (2, 1, 1)
    assert (row.already_counted, row.would_add) == (2, 0)  # neither is in the report's total


def test_a_merge_found_in_two_clones_is_one_merge() -> None:
    merge = merge_by(COLLEAGUE, "e" * 40)
    history = collection(held("app", merges=(merge,)), held("app-copy", merges=(merge,)))
    [row] = rows(history, MINE)
    assert (row.address, row.commits, row.merges) == (COLLEAGUE.email, 0, 1)


def test_an_address_used_only_for_merges_still_has_its_row() -> None:
    """An address used only for GitHub's merge button would otherwise look unused (D1)."""
    merger = Who("alexgh", "40400001+alexgh@users.noreply.github.com")
    history = collection(held("app", *made(ME, 3), merges=(merge_by(merger, "e" * 40),)))
    found = by_address(rows(history, MINE))
    assert (found[merger.email].commits, found[merger.email].merges) == (0, 1)
