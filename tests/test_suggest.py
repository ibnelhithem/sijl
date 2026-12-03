"""sijl.suggest: which addresses are probably yours, and which only have a name like yours
(decisions D4 to D6 of issue #1).

Pure rules over commits counted for every author: each case is built with `raw_commit()` and the
fictional people of `tests/gitfactory.py`. Every rule starts from your addresses (the configured
ones and git's `user.email`), one step only; a suggestion or a look-alike never changes what is
counted (that is proven through `report` in tests/test_suggest_counting.py).
"""

from __future__ import annotations

import random

from sijl.identity import IdentitySet
from sijl.models import RawCommit, Reach
from sijl.suggest import (
    LOOK_ALIKE_LETTERS,
    MAILMAP,
    NAME,
    NOREPLY_LOGIN,
    SQUASH,
    USER_EMAIL,
    YOUR_NAMES_COMPARED,
    Found,
    suggest,
    within_two_letters,
)
from tests.gitfactory import (
    COLLEAGUE,
    GITHUB_WEB,
    LOOKALIKE,
    ME,
    ME_ALT_NAME,
    ME_GITHUB,
    Who,
    raw_commit,
)
from tests.scaling import growth_problem
from tests.test_authors import OLD_LAPTOP, collection, held, made

MINE = IdentitySet.from_emails([ME.email])
TWIN = Who("Alex Example", "alex@elsewhere.test")  # the very same name, another address
SAMS_GITHUB = Who(COLLEAGUE.name, "40400002+samc@users.noreply.github.com")  # Sam's on GitHub


def rules(found: Found, address: str) -> list[str]:
    return [e.rule for e in found.evidence.get(address.casefold(), ())]


def test_gits_user_email_is_probably_yours_and_a_configured_one_is_not_suggested_again() -> None:
    history = collection(held("app", *made(ME, 2), *made(COLLEAGUE, 2)))
    found = suggest(history, None, {ME.email: 2})
    assert rules(found, ME.email) == [USER_EMAIL]
    assert rules(found, COLLEAGUE.email) == []
    assert suggest(history, MINE, {ME.email: 2}).evidence == {}  # counted already: no suggestion


def test_a_mailmap_that_ties_an_address_to_yours_is_evidence_both_ways() -> None:
    work = Who("Alex Work", "alex@work.test")  # .mailmap turns your configured address into it
    history = collection(
        held("app", *made(OLD_LAPTOP, 3, mapped_to=ME), *made(ME, 2, mapped_to=work)),
        held("api", *made(work, 1)),
    )
    found = suggest(history, MINE, {})
    [old] = found.evidence[OLD_LAPTOP.email]
    assert (old.rule, old.yours, [(r.name, n) for r, n in old.repositories]) == (
        MAILMAP, ME.email, [("app", 3)],
    )  # fmt: skip
    [other] = found.evidence[work.email]
    assert (other.rule, other.yours) == (MAILMAP, ME.email)


def test_a_noreply_address_with_the_login_of_a_noreply_address_of_yours_is_suggested() -> None:
    """D4: the login comes only from an address of yours. GitHub's older form has no number."""
    older = Who("alexgh", "alexgh@users.noreply.github.com")
    gitlab = Who("alexgh", "123-alexgh@users.noreply.gitlab.com")  # another host: another account
    sams = Who("samc", "40400002+samc@users.noreply.github.com")
    history = collection(held("app", *(c for who in (ME_GITHUB, older, gitlab, sams)
                                         for c in made(who, 1))))  # fmt: skip
    found = suggest(history, IdentitySet.from_emails([ME_GITHUB.email]), {})
    [login] = found.evidence[older.email]
    assert (login.rule, login.detail, login.yours) == (NOREPLY_LOGIN, "alexgh", ME_GITHUB.email)
    assert rules(found, gitlab.email) == [] and rules(found, sams.email) == []


def test_the_account_number_decides_when_both_noreply_addresses_have_one() -> None:
    """A renamed account keeps its number: the same account. A login given up and taken by
    someone else gets a new number: another account."""
    renamed = Who("alexold", "40400001+alexold@users.noreply.github.com")
    reused = Who("alexgh", "50500001+alexgh@users.noreply.github.com")
    gitlab_mine = Who("alexgl", "123-alexgl@users.noreply.gitlab.example.test")
    gitlab_renamed = Who("alexgl2", "123-alexgl2@users.noreply.gitlab.example.test")
    people = (ME_GITHUB, renamed, reused, gitlab_mine, gitlab_renamed)
    history = collection(held("app", *(c for who in people for c in made(who, 1))))
    found = suggest(history, IdentitySet.from_emails([ME_GITHUB.email, gitlab_mine.email]), {})
    [by_number] = found.evidence[renamed.email]
    assert (by_number.rule, by_number.detail, by_number.yours) == (
        NOREPLY_LOGIN, "", ME_GITHUB.email,
    )  # fmt: skip
    assert rules(found, reused.email) == []
    [gitlab] = found.evidence[gitlab_renamed.email]
    assert (gitlab.rule, gitlab.yours) == (NOREPLY_LOGIN, gitlab_mine.email)


def test_a_second_display_name_of_yours_suggests_the_other_address_written_with_it() -> None:
    """You commit as "Alex Example" and as "Alex-Example-ACME"; the old laptop wrote the second."""
    laptop = Who(ME_ALT_NAME.name, OLD_LAPTOP.email)
    history = collection(held("app", *made(ME, 3), *made(ME_ALT_NAME, 1), *made(laptop, 2)))
    found = suggest(history, MINE, {})
    [name] = found.evidence[laptop.email]
    assert (name.rule, name.detail, name.yours) == (NAME, ME_ALT_NAME.name, ME.email)
    assert [(r.name, n) for r, n in name.repositories] == [("app", 2)]


def test_a_name_is_compared_folded_and_a_one_word_name_is_never_evidence() -> None:
    shouted = Who("ALEX  EXÄMPLE", "alex@shouting.test")  # case, accents and blanks folded
    short = Who("alex", "alex@one-word.test")
    history = collection(held("app", *made(ME, 2), *made(Who("alex", ME.email), 1),
                              *made(shouted, 1), *made(short, 1)))  # fmt: skip
    found = suggest(history, MINE, {})
    assert rules(found, shouted.email) == [NAME]
    assert rules(found, short.email) == []  # "alex" names half the office


def squash_of(who: Who, title: str, *, sha: str = "5" * 40, at: str = "2026-05-07T10:00:00+02:00",
              tree: str = "t" * 40, items: tuple[str, ...] = ()) -> RawCommit:  # fmt: skip
    """GitHub's squash merge: one parent, committed by GitHub at the author's instant."""
    subject = f"{title} (#12)"
    body = subject + "\n\n" + "\n".join(f"* {item}" for item in items) + "\n"
    return raw_commit(who=who, at=at, sha=sha, tree=tree, subject=subject, body=body,
                      committer_name=GITHUB_WEB.name, committer_email=GITHUB_WEB.email)  # fmt: skip


def branch_commit(who: Who, subject: str, sha: str, *, at: str = "2026-05-04T10:00:00+02:00",
                  tree: str = "b" * 40) -> RawCommit:  # fmt: skip
    return raw_commit(who=who, at=at, sha=sha, subject=subject, tree=tree)


def test_the_author_of_github_squash_merges_of_your_commits_is_suggested() -> None:
    """D6: paired by tree or by subject, in the same repository, as the report pairs them."""
    by_tree = branch_commit(ME, "feat: one", "1" * 40, tree="t" * 40)
    by_subject = branch_commit(ME, "Fix a typo", "2" * 40)
    squashes = (
        squash_of(ME_GITHUB, "Add one"),
        squash_of(ME_GITHUB, "Fix a typo", sha="6" * 40, tree="u" * 40),
    )
    reach = {by_tree.sha: Reach.PUSHED, by_subject.sha: Reach.LOCAL}
    history = collection(held("app", by_tree, by_subject, *squashes, github_commits=squashes,
                              reach=reach))  # fmt: skip
    [squash] = suggest(history, MINE, {}).evidence[ME_GITHUB.email]
    assert (squash.rule, [(r.name, n) for r, n in squash.repositories]) == (SQUASH, [("app", 2)])


def test_a_squash_is_no_evidence_when_a_commit_it_pairs_with_is_someone_elses() -> None:
    """Sam's pull request, with a commit of yours pushed to its branch: Sam is not you."""
    yours = branch_commit(ME, "feat: help", "1" * 40, tree="t" * 40)
    sams = branch_commit(COLLEAGUE, "feat: the feature", "2" * 40)
    squash = squash_of(COLLEAGUE, "The feature", items=("feat: the feature", "feat: help"))
    history = collection(held("app", yours, sams, squash, github_commits=(squash,),
                              reach={yours.sha: Reach.PUSHED, sams.sha: Reach.PUSHED}))  # fmt: skip
    assert rules(suggest(history, MINE, {}), COLLEAGUE.email) == []


def test_a_squash_never_pairs_with_a_commit_on_the_mainline_or_written_after_it() -> None:
    on_main = branch_commit(ME, "Fix a typo", "1" * 40)
    later = branch_commit(ME, "Fix a typo", "2" * 40, at="2026-05-09T10:00:00+02:00")
    squash = squash_of(ME_GITHUB, "Fix a typo")
    reach = {on_main.sha: Reach.MAINLINE, later.sha: Reach.PUSHED}
    history = collection(held("app", on_main, later, squash, github_commits=(squash,),
                              reach=reach))  # fmt: skip
    assert rules(suggest(history, MINE, {}), ME_GITHUB.email) == []


def test_a_squash_naming_commits_that_are_not_here_is_no_evidence() -> None:
    """Sam's pull request listed two commits; GitHub deleted Sam's branch, so neither is here.
    A commit of yours that only shares one listed subject proves nothing about Sam's address."""
    unrelated = branch_commit(ME, "address review comments", "1" * 40)
    squash = squash_of(SAMS_GITHUB, "Login", items=("feat: login", "address review comments"))
    history = collection(held("app", unrelated, squash, github_commits=(squash,),
                              reach={unrelated.sha: Reach.PUSHED}))  # fmt: skip
    assert rules(suggest(history, MINE, {}), SAMS_GITHUB.email) == []


def test_a_squash_whose_title_pairs_is_evidence_whatever_bullets_its_message_holds() -> None:
    """A one-commit pull request: GitHub copies the commit's message, bullets and all, and the
    title is the commit's subject. The bullets are not commits; the title pairs."""
    body = "Fix a typo\n\n* in the README\n* in the guide\n"
    mine = raw_commit(who=ME, sha="1" * 40, subject="Fix a typo", body=body)
    squash = squash_of(ME_GITHUB, "Fix a typo", items=("in the README", "in the guide"))
    history = collection(held("app", mine, squash, github_commits=(squash,),
                              reach={mine.sha: Reach.PUSHED}))  # fmt: skip
    assert rules(suggest(history, MINE, {}), ME_GITHUB.email) == [SQUASH]


def test_below_a_tip_paired_by_tree_every_commit_on_the_branch_must_be_yours() -> None:
    """Sam's commit, then your fix on top, squashed with the pull request's title alone: the
    tree pairs with your tip, and below it is Sam's commit. Your two commits are yours."""
    sams = branch_commit(COLLEAGUE, "feat: login", "1" * 40)
    tip = raw_commit(who=ME, sha="2" * 40, parents=(sams.sha,), tree="t" * 40, subject="fix lint")
    squash = squash_of(SAMS_GITHUB, "Login")  # its tree is "t" * 40
    reach = {sams.sha: Reach.PUSHED, tip.sha: Reach.PUSHED}
    history = collection(held("app", sams, tip, squash, github_commits=(squash,), reach=reach))
    assert rules(suggest(history, MINE, {}), SAMS_GITHUB.email) == []

    first = branch_commit(ME, "feat: login", "1" * 40)
    tip = raw_commit(who=ME, sha="2" * 40, parents=(first.sha,), tree="t" * 40, subject="fix lint")
    squash = squash_of(ME_GITHUB, "Login")
    reach = {first.sha: Reach.PUSHED, tip.sha: Reach.PUSHED}
    history = collection(held("app", first, tip, squash, github_commits=(squash,), reach=reach))
    assert rules(suggest(history, MINE, {}), ME_GITHUB.email) == [SQUASH]


def test_a_squash_in_two_clones_is_one_squash_merge() -> None:
    mine = branch_commit(ME, "Fix a typo", "1" * 40)
    squash = squash_of(ME_GITHUB, "Fix a typo")
    reach = {mine.sha: Reach.PUSHED}
    history = collection(
        held("app", squash, lookback=(mine,), github_commits=(squash,), reach=reach),
        held("app-copy", lookback=(mine,), github_commits=(squash,), reach=reach),
    )
    [evidence] = suggest(history, MINE, {}).evidence[ME_GITHUB.email]
    assert [(r.name, n) for r, n in evidence.repositories] == [("app", 1)]


def test_squash_pairing_grows_linearly_with_squashes_and_commits_sharing_one_subject() -> None:
    """A hostile history: thousands of squash-like commits naming one subject, and as many
    commits with it. Each squash costs the names it lists, not the commits that share them."""

    def make(n: int):
        commits = [branch_commit(ME, "Fix a typo", f"{i:040x}") for i in range(n)]
        squashes = tuple(
            squash_of(SAMS_GITHUB, "Fix a typo", sha=f"{n + i:040x}") for i in range(n)
        )
        reach = {c.sha: Reach.PUSHED for c in commits}
        return collection(held("app", *commits, *squashes, github_commits=squashes, reach=reach))

    assert growth_problem(lambda h: suggest(h, MINE, {}), make, (500, 1000, 2000, 4000)) == ""


def test_a_suggestion_is_one_step_never_a_chain() -> None:
    """The old laptop is suggested by your name; its other name does not reach Sam's address."""
    laptop = [
        *made(Who(ME.name, OLD_LAPTOP.email), 1),
        *made(Who("Sam Colleague", OLD_LAPTOP.email), 1),
    ]
    history = collection(held("app", *made(ME, 1), *laptop, *made(COLLEAGUE, 2)))
    found = suggest(history, MINE, {})
    assert rules(found, OLD_LAPTOP.email) == [NAME]
    assert rules(found, COLLEAGUE.email) == []


def test_a_look_alike_is_not_you_and_the_very_same_name_is_a_suggestion() -> None:
    history = collection(held("app", *made(ME, 2), *made(LOOKALIKE, 2), *made(TWIN, 1),
                              *made(COLLEAGUE, 1)))  # fmt: skip
    found = suggest(history, MINE, {})
    assert found.look_alikes[LOOKALIKE.email].name == LOOKALIKE.name
    assert found.look_alikes[LOOKALIKE.email].like == ME.name
    assert rules(found, LOOKALIKE.email) == []  # never suggested
    assert rules(found, TWIN.email) == [NAME] and TWIN.email not in found.look_alikes
    assert COLLEAGUE.email not in found.look_alikes


def test_with_no_address_of_yours_nothing_is_suggested_and_nobody_looks_alike() -> None:
    history = collection(held("app", *made(ME, 2), *made(LOOKALIKE, 2), *made(TWIN, 1)))
    found = suggest(history, None, {})
    assert (found.evidence, found.look_alikes) == ({}, {})


def test_a_name_longer_than_any_name_is_never_a_look_alike() -> None:
    giant = Who("A" * 200_000 + " Example", "giant@mail.test")
    history = collection(held("app", *made(ME, 1), *made(giant, 1)))
    assert suggest(history, MINE, {}).look_alikes == {}


def test_the_commits_with_no_address_are_never_suggested_nor_a_look_alike() -> None:
    nobody = [*made(Who(ME.name, ""), 1), *made(Who(LOOKALIKE.name, ""), 1)]
    found = suggest(collection(held("app", *made(ME, 2), *nobody)), MINE, {})
    assert "" not in found.evidence and "" not in found.look_alikes


def _letters(i: int, alphabet: str) -> str:
    out = ""
    for _ in range(4):
        i, digit = divmod(i, len(alphabet))
        out += alphabet[digit]
    return out


def test_look_alikes_compare_your_most_used_names_only_and_say_how_many_were_left_out() -> None:
    """A hostile history can write thousands of names with your address. Only your most used
    names are compared, so the cost grows with the other names alone; the rest is counted."""
    forged = [c for i in range(YOUR_NAMES_COMPARED + 2)
              for c in made(Who(f"Alex Forged {_letters(i, 'abcdef')}", ME.email), 1)]  # fmt: skip
    found = suggest(collection(held("app", *made(ME, 5), *forged, *made(LOOKALIKE, 1))), MINE, {})
    assert found.names_left_out == 3
    assert found.look_alikes[LOOKALIKE.email].like == ME.name  # your real name: the most used

    def make(n: int):
        yours = [c for i in range(n) for c in made(Who(f"Alex Exa {_letters(i, 'abcdefgh')}",
                                                       ME.email), 1)]  # fmt: skip
        others = [c for i in range(n) for c in made(Who(f"Sam Colle {_letters(i, 'stuvwxyz')}",
                                                        f"o{i}@mail.test"), 1)]  # fmt: skip
        return collection(held("app", *yours, *others))

    assert growth_problem(lambda h: suggest(h, MINE, {}), make, (250, 500, 1000, 2000)) == ""


def _distance(a: str, b: str) -> int:
    """The plain Levenshtein distance, every cell: what `within_two_letters` must agree with."""
    previous = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        current = [i]
        for j, y in enumerate(b, 1):
            current.append(min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (x != y)))
        previous = current
    return previous[-1]


def test_within_two_letters_agrees_with_the_full_distance() -> None:
    rng = random.Random(7)
    for _ in range(3000):
        a = "".join(rng.choice("abc") for _ in range(rng.randint(0, 9)))
        b = "".join(rng.choice("abc") for _ in range(rng.randint(0, 9)))
        assert within_two_letters(a, b) == (_distance(a, b) <= LOOK_ALIKE_LETTERS), (a, b)
    long = "x" * 99
    assert within_two_letters(long + "a", long + "b")  # the full length, one letter apart
    assert not within_two_letters("abc" + long[3:] + "x", "xyz" + long[3:] + "x")
