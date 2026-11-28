"""Every author address in a history, one row each: what `sijl identities` lists.

The input is a collection counted the way the report counts it, for every author (the period by
author day, no merge commits, once across clones and copies); nothing here reads git, so every
rule is testable without a repository.

One row is one author address as written in the commit (`%ae`), compared ignoring case —
`casefold()`, as `IdentitySet` compares — and shown in its most frequent spelling. So every
commit is in exactly one row, and the rows add up to the total. A row lists the names written
with its address and the address a repository's `.mailmap` turns it into; names are shown, never
used to group or to match (identity.py).

A row's count is split by what the configured addresses already count: a commit is counted
when its address as written, or the one after `.mailmap`, is configured (`IdentitySet.matches`),
exactly as the report decides it. What adding an address would add follows the same rule, so it
can be more than its row: the report would also count the commits written as other addresses
that a `.mailmap` turns into this one. Those stay in their own rows (one commit, one row); the
row only says how many of its "adding it adds" come that way.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Mapping
from dataclasses import dataclass, field

from sijl.collect import Collection
from sijl.identity import IdentitySet
from sijl.models import RawCommit, Repo


@dataclass(frozen=True)
class Row:
    """One author address and what the report does with its commits."""

    address: str  # as written, in its most frequent spelling
    commits: int  # counted the way the report counts them
    already_counted: int  # of `commits`: the configured addresses count them now
    would_add: int  # what adding the address to identity.emails adds to the report's total
    adds_through_mailmap: int  # of `would_add`: written as other addresses, .mailmap'd to it
    not_pushed: int  # only on this machine, in a repository with a remote: never in the total
    merges: int  # merge commits in the period: never counted as commits
    names: tuple[tuple[str, int], ...]  # (name as written, commits), most first
    mailmap: tuple[tuple[str, str], ...]  # (the address after .mailmap, repository name)
    repositories: tuple[tuple[Repo, int], ...]  # where its commits are, most first
    configured: bool  # the address itself is one of identity.emails
    user_email_in: int = 0  # repositories where git's `user.email` is this address: a mark only


@dataclass
class _Found:
    """One address's commits, each once: counted, kept apart as not pushed, and merges (by SHA:
    a merge found in two clones is one merge)."""

    counted: list[tuple[Repo, RawCommit]] = field(default_factory=list)
    apart: list[tuple[Repo, RawCommit]] = field(default_factory=list)
    merges: dict[str, tuple[Repo, RawCommit]] = field(default_factory=dict)

    def every(self) -> list[tuple[Repo, RawCommit]]:
        return [*self.counted, *self.apart, *self.merges.values()]


def _most_first(counts: Counter[str]) -> tuple[tuple[str, int], ...]:
    """Largest count first, then alphabetically: the same order on every run."""
    return tuple(sorted(counts.items(), key=lambda item: (-item[1], item[0])))


def _adds(collection: Collection, configured: IdentitySet | None) -> Counter[str]:
    """What adding each address would add to the report: every counted commit the configured
    addresses do not count yet, under its address as written and, when a `.mailmap` turns it
    into another one, under that one too. `IdentitySet.matches` checks both, so adding either
    one makes the report count it."""
    adds: Counter[str] = Counter()
    for commit in collection.commits:
        if configured is None or not configured.matches(commit):
            adds.update({commit.author_email_raw.casefold(), commit.author_email.casefold()})
    return adds


def _row(key: str, found: _Found, configured: IdentitySet | None, adds: int, marked: int) -> Row:
    commits = [commit for _, commit in found.counted]
    counted = sum(configured is not None and configured.matches(c) for c in commits)
    own = configured is not None and configured.matches_email(key)
    addable = not own and key != ""  # identity.emails cannot hold an empty address
    would_add = adds if addable else 0  # its own uncounted commits are part of `adds`
    every = found.every()
    mailmap = {
        (commit.author_email, repo.name)
        for repo, commit in every
        if commit.author_email.casefold() != key
    }
    per_repo = Counter(repo for repo, _ in every)
    return Row(
        address=_most_first(Counter(c.author_email_raw for _, c in every))[0][0],
        commits=len(commits),
        already_counted=counted,
        would_add=would_add,
        adds_through_mailmap=would_add - (len(commits) - counted) if addable else 0,
        not_pushed=len(found.apart),
        merges=len(found.merges),
        names=_most_first(Counter(c.author_name_raw for _, c in every)),
        mailmap=tuple(sorted(mailmap, key=lambda pair: (pair[1], pair[0]))),
        repositories=tuple(
            sorted(per_repo.items(), key=lambda item: (-item[1], item[0].name, str(item[0].path)))
        ),
        configured=own,
        user_email_in=marked,
    )


def rows(
    collection: Collection,
    configured: IdentitySet | None,
    user_email: Mapping[str, int] | None = None,
) -> list[Row]:
    """One row per author address as written (ignoring case) in `collection`: its counted
    commits, the ones kept apart as not pushed, and its merges, by address. `configured` is None
    when no address is configured yet: then nothing is counted. `user_email`: git's `user.email`
    → in how many repositories, which marks its row and never counts it."""
    marks = Counter({address.casefold(): n for address, n in (user_email or {}).items()})
    found: dict[str, _Found] = defaultdict(_Found)
    for rc in collection.repos:
        for commit in rc.commits:
            found[commit.author_email_raw.casefold()].counted.append((rc.repo, commit))
        for commit in rc.local_only:
            found[commit.author_email_raw.casefold()].apart.append((rc.repo, commit))
        for commit in rc.merges:
            found[commit.author_email_raw.casefold()].merges.setdefault(
                commit.sha, (rc.repo, commit)
            )
    adds = _adds(collection, configured)
    return [_row(key, found[key], configured, adds[key], marks[key]) for key in sorted(found)]
