"""`sijl identities`' suggestions on real histories, and the promise that matters most: a name
never makes anyone's commits count (decisions D5 and D6 of issue #1).

A look-alike is shown as "not you" and a person with your very name is only suggested: neither is
ever matched. That is proven through `report` itself, so a later change that made name matching
"helpful" would fail here, whatever the listing shows.
"""

from __future__ import annotations

from pathlib import Path

from sijl.git import GitRunner
from sijl.identity import IdentitySet
from sijl.report import build_listing
from sijl.suggest import NAME, SQUASH
from tests.gitfactory import COLLEAGUE, LOOKALIKE, ME, ME_GITHUB, REVIEW_PERIOD, Who
from tests.test_authors_counting import report_total
from tests.test_deliveries import at, started
from tests.test_squash import branch, remote

TWIN = Who(ME.name, "alex@elsewhere.test")  # the very same name, another person's address


def listed(path: Path, configured: list[str]) -> dict[str, object]:
    found = build_listing(
        roots=[],
        paths=[path],
        configured=IdentitySet.from_emails(configured),
        window=REVIEW_PERIOD,
        git=GitRunner(),
    )
    return {row.address: row for row in found.rows}


def test_a_look_alike_and_a_twin_are_never_matched_proven_through_the_report(make_repo, tmp_path):
    repo = started(make_repo)
    for day in (4, 5, 6):
        repo.commit(f"feat: mine {day}", at=at(day))
    for day, who in ((7, LOOKALIKE), (8, LOOKALIKE), (9, TWIN)):
        repo.commit(f"feat: theirs {day}", at=at(day), who=who)
    rows = listed(repo.path, [ME.email])
    alike, twin = rows[LOOKALIKE.email], rows[TWIN.email]
    assert alike.look_alike is not None and not alike.probably_yours
    assert [e.rule for e in twin.evidence] == [NAME] and twin.probably_yours
    for row in (alike, twin):
        assert (row.configured, row.already_counted) == (False, 0)
    assert report_total(tmp_path, [ME.email]) == 3  # yours only: never a name


def test_the_author_of_your_github_squash_merges_is_suggested(make_repo, tmp_path):
    """Alex commits locally as the work address; GitHub authored the squash with Alex's noreply
    address. The squash pairs with Alex's branch commits (tree, then the listed subject)."""
    repo = started(make_repo)
    branch(repo, "fix/typo", 4, 5)
    repo.github_squash("fix/typo", number=12, title="Fix a typo", at=at(7))
    repo.publish(remote(repo, tmp_path), "--all")
    row = listed(repo.path, [ME.email])[ME_GITHUB.email]
    [evidence] = row.evidence
    assert (evidence.rule, [(r.name, n) for r, n in evidence.repositories]) == (
        SQUASH,
        [("app", 1)],
    )
    assert row.probably_yours and row.already_counted == 0


def test_a_colleagues_squash_of_their_own_branch_is_no_evidence(make_repo, tmp_path):
    repo = started(make_repo)
    branch(repo, "feat/sams", 4, 5, who=COLLEAGUE)
    repo.github_squash("feat/sams", number=13, title="Sam's work", at=at(7), who=COLLEAGUE)
    repo.publish(remote(repo, tmp_path), "--all")
    assert listed(repo.path, [ME.email])[COLLEAGUE.email].evidence == ()
