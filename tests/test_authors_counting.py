"""`sijl identities` counts each address the way `sijl report` would (decision D1 of issue #1).

The same rules, from the same code: the period by author day, no merge commits, once across
clones and copies, commits only on this machine kept apart in a repository with a remote. The
promise those rules buy: add an address to identity.emails and the report's total grows by
exactly the listing's "adding it adds". The tests below check the promise against the report
itself, at the Python level (`build_report().total`), never by reading its Markdown. GitHub
squash merges are kept out: linking them is D1's one documented exception.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from sijl.authors import Row, rows
from sijl.discover import discover
from sijl.git import GitRunner
from sijl.identity import EVERYONE, IdentitySet
from sijl.report import build_report, counted
from sijl.window import Window
from tests.gitfactory import COLLEAGUE, LOOKALIKE, ME, REVIEW_PERIOD, RepoBuilder, Who

OLD_LAPTOP = Who("alex", "alex@old-laptop.acme.test")  # an old git config of Alex's
MAILMAP = f"{ME.name} <{ME.email}> <{OLD_LAPTOP.email}>\n"  # old laptop → the work address


def listed(
    root: Path, configured: list[str], *, window: Window = REVIEW_PERIOD, **options: object
) -> dict[str, Row]:
    """What `sijl identities` lists for the repositories under `root`, by address."""
    git = GitRunner()
    collection = counted(discover([root], [], git).repos, EVERYONE, window, git, **options)
    chosen = IdentitySet.from_emails(configured) if configured else None
    return {row.address: row for row in rows(collection, chosen)}


def report_total(
    root: Path, emails: list[str], *, window: Window = REVIEW_PERIOD, **options: object
) -> int:
    """The report's total for `emails`; 0 for none (the report refuses to start without one)."""
    if not emails:
        return 0
    report = build_report(
        roots=[root],
        paths=[],
        identities=IdentitySet.from_emails(emails),
        window=window,
        git=GitRunner(),
        generated_on=window.end,
        **options,
    )
    return report.total


def assert_adding_each_address_grows_the_report_by_what_it_says(
    root: Path, configured: list[str], **options: object
) -> None:
    """For every row not configured yet: report(configured + it) minus report(configured) is its
    "adding it adds" — the promise, row by row, with the same scan options on both sides."""
    before = report_total(root, configured, **options)
    for address, row in listed(root, configured, **options).items():
        if not row.configured:
            grown = report_total(root, [*configured, address], **options) - before
            assert grown == row.would_add, (address, grown, row.would_add)


def test_a_merge_commit_is_never_counted_as_a_commit_but_shown_apart(make_repo, tmp_path):
    repo = make_repo("app")
    repo.commit("feat: base", at="2026-05-04T10:00:00+02:00")
    repo.branch("feature/x")
    repo.switch("feature/x")
    repo.commit("feat: on the branch", at="2026-05-05T10:00:00+02:00", who=COLLEAGUE)
    repo.switch("main")
    repo.merge(
        "feature/x", message_text="Merge branch 'feature/x'\n", at="2026-05-06T10:00:00+02:00"
    )
    mine = listed(tmp_path, [])[ME.email]
    assert (mine.commits, mine.merges) == (1, 1)


def test_a_commit_in_two_clones_is_counted_once(make_repo, tmp_path):
    original = make_repo("app")
    original.commit("feat: shared", at="2026-05-04T10:00:00+02:00")
    original.clone(tmp_path / "app-copy")
    assert listed(tmp_path, [])[ME.email].commits == 1


def test_a_commit_not_pushed_yet_is_shown_apart_not_counted(tmp_path):
    repo = RepoBuilder(tmp_path / "code" / "app")
    repo.commit("feat: pushed", at="2026-05-04T10:00:00+02:00")
    repo.publish(tmp_path / "remotes" / "app.git", "main")  # outside the folder listed
    repo.commit("feat: only on this laptop", at="2026-05-05T10:00:00+02:00")
    mine = listed(tmp_path / "code", [])[ME.email]
    assert (mine.commits, mine.not_pushed) == (1, 1)


def test_the_author_date_decides_even_after_a_rebase(make_repo, tmp_path):
    repo = make_repo("app")
    repo.commit("feat: written in June, rebased in July", at="2026-06-20T10:00:00+02:00",
                committed_at="2026-07-15T09:00:00+02:00")  # fmt: skip
    repo.commit("fix: written in March, rebased in April", at="2026-03-20T10:00:00+01:00",
                committed_at="2026-04-10T09:00:00+02:00")  # fmt: skip
    assert listed(tmp_path, [])[ME.email].commits == 1


def test_a_commit_in_the_lookback_before_the_period_is_not_counted(make_repo, tmp_path):
    repo = make_repo("app")
    repo.commit("chore: in February, read only for linking", at="2026-02-10T10:00:00+01:00")
    repo.commit("feat: in May", at="2026-05-04T10:00:00+02:00")
    assert listed(tmp_path, [])[ME.email].commits == 1


def test_a_cherry_picked_copy_is_counted_once(make_repo, tmp_path):
    repo = make_repo("app")
    repo.commit("chore: base", at="2026-05-01T10:00:00+02:00", who=COLLEAGUE)
    repo.branch("release")
    first = repo.commit("feat: once", at="2026-05-04T10:00:00+02:00")
    repo.switch("release")
    repo.cherry_pick(first, at="2026-05-06T10:00:00+02:00")  # a second SHA, the same work
    assert listed(tmp_path, [])[ME.email].commits == 1


def test_a_detached_worktree_counts_only_with_include_worktrees(make_repo, tmp_path):
    repo = make_repo("app")
    repo.commit("feat: on main", at="2026-05-04T10:00:00+02:00")
    scratch = repo.add_worktree(tmp_path / "scratch")
    scratch.commit("feat: an experiment", at="2026-05-05T10:00:00+02:00")
    assert listed(tmp_path, [])[ME.email].commits == 1
    assert listed(tmp_path, [], include_worktrees=True)[ME.email].commits == 2


def old_laptop_history(root: Path) -> None:
    """Alex's work address, an old laptop's address that `app`'s .mailmap maps onto it (`api` has
    no .mailmap), a colleague, and a look-alike."""
    app = RepoBuilder(root / "app")
    for day in (4, 5, 6, 7):
        app.commit(f"feat: work {day}", at=f"2026-05-0{day}T10:00:00+02:00")
    for day in (11, 12, 13):
        app.commit(f"fix: laptop {day}", at=f"2026-05-{day}T10:00:00+02:00", who=OLD_LAPTOP)
    app.commit("docs: theirs", at="2026-05-14T10:00:00+02:00", who=COLLEAGUE)
    (app.path / ".mailmap").write_text(MAILMAP)  # read from the working tree, never committed
    api = RepoBuilder(root / "api")
    for day in (18, 19):
        api.commit(f"fix: laptop {day}", at=f"2026-05-{day}T10:00:00+02:00", who=OLD_LAPTOP)
    api.commit("feat: a look-alike's", at="2026-05-20T10:00:00+02:00", who=LOOKALIKE)


def test_adding_the_old_address_grows_the_report_by_what_the_listing_says(tmp_path):
    """The key test (the issue's criterion "a test runs both commands")."""
    old_laptop_history(tmp_path)
    old = listed(tmp_path, [ME.email])[OLD_LAPTOP.email]
    assert (old.commits, old.already_counted, old.would_add) == (5, 3, 2)
    grown = report_total(tmp_path, [ME.email, OLD_LAPTOP.email]) - report_total(
        tmp_path, [ME.email]
    )
    assert grown == old.would_add == 2


def test_adding_an_address_a_mailmap_maps_others_onto_also_adds_their_commits(tmp_path):
    """`.mailmap` maps the old laptop onto the work address: adding the work address makes the
    report count the old laptop's mapped commits too, so its "adding it adds" includes them."""
    old_laptop_history(tmp_path)
    work = listed(tmp_path, [COLLEAGUE.email])[ME.email]
    assert (work.commits, work.already_counted, work.would_add) == (4, 0, 4 + 3)
    grown = report_total(tmp_path, [COLLEAGUE.email, ME.email]) - report_total(
        tmp_path, [COLLEAGUE.email]
    )
    assert grown == work.would_add


def test_every_listed_address_keeps_the_promise(tmp_path):
    old_laptop_history(tmp_path)
    assert_adding_each_address_grows_the_report_by_what_it_says(tmp_path, [ME.email])
    assert_adding_each_address_grows_the_report_by_what_it_says(tmp_path, [COLLEAGUE.email])


@pytest.mark.parametrize(
    "options",
    [{}, {"include_worktrees": True}, {"dedupe": "patch-id"},
     {"include_worktrees": True, "dedupe": "patch-id"}],
)  # fmt: skip
def test_the_promise_holds_with_the_scan_options(tmp_path, options):
    """Worktrees and patch-id change what both commands count, the same way on both sides."""
    old_laptop_history(tmp_path)
    app = RepoBuilder(tmp_path / "app")
    app.branch("release")
    first = app.commit("feat: picked", at="2026-05-21T10:00:00+02:00", who=OLD_LAPTOP)
    app.switch("release")
    app.cherry_pick(first, at="2026-05-22T10:00:00+02:00")  # one change, two SHAs
    scratch = app.add_worktree(tmp_path / "scratch")
    scratch.commit("feat: an experiment", at="2026-05-23T10:00:00+02:00", who=OLD_LAPTOP)
    for configured in ([], [ME.email], [COLLEAGUE.email], [OLD_LAPTOP.email]):
        assert_adding_each_address_grows_the_report_by_what_it_says(tmp_path, configured, **options)
