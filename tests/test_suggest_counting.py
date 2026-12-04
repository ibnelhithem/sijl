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
SAMS_GITHUB = Who(COLLEAGUE.name, "40400002+samc@users.noreply.github.com")  # Sam's on GitHub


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


def test_a_colleagues_request_opened_from_your_branch_is_no_evidence(make_repo, tmp_path):
    """Sam opens a pull request from Alex's branch, so its title is Alex's commit's subject,
    pushes a commit of Sam's own, and squash-merges it; GitHub deletes the branch, so only
    Alex's branch is left. The title pairs, the other listed commit does not: Sam is not Alex."""
    repo = started(make_repo)
    branch(repo, "alex/parser", 4)
    repo.branch("feat/parser", "alex/parser")
    repo.switch("feat/parser")
    repo.commit("fix parser tests", at=at(5), who=COLLEAGUE, files={"tests.txt": "y\n"})
    repo.switch("main")
    repo.github_squash("feat/parser", number=20, title="feat: alex/parser 4", at=at(7),
                       who=SAMS_GITHUB)  # fmt: skip
    repo.git("branch", "-D", "feat/parser")
    repo.publish(remote(repo, tmp_path), "main")
    assert listed(repo.path, [ME.email])[SAMS_GITHUB.email].evidence == ()


def test_a_colleagues_commit_below_your_tip_but_never_read_is_not_taken_for_yours(
    make_repo, tmp_path
):
    """Sam's commit at the start of the branch was written long before the period (a rebase keeps
    its author date), so it is not read; Alex's fix is on top. The branch is not known to be all
    Alex's, so Sam's squash of it is no evidence."""
    repo = started(make_repo)
    repo.branch("feat/login", "main")
    repo.switch("feat/login")
    repo.commit("feat: login", at="2025-11-03T10:00:00+01:00", who=COLLEAGUE,
                committed_at=at(3), files={"login.txt": "x\n"})  # fmt: skip
    repo.commit("fix lint", at=at(5), files={"lint.txt": "y\n"})
    repo.switch("main")
    repo.github_squash("feat/login", number=21, title="Login", at=at(7), who=SAMS_GITHUB,
                       body="")  # GitHub set to the pull request's title alone  # fmt: skip
    repo.publish(remote(repo, tmp_path), "--all")
    assert listed(repo.path, [ME.email])[SAMS_GITHUB.email].evidence == ()
