"""Which author addresses are probably yours, and which only have a name like yours: the
suggestions of `sijl identities` (decisions D4 to D6 of #1).

Pure: it reads a collection counted for every author (`report.counted()` with `EVERYONE`) and
never git, so every rule is testable with `raw_commit()`.

**Your addresses** are the configured ones and git's `user.email` (D3: a fact about your own
setup). Every rule starts from them, and only one step: an address suggested is never used to
suggest another, so one wrong suggestion cannot pull in a colleague's other addresses.

**Probably yours**, each rule one line of evidence in the listing:

- `user_email`: git's `user.email` in some repository, not configured;
- `mailmap`: a repository's `.mailmap` turns the address into one of yours, or one of yours into
  it;
- `noreply_login`: a GitHub or GitLab noreply address of the same account as a noreply address
  of yours, on the same host: the same account number when both have one, else the same login.
  The login comes from nowhere else (D4): a remote URL's owner can be an organisation or a
  colleague, and Sijl asks no server;
- `squash`: the address authored GitHub squash merges, in the period, of your commits only (D6):
  every commit its message lists pairs by subject with a commit of yours, or, when it lists
  none, its tree pairs with a branch tip whose whole branch is yours, or its title with a
  subject, in the clones holding the squash, with the signals `squash.py` uses; and nothing it
  names is someone else's, in any clone, in any squash the address authored;
- `name`: the address is written with a name that one of your addresses is written with,
  compared as the redactor compares names (`redact.name_key()`), and of two words at least: a
  one-word name such as "alex" names half an office.

**Not you**: an address with none of that evidence, written with a name within two letters of
one of yours ("Alex Examplov" and "Alex Example"). It is shown so the user sees why it is not
suggested; it is never suggested. Only your YOUR_NAMES_COMPARED most used names are compared, so
a history that writes thousands of names with your address costs no more; `Found.names_left_out`
counts the rest, and the listing says so.

Nothing here changes what is counted. Only the configured addresses are, matched by exact address
(identity.py); a suggestion is only a line of text until the user adds the address.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import NamedTuple

from sijl.collect import Collection
from sijl.deliveries import parse_squash
from sijl.identity import IdentitySet
from sijl.models import RawCommit, Reach, Repo
from sijl.normalize import normalise_subject
from sijl.redact import name_key
from sijl.squash import message_names

# The rules, strongest first: the order a row's evidence is listed in.
USER_EMAIL, MAILMAP, NOREPLY_LOGIN, SQUASH, NAME = (
    "user_email", "mailmap", "noreply_login", "squash", "name",
)  # fmt: skip
_ORDER = {rule: i for i, rule in enumerate((USER_EMAIL, MAILMAP, NOREPLY_LOGIN, SQUASH, NAME))}

LOOK_ALIKE_LETTERS = 2  # a name this many letters from one of yours, or fewer, is "like" it
YOUR_NAMES_COMPARED = 10  # your most used names a look-alike is looked for against
_LONGEST_NAME = 100  # longer "names" are never compared letter by letter: no name is that long
_WORD = re.compile(r"\w+")
_GITHUB_NOREPLY = "users.noreply.github.com"
_NOREPLY = "users.noreply."  # GitLab: <id>-<login>@users.noreply.<host>


@dataclass(frozen=True)
class Evidence:
    """Why an address is probably yours: one line of the listing."""

    rule: str
    detail: str  # the name (NAME) or the login (NOREPLY_LOGIN) it rests on; "" otherwise
    yours: str  # the address of yours it ties to; "" for USER_EMAIL and SQUASH
    repositories: tuple[tuple[Repo, int], ...] = ()  # where: commits, or squash merges (SQUASH)


@dataclass(frozen=True)
class LookAlike:
    """An address that only has a name like yours: not you, as far as anything shows."""

    name: str  # as written with the address
    like: str  # the name of yours it is like, as written


@dataclass
class Found:
    """By address as matched (casefolded): the evidence for each address probably yours, and
    the look-alikes."""

    evidence: dict[str, tuple[Evidence, ...]] = field(default_factory=dict)
    look_alikes: dict[str, LookAlike] = field(default_factory=dict)
    names_left_out: int = 0  # your names beyond YOUR_NAMES_COMPARED: no look-alike sought


def _commits(collection: Collection) -> Iterable[tuple[Repo, RawCommit]]:
    """Every commit the listing shows, once (a merge in two clones is one merge): counted, not
    pushed yet, merges, in the first repository holding it."""
    seen: set[str] = set()
    for rc in collection.repos:
        for commit in (*rc.commits, *rc.local_only, *rc.merges):
            if commit.sha not in seen:
                seen.add(commit.sha)
                yield rc.repo, commit


def _written(commit: RawCommit) -> str:
    return commit.author_email_raw.casefold()


def _is_yours(commit: RawCommit, yours: frozenset[str]) -> bool:
    """As `IdentitySet.matches`: the address as written, or after `.mailmap`."""
    return _written(commit) in yours or commit.author_email.casefold() in yours


class Login(NamedTuple):
    """The account a noreply address names."""

    host: str
    name: str  # the login, which the account can change and someone else can take later
    number: str  # the account's number, which never changes; "" in GitHub's older form


def _digits(text: str) -> bool:
    return text.isascii() and text.isdigit()


def login(address: str) -> Login | None:
    """The account of a GitHub or GitLab noreply address, else None:
    `40400001+alexgh@users.noreply.github.com` is (github.com, alexgh, 40400001), GitHub's older
    `alexgh@users.noreply.github.com` has no number, `123-alexgh@users.noreply.gitlab.com` is
    (gitlab.com, alexgh, 123)."""
    local, _, domain = address.casefold().rpartition("@")
    if domain == _GITHUB_NOREPLY:
        number, plus, name = local.partition("+")
        if not plus:
            number, name = "", local
        elif not _digits(number):
            return None
        return Login("github.com", name, number) if name else None
    if domain.startswith(_NOREPLY) and domain != _NOREPLY:
        number, dash, name = local.partition("-")
        if dash and _digits(number) and name:
            return Login(domain.removeprefix(_NOREPLY), name, number)
    return None


def same_account(theirs: Login, mine: Login) -> str | None:
    """None when the two are not one account; else the login the evidence names, or "" when
    only the account number ties them (a renamed account). Both numbers known: the number
    decides, as a login can be given up and taken by someone else; otherwise the login."""
    if theirs.host != mine.host:
        return None
    if theirs.number and mine.number:
        if theirs.number != mine.number:
            return None
        return theirs.name if theirs.name == mine.name else ""
    return theirs.name if theirs.name == mine.name else None


def _named(name: str, keys: dict[str, str]) -> str:
    """`name_key(name)`, computed once per spelling: a history repeats its names."""
    if name not in keys:
        keys[name] = name_key(name)
    return keys[name]


def _evidence_name(key: str) -> bool:
    """A name that can be evidence: two words at least, and short enough to be a name."""
    return len(key) <= _LONGEST_NAME and len(_WORD.findall(key)) >= 2


def within_two_letters(a: str, b: str) -> bool:
    """At most two letters inserted, deleted or replaced between `a` and `b`: a Levenshtein
    distance of LOOK_ALIKE_LETTERS (2) or less, decided exactly in a few comparisons of whole
    strings, however long or alike the names (a hostile history can make every name a hundred
    letters, alike until the last). The letters both start and end with change nothing, so they
    are cut off; what is left starts with an edit, made one of three ways, and then must be the
    same or one edit apart, which can only be at its end (`_one_apart()`)."""
    if abs(len(a) - len(b)) > LOOK_ALIKE_LETTERS or max(len(a), len(b)) > _LONGEST_NAME:
        return False
    start = _shared(a, b)
    a, b = a[start:], b[start:]
    end = _shared(a[::-1], b[::-1])
    a, b = a[: len(a) - end], b[: len(b) - end]
    return a == b or any(_one_apart(x, y) for x, y in ((a[1:], b[1:]), (a[1:], b), (a, b[1:])))


def _one_apart(a: str, b: str) -> bool:
    """The same, or one edit apart, for two strings whose last letters differ (or one is empty):
    the edit can then only be at the end."""
    return a == b or a[:-1] == b[:-1] or a[:-1] == b or a == b[:-1]


def _shared(a: str, b: str) -> int:
    """How many first letters `a` and `b` share, found by halving: a few slice comparisons."""
    low, high = 0, min(len(a), len(b))
    while low < high:
        middle = (low + high + 1) // 2
        if a[:middle] == b[:middle]:
            low = middle
        else:
            high = middle - 1
    return low


class _Branches:
    """One clone's commits on no mainline (`Reach` below MAINLINE, the lookback's too), grouped
    the ways a squash names them, each with the earliest instant it was written: by subject;
    by subject with its own `* ` items (a one-commit pull request copies them); and by a tip's
    tree, whose whole branch is yours, or holds someone else's commit. A squash then asks
    "paired before it?" and "paired with someone else's before it?" in a look-up each, however
    many commits share a subject."""

    def __init__(self) -> None:
        self.subject: dict[str, datetime] = {}
        self.subject_not_yours: dict[str, datetime] = {}
        self.message: dict[tuple[str, frozenset[str]], datetime] = {}
        self.tree: dict[str, datetime] = {}
        self.tree_not_yours: dict[str, datetime] = {}


def _earliest(table: dict, key: object, when: datetime) -> None:
    if key not in table or when < table[key]:
        table[key] = when


def _before(tables: Iterable[dict], key: object, when: datetime) -> bool:
    return any(key in table and table[key] <= when for table in tables)


def _items(commit: RawCommit, title: str) -> frozenset[str]:
    """The `* ` items a message lists beside its title (`squash.message_names()`)."""
    return frozenset(message_names(commit, title).keys() - {normalise_subject(title)})


def _branch_is_yours(
    tips: Iterable[str],
    branch: Mapping[str, RawCommit],
    through: Mapping[str, tuple[str, ...]],
    mainline: frozenset[str],
    yours: frozenset[str],
) -> dict[str, bool | None]:
    """SHA → that commit and every commit below it down to the mainline are yours (True), one
    is someone else's (False), or one was never read (None: not known, so neither). Walked
    through merges (a sync merge inside a branch) as `squash.py` walks below a tree-linked tip;
    a branch ends only at a commit read on a mainline. Each commit is walked once for every tip,
    without recursion: a branch can be any length."""
    known: dict[str, bool | None] = {}
    for tip in tips:
        stack, started = [(tip, False)], set()
        while stack:
            sha, below_done = stack.pop()
            if sha in known:
                continue
            commit = branch.get(sha)
            if commit is None and sha in mainline:
                known[sha] = True  # the branch ends here
                continue
            if commit is None and sha not in through:
                known[sha] = None  # never read: older than the lookback, a copy, a shallow end
                continue
            parents = commit.parents if commit is not None else through[sha]
            if below_done:
                below = [known.get(p) for p in parents]
                if (commit is not None and not _is_yours(commit, yours)) or False in below:
                    known[sha] = False
                else:
                    known[sha] = None if None in below else True
            elif sha not in started:
                started.add(sha)
                stack.append((sha, True))
                stack.extend((p, False) for p in parents if p not in known)
    return known


def _squashed(collection: Collection, yours: frozenset[str]) -> dict[str, Counter[Repo]]:
    """By address: the GitHub squash merges in the period it authored of your commits only,
    each squash once, in the first repository holding it (D6). A squash is paired, in the clones
    holding it, with the commits on no mainline written no later than it:

    - when its message lists `* ` items (GitHub lists the pull request's commits): every item,
      by subject, or its title together with exactly these items (a one-commit pull request:
      GitHub copies the commit's own message);
    - when it lists none: a branch tip with its tree, whose whole branch below is yours, or its
      title, by subject.

    Anything it names that is someone else's, in any clone, is evidence against the address:
    an address with one such squash gets no squash evidence at all. So a colleague's pull
    request opened from your branch, whose own commit GitHub deleted with the branch, is no
    evidence for the colleague's address. A title shared by chance with no items listed is:
    a known gap, named in the user docs."""
    branches: list[_Branches] = []
    branch: dict[str, RawCommit] = {}
    through: dict[str, tuple[str, ...]] = {}
    mainline: set[str] = set()
    period: set[str] = set()
    tips: dict[str, list[tuple[int, RawCommit]]] = defaultdict(list)
    for index, rc in enumerate(collection.repos):
        held = _Branches()
        branches.append(held)
        period.update(c.sha for c in rc.commits)
        for line in rc.mainlines:
            mainline.update((line.base, *(m.sha for m in line.merges)))
        for commit in (*rc.commits, *rc.local_only, *rc.lookback, *rc.merges):
            if commit.is_merge:
                through[commit.sha] = commit.parents
            elif rc.reach.get(commit.sha, Reach.MAINLINE) < Reach.MAINLINE:
                branch[commit.sha] = commit
                name = normalise_subject(commit.subject)
                _earliest(held.subject, name, commit.author_date)
                _earliest(held.message, (name, _items(commit, commit.subject)), commit.author_date)
                if not _is_yours(commit, yours):
                    _earliest(held.subject_not_yours, name, commit.author_date)
                tips[commit.tree].append((index, commit))
            else:
                mainline.add(commit.sha)
    squashes: dict[str, tuple[RawCommit, str, list[int]]] = {}
    for index, rc in enumerate(collection.repos):
        for commit in rc.github_commits:
            request = parse_squash(commit)
            if request is None or _is_yours(commit, yours):
                continue  # a web edit, or a squash already counted as yours
            squashes.setdefault(commit.sha, (commit, request.title, []))[2].append(index)
    trees = {commit.tree for commit, _, _ in squashes.values()}
    paired_tips = [(i, c) for tree in sorted(trees) for i, c in tips.get(tree, ())]
    whose = _branch_is_yours(
        (c.sha for _, c in paired_tips), branch, through, frozenset(mainline - branch.keys()), yours
    )
    for index, commit in paired_tips:
        if whose[commit.sha] is True:
            _earliest(branches[index].tree, commit.tree, commit.author_date)
        elif whose[commit.sha] is False:
            _earliest(branches[index].tree_not_yours, commit.tree, commit.author_date)

    found: dict[str, Counter[Repo]] = defaultdict(Counter)
    against: set[str] = set()
    for squash, title, clones in squashes.values():
        held = [branches[i] for i in clones]
        when = squash.author_date
        headline, items = normalise_subject(title), _items(squash, title)
        if _before((b.tree_not_yours for b in branches), squash.tree, when) or any(
            _before((b.subject_not_yours for b in branches), name, when)
            for name in (headline, *items)
        ):
            against.add(_written(squash))
            continue
        subjects = [b.subject for b in held]
        if items:
            paired = all(_before(subjects, name, when) for name in items) or _before(
                (b.message for b in held), (headline, items), when
            )
        else:
            paired = _before((b.tree for b in held), squash.tree, when) or _before(
                subjects, headline, when
            )
        if paired and squash.sha in period:
            found[_written(squash)][collection.repos[clones[0]].repo] += 1
    return {address: n for address, n in found.items() if address not in against}


def _in_repos(counts: Counter[Repo]) -> tuple[tuple[Repo, int], ...]:
    """Most first, then by name and path: the same order on every run."""
    return tuple(
        sorted(counts.items(), key=lambda item: (-item[1], item[0].name, str(item[0].path)))
    )


def suggest(
    collection: Collection, configured: IdentitySet | None, user_email: Mapping[str, int]
) -> Found:
    """The evidence for each address probably yours, and the look-alikes (see the module's
    docstring). `user_email`: git's `user.email` → in how many repositories."""
    configured_emails = configured.emails if configured else frozenset()
    marked = {address.casefold() for address in user_email if address}
    yours = frozenset(configured_emails | marked)
    found = Found()
    if not yours:
        return found  # nothing to start from: every row is someone's, as far as Sijl can tell
    keys: dict[str, str] = {}
    your_names: dict[str, Counter[str]] = defaultdict(Counter)  # name key → your addresses
    your_spellings: dict[str, Counter[str]] = defaultdict(Counter)  # name key → as written
    names_of: dict[str, Counter[tuple[str, Repo]]] = defaultdict(Counter)  # others' names
    tied: dict[tuple[str, str, str, str], Counter[Repo]] = defaultdict(Counter)
    written: set[str] = set()  # every address as written: one row each
    for repo, commit in _commits(collection):
        address, mapped = _written(commit), commit.author_email.casefold()
        if not address:
            continue  # the "(no address)" row: nothing can be added for it
        written.add(address)
        if address in yours:
            key = _named(commit.author_name_raw, keys)
            if _evidence_name(key):
                your_names[key][address] += 1
                your_spellings[key][commit.author_name_raw] += 1
        else:
            names_of[address][(commit.author_name_raw, repo)] += 1
        if mapped and address != mapped and (address in yours) != (mapped in yours):
            other, own = (mapped, address) if address in yours else (address, mapped)
            tied[(other, MAILMAP, "", own)][repo] += 1
    for address, squashes in _squashed(collection, yours).items():
        tied[(address, SQUASH, "", "")] = squashes
    for address in marked - configured_emails:
        tied[(address, USER_EMAIL, "", "")] = Counter()
    your_logins = sorted((account, a) for a in yours if (account := login(a)))
    for address, names in names_of.items():
        if noreply := login(address):
            for account, own in your_logins:
                detail = same_account(noreply, account)
                if detail is not None:
                    tied[(address, NOREPLY_LOGIN, detail, own)] = Counter()
                    break
        by_key: dict[str, Counter[str]] = defaultdict(Counter)
        where: dict[str, Counter[Repo]] = defaultdict(Counter)
        for (name, repo), n in names.items():
            key = _named(name, keys)
            by_key[key][name] += n
            where[key][repo] += n
        for key in by_key.keys() & your_names.keys():
            tied[(address, NAME, _most(by_key[key]), _most(your_names[key]))] = where[key]
    evidence: dict[str, list[Evidence]] = defaultdict(list)
    for (address, rule, detail, own), counts in tied.items():
        if address in written:  # an address with no commit of its own has no row
            evidence[address].append(Evidence(rule, detail, own, _in_repos(counts)))
    found.evidence = {
        address: tuple(sorted(lines, key=lambda e: (_ORDER[e.rule], e.detail, e.yours)))
        for address, lines in sorted(evidence.items())
    }
    by_use = sorted(your_spellings, key=lambda key: (-your_spellings[key].total(), key))
    compared = [(key, _most(your_spellings[key])) for key in by_use[:YOUR_NAMES_COMPARED]]
    found.names_left_out = len(by_use) - len(compared)
    like: dict[str, str | None] = {}
    for address in sorted(names_of.keys() - found.evidence.keys()):
        alike = _look_alike(names_of[address], keys, compared, like)
        if alike:
            found.look_alikes[address] = alike
    return found


def _most(counts: Counter[str]) -> str:
    """The most frequent, then the first alphabetically: the same on every run."""
    return min(counts.items(), key=lambda item: (-item[1], item[0]))[0]


def _look_alike(
    names: Counter[tuple[str, Repo]],
    keys: dict[str, str],
    compared: list[tuple[str, str]],
    like: dict[str, str | None],
) -> LookAlike | None:
    """An address's first name (most used first) within two letters of one of your names
    compared: (name key, as you write it most), your most used first. `like` keeps each name
    key's answer: a name written with thousands of addresses is compared once."""
    used: Counter[str] = Counter()
    for (name, _), n in names.items():
        used[name] += n
    for name, _ in sorted(used.items(), key=lambda item: (-item[1], item[0])):
        key = _named(name, keys)
        if key not in like:
            like[key] = (
                next(
                    (s for yours, s in compared if key != yours and within_two_letters(key, yours)),
                    None,
                )
                if _evidence_name(key)
                else None
            )
        spelling = like[key]
        if spelling is not None:
            return LookAlike(name, spelling)
    return None
