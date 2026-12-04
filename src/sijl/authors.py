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

`listing()` adds what suggest.py finds (the evidence that an address is probably yours, or that
it only has a name like yours) and puts the rows in the order the user reads them (configured
first, then probably yours, then the rest; inside each: the rows git's `user.email` marks, by
commits, by address). Both outputs come from it: the JSON
(`listing_data()`) and the text (`render_listing()`), so the text never shows a number the JSON
lacks. Every line of text goes through `printable()` and the JSON through `json_text()`: names
and addresses come from repositories and may carry terminal controls.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path

from sijl.collect import Collection
from sijl.identity import IdentitySet
from sijl.models import RawCommit, Repo, Skipped
from sijl.suggest import (
    MAILMAP,
    NAME,
    NOREPLY_LOGIN,
    SQUASH,
    YOUR_NAMES_COMPARED,
    Evidence,
    LookAlike,
    suggest,
)
from sijl.text import json_text, printable
from sijl.window import COUNTING_RULE, Window

SCHEMA_VERSION = 1  # of the JSON: a renamed, removed or re-meant field raises it, a new one not
SHOWN_REPOSITORIES = 3  # per row in the text; the JSON lists them all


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
    evidence: tuple[Evidence, ...] = ()  # why it is probably yours (suggest.py): never counted
    look_alike: LookAlike | None = None  # only a name like yours: "not you", never suggested

    @property
    def probably_yours(self) -> bool:
        return bool(self.evidence) and not self.configured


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


@dataclass(frozen=True)
class Listing:
    """Everything `sijl identities` prints, in the order it prints it."""

    window: Window
    configured: tuple[str, ...]  # identity.emails as matched (casefolded), sorted
    rows: tuple[Row, ...]  # configured, probably yours, the rest; inside: marked, commits, address
    user_email: tuple[tuple[str, int], ...]  # git's user.email: (address, repositories), sorted
    repos_read: int
    not_scanned: tuple[Skipped, ...]
    your_names_left_out: int = 0  # suggest.py: your names no look-alike was sought against
    repos: tuple[Repo, ...] = ()  # the repositories read: `--add` never writes into one


def _reading_order(row: Row) -> tuple[bool, bool, bool, int, str]:
    return (
        not row.configured,
        not row.probably_yours,
        not row.user_email_in,
        -row.commits,
        row.address.casefold(),
    )


def listing(
    collection: Collection,
    configured: IdentitySet | None,
    *,
    window: Window,
    user_email: Mapping[str, int] | None = None,
    not_scanned: Sequence[Skipped] = (),
) -> Listing:
    """The listing of `collection` (counted for every author, `report.counted()`), with what
    suggest.py finds on each row and the rows in reading order: two runs over the same history
    give the same listing."""
    marks = Counter({address.casefold(): n for address, n in (user_email or {}).items()})
    hints = suggest(collection, configured, marks)
    found = [
        replace(
            r,
            evidence=hints.evidence.get(r.address.casefold(), ()),
            look_alike=hints.look_alikes.get(r.address.casefold()),
        )
        for r in rows(collection, configured, marks)
    ]
    return Listing(
        window=window,
        configured=tuple(sorted(configured.emails)) if configured else (),
        rows=tuple(sorted(found, key=_reading_order)),
        user_email=tuple(sorted(marks.items())),
        repos_read=len(collection.repos),
        not_scanned=tuple(not_scanned),
        your_names_left_out=hints.names_left_out,
        repos=tuple(rc.repo for rc in collection.repos),
    )


def listing_data(found: Listing) -> dict[str, object]:
    """What `sijl identities --json` prints: the data of the text, nothing more or less, apart
    from the next-step sentence (JSON is data). The counts of `names` and `repositories` are of
    every commit found with the address, merges and commits not pushed yet included: they say
    where it is used; `commits` is what the report counts. `evidence` and `not_you` are what
    suggest.py found; neither changes `status`: only the configured addresses are counted."""

    def where(found: tuple[tuple[Repo, int], ...]) -> list[dict[str, object]]:
        return [{"name": repo.name, "path": str(repo.path), "count": n} for repo, n in found]

    def row(r: Row) -> dict[str, object]:
        marks = ["user_email"] if r.user_email_in else []
        marks += ["probably_yours"] if r.probably_yours else []
        marks += ["not_you"] if r.look_alike else []
        alike = r.look_alike
        return {
            "address": r.address,
            "status": "configured" if r.configured else "not_counted",
            "marks": sorted(marks),
            "user_email_repositories": r.user_email_in,
            "commits": r.commits,
            "already_counted": r.already_counted,
            "would_add": r.would_add,
            "adds_through_mailmap": r.adds_through_mailmap,
            "not_pushed": r.not_pushed,
            "merges": r.merges,
            "names": [{"name": name, "count": n} for name, n in r.names],
            "mailmap": [{"address": a, "repository": repo} for a, repo in r.mailmap],
            "repositories": where(r.repositories),
            "evidence": [
                {"rule": e.rule, "detail": e.detail, "yours": e.yours,
                 "repositories": where(e.repositories)}
                for e in (r.evidence if r.probably_yours else ())
            ],
            "not_you": {"name": alike.name, "like": alike.like} if alike else None,
        }  # fmt: skip

    return {
        "schema_version": SCHEMA_VERSION,
        "period": {
            "start": found.window.start.isoformat(),
            "end": found.window.end.isoformat(),
            "description": found.window.describe(),
        },
        "configured": list(found.configured),
        "rows": [row(r) for r in found.rows],
        "user_email": [{"address": a, "repositories": n} for a, n in found.user_email],
        "repositories_read": found.repos_read,
        "not_scanned": [{"path": str(s.path), "reason": s.reason} for s in found.not_scanned],
        "your_names_left_out": found.your_names_left_out,
    }


def listing_json(found: Listing) -> str:
    """Exact values (a name round-trips), with terminal controls escaped (`text.json_text()`)."""
    return json_text(listing_data(found))


def _count(n: int, noun: str, plural: str = "") -> str:
    return f"{n:,} {noun if n == 1 else plural or noun + 's'}"


def _first_line(r: Row) -> str:
    """'- sam@example.test: 61 commits, adding it adds 61', with what the count leaves out."""
    if r.configured:
        line = f"- {r.address}: {_count(r.commits, 'commit')}, counted"
    elif not r.address:  # git accepts `<>`; identity.emails cannot hold it
        line = f"- (no address): {_count(r.commits, 'commit')}, cannot be added to identity.emails"
        if r.already_counted:
            line += f" ({r.already_counted:,} already counted through .mailmap)"
    else:
        line = f"- {r.address}: {_count(r.commits, 'commit')}, adding it adds {r.would_add:,}"
        if r.already_counted:
            line += f" ({r.already_counted:,} already counted through .mailmap)"
        if r.adds_through_mailmap:
            line += (
                f" ({r.adds_through_mailmap:,} of them written as other addresses "
                "that .mailmap turns into this one)"
            )
    apart = [_count(r.not_pushed, "not pushed yet", "not pushed yet")] if r.not_pushed else []
    apart += [_count(r.merges, "merge")] if r.merges else []
    if apart:
        line += f" · also {' and '.join(apart)}, never in the total"
    return line


def _in(found: tuple[tuple[Repo, int], ...]) -> str:
    """'app 3, api 2 and 4 more': at most SHOWN_REPOSITORIES named, as in a row."""
    shown = ", ".join(f"{repo.name} {n:,}" for repo, n in found[:SHOWN_REPOSITORIES])
    more = len(found) - SHOWN_REPOSITORIES
    return shown + (f" and {more:,} more" if more > 0 else "")


def _reason(e: Evidence) -> str:
    """One line of evidence, after 'probably yours: '. USER_EMAIL has its own line (the mark)."""
    if e.rule == MAILMAP:
        reason = f".mailmap ties it to {e.yours}"
    elif e.rule == NOREPLY_LOGIN and e.detail:
        reason = f"the same login, {e.detail}, as {e.yours}"
    elif e.rule == NOREPLY_LOGIN:  # a renamed account: only its number is the same
        reason = f"the same account number as {e.yours}"
    elif e.rule == SQUASH:
        merges = _count(sum(n for _, n in e.repositories), "GitHub squash merge")
        reason = f"it authored {merges} of your commits"
    elif e.rule == NAME:
        reason = f'written as "{e.detail}", as {e.yours} is'
    else:
        return ""
    return reason + (f" (in {_in(e.repositories)})" if e.repositories else "")


def _row_lines(r: Row) -> list[str]:
    lines = [_first_line(r)]
    if r.user_email_in:
        where = _count(r.user_email_in, "repository", "repositories")
        lines.append(f"    your git's user.email, in {where}")
    if r.probably_yours:
        lines += [f"    probably yours: {_reason(e)}" for e in r.evidence if _reason(e)]
    if r.look_alike:
        lines.append(
            f'    not you: only its name, "{r.look_alike.name}", is like yours '
            f'("{r.look_alike.like}"); never suggested'
        )
    lines.append("    names: " + ", ".join(f"{name} ({n:,})" for name, n in r.names))
    if r.mailmap:
        lines.append("    .mailmap: " + ", ".join(f"{a} in {repo}" for a, repo in r.mailmap))
    lines.append(f"    in {_in(r.repositories)}")
    return lines


def render_listing(found: Listing, config_path: Path) -> str:
    """The plain-text listing: the period, then Configured, Probably yours, Not counted and Not
    scanned, always there (an empty one says "none"), then the next step, naming `config_path`."""
    out = [
        f"Period: {found.window.describe()} ({COUNTING_RULE}) · "
        f"{_count(found.repos_read, 'repository', 'repositories')} read"
    ]
    listed = {r.address.casefold() for r in found.rows}
    configured = [line for r in found.rows if r.configured for line in _row_lines(r)]
    unused = [a for a in found.configured if a not in listed]  # a typo shows here
    configured += [f"- {address}: no commits in this period" for address in unused]
    probably = [r for r in found.rows if r.probably_yours]
    others = [r for r in found.rows if not r.configured and not r.probably_yours]
    out += ["", f"Configured ({sum(r.configured for r in found.rows) + len(unused)})"]
    out += configured or ["- none"]
    out += ["", f"Probably yours ({len(probably)})"]
    out += [line for r in probably for line in _row_lines(r)] or ["- none"]
    out += ["", f"Not counted ({len(others)})"]
    out += [line for r in others for line in _row_lines(r)] or ["- none"]
    out += ["", f"Not scanned ({len(found.not_scanned)})"]
    out += [f"- {s.path} — {s.reason}" for s in found.not_scanned] or ["- none"]
    out.append("")
    for address, _ in found.user_email:
        if address not in listed:
            out.append(
                f"Your git's user.email, {address}, has no commits in this period: "
                "check the folders and the period."
            )
    if not found.rows:
        out.append("No commits in this period.")
    if probably:
        out.append("Probably yours is a suggestion: none of it is counted until you add it.")
    if found.your_names_left_out:
        out.append(
            f"Not you was looked for among your {YOUR_NAMES_COMPARED} most used names only: "
            f"{found.your_names_left_out:,} more were left out."
        )
    if found.configured:
        out.append(
            f"To count another address of yours, add it to identity.emails in {config_path}."
        )
    else:
        out.append(
            "No address is configured yet, so none of these commits is counted. "
            f"Add yours to identity.emails in {config_path}."
        )
    return "\n".join(printable(line) for line in out) + "\n"
