"""sijl.authors: the listing `sijl identities` prints, as text and as JSON (decision D8 of #1).

Both come from one `Listing`, so the JSON holds the data the text shows. Sections never vanish
("none"); the order is fixed, so two runs print the same bytes; the text names at most three
repositories per row and says how many more, the JSON lists them all; names and addresses come
from repositories and may carry terminal controls, so they are printed harmlessly.
"""

from __future__ import annotations

import json
from pathlib import Path

from sijl.authors import Listing, listing, listing_json, render_listing
from sijl.identity import IdentitySet
from sijl.models import Skipped
from tests.gitfactory import COLLEAGUE, LOOKALIKE, ME, ME_ALT_NAME, ME_GITHUB, REVIEW_PERIOD, Who
from tests.test_authors import OLD_LAPTOP, collection, held, made

CONFIG = Path("~/.config/sijl/config.toml")
MINE = IdentitySet.from_emails([ME.email])


def history_of_alex() -> Listing:
    """D2's history in small: Alex's work address (configured), the old laptop's that `app`'s
    .mailmap maps onto it, a colleague and a look-alike."""
    return listing(
        collection(
            held("app", *made(ME, 5), *made(OLD_LAPTOP, 3, mapped_to=ME), *made(COLLEAGUE, 4)),
            held("api", *made(OLD_LAPTOP, 2), *made(LOOKALIKE, 4)),
        ),
        MINE,
        window=REVIEW_PERIOD,
    )


def section(text: str, title: str) -> list[str]:
    """The lines of one section: from its title to the next blank line."""
    lines = text.splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith(f"{title} ("))
    end = next((i for i in range(start, len(lines)) if not lines[i]), len(lines))
    return lines[start:end]


def test_the_sections_are_always_there_in_order_and_an_empty_one_says_none() -> None:
    text = render_listing(listing(collection(held("app", *made(COLLEAGUE, 2))), None,
                                  window=REVIEW_PERIOD), CONFIG)  # fmt: skip
    sections = ("Configured", "Probably yours", "Not counted", "Not scanned")
    titles = [line.split(" (")[0] for line in text.splitlines() if line.startswith(sections)]
    assert titles == list(sections)
    assert section(text, "Configured") == ["Configured (0)", "- none"]
    assert section(text, "Probably yours") == ["Probably yours (0)", "- none"]
    assert section(text, "Not scanned") == ["Not scanned (0)", "- none"]


def test_a_row_shows_its_split_count_names_mailmap_and_repositories() -> None:
    text = render_listing(history_of_alex(), CONFIG)
    assert section(text, "Configured")[1] == f"- {ME.email}: 5 commits, counted"
    assert section(render_listing(history_of_alex(), CONFIG), "Probably yours")[1:] == [
        f"- {OLD_LAPTOP.email}: 5 commits, adding it adds 2 (3 already counted through .mailmap)",
        f"    probably yours: .mailmap ties it to {ME.email} (in app 3)",
        f"    names: {OLD_LAPTOP.name} (5)",
        f"    .mailmap: {ME.email} in app",
        "    in app 3, api 2",
    ]


def test_the_order_is_fixed_configured_then_marked_rows_then_commits_then_address() -> None:
    configured = Who("Zed", "zed@mail.test")  # sorts last, fewest commits: first all the same
    found = listing(
        collection(held("app", *made(COLLEAGUE, 4), *made(LOOKALIKE, 4), *made(OLD_LAPTOP, 1),
                        *made(ME, 9), *made(configured, 1))),
        IdentitySet.from_emails([configured.email]),
        window=REVIEW_PERIOD,
        user_email={OLD_LAPTOP.email: 1},
    )  # fmt: skip
    assert [row.address for row in found.rows] == [
        configured.email,  # configured
        OLD_LAPTOP.email,  # marked: git's user.email
        ME.email,  # 9 commits
        LOOKALIKE.email,  # 4 commits; "alex.examplov@…" before "sam.colleague@…"
        COLLEAGUE.email,
    ]


def test_the_same_history_read_in_another_order_prints_the_same_bytes() -> None:
    """collect() hands repositories and commits over in its own order: the listing must not
    depend on it."""
    laptop = "alex@laptop.acme.test"  # written once with each of your two names: a tie
    app = [*made(ME, 2), *made(OLD_LAPTOP, 2, mapped_to=ME), *made(COLLEAGUE, 2),
           *made(ME_ALT_NAME, 1), *made(Who(ME_ALT_NAME.name, laptop), 1)]  # fmt: skip
    api = [*made(OLD_LAPTOP, 1), *made(COLLEAGUE, 1, email="Sam.Colleague@ACME.test"),
           *made(Who(ME.name, laptop), 1), *made(LOOKALIKE, 1)]  # fmt: skip
    forward = collection(held("app", *app), held("api", *api))
    backward = collection(held("api", *reversed(api)), held("app", *reversed(app)))
    found = [listing(c, MINE, window=REVIEW_PERIOD, user_email={ME.email: 2})
             for c in (forward, backward)]  # fmt: skip
    assert render_listing(found[0], CONFIG) == render_listing(found[1], CONFIG)
    assert listing_json(found[0]) == listing_json(found[1])
    tied = next(r for r in found[0].rows if r.address == laptop)
    assert [e.detail for e in tied.evidence] == [ME.name, ME_ALT_NAME.name]  # a tie: by name


def test_a_configured_address_without_commits_is_listed_so_a_typo_shows() -> None:
    typo = "alex.example@acme.tset"
    found = listing(collection(held("app", *made(ME, 1))), IdentitySet.from_emails([typo]),
                    window=REVIEW_PERIOD)  # fmt: skip
    assert section(render_listing(found, CONFIG), "Configured") == [
        "Configured (1)",
        f"- {typo}: no commits in this period",
    ]


def test_commits_without_an_address_are_listed_but_cannot_be_added() -> None:
    """git accepts `<>` as an author address; identity.emails cannot hold an empty one."""
    nobody = Who("build bot", "")
    found = listing(collection(held("app", *made(nobody, 2))), None, window=REVIEW_PERIOD)
    [row] = found.rows
    assert (row.commits, row.would_add) == (2, 0)
    first = section(render_listing(found, CONFIG), "Not counted")[1]
    assert first == "- (no address): 2 commits, cannot be added to identity.emails"


def test_the_user_email_mark_says_in_how_many_repositories() -> None:
    found = listing(collection(held("app", *made(ME, 2))), None, window=REVIEW_PERIOD,
                    user_email={ME.email: 2})  # fmt: skip
    text = render_listing(found, CONFIG)
    assert "    your git's user.email, in 2 repositories" in text.splitlines()
    assert json.loads(listing_json(found))["rows"][0]["marks"] == ["probably_yours", "user_email"]
    assert section(text, "Probably yours")[0] == "Probably yours (1)"


def test_a_user_email_without_commits_in_the_period_is_said() -> None:
    found = listing(collection(held("app", *made(COLLEAGUE, 2))), None, window=REVIEW_PERIOD,
                    user_email={ME.email: 1})  # fmt: skip
    text = render_listing(found, CONFIG)
    assert f"Your git's user.email, {ME.email}, has no commits in this period" in text


def test_the_text_names_three_repositories_and_says_how_many_more_the_json_lists_all() -> None:
    found = listing(
        collection(*(held(name, *made(COLLEAGUE, 1)) for name in ("a", "b", "c", "d", "e"))),
        None,
        window=REVIEW_PERIOD,
    )
    assert "    in a 1, b 1, c 1 and 2 more" in render_listing(found, CONFIG).splitlines()
    [row] = json.loads(listing_json(found))["rows"]
    assert [entry["name"] for entry in row["repositories"]] == ["a", "b", "c", "d", "e"]


def test_adding_through_mailmap_is_explained_in_the_text() -> None:
    found = listing(
        collection(held("app", *made(ME, 2), *made(OLD_LAPTOP, 3, mapped_to=ME))),
        None,
        window=REVIEW_PERIOD,
    )
    assert (
        f"- {ME.email}: 2 commits, adding it adds 5 (3 of them written as other addresses "
        "that .mailmap turns into this one)"
    ) in render_listing(found, CONFIG).splitlines()


def test_commits_not_pushed_and_merges_are_shown_apart_from_the_count() -> None:
    from tests.test_authors import merge_by

    unpushed = tuple(made(COLLEAGUE, 1))
    found = listing(
        collection(held("app", *made(COLLEAGUE, 2), local_only=unpushed,
                        merges=(merge_by(COLLEAGUE, "e" * 40),))),
        None,
        window=REVIEW_PERIOD,
    )  # fmt: skip
    first = section(render_listing(found, CONFIG), "Not counted")[1]
    assert first == (
        f"- {COLLEAGUE.email}: 2 commits, adding it adds 2 · also 1 not pushed yet and 1 merge, "
        "never in the total"
    )


def test_the_json_holds_the_same_data_with_a_schema_version() -> None:
    data = json.loads(listing_json(history_of_alex()))
    assert data["schema_version"] == 1
    assert data["configured"] == [ME.email]
    assert data["period"] == {
        "start": "2026-04-01",
        "end": "2026-06-30",
        "description": "1 April 2026 to 30 June 2026",
    }
    assert [row["address"] for row in data["rows"]] == [  # the text's order
        ME.email,  # configured
        OLD_LAPTOP.email,  # probably yours: .mailmap ties it to yours
        LOOKALIKE.email,  # 4 commits; "alex.examplov@…" before "sam.colleague@…"
        COLLEAGUE.email,
    ]
    old = next(row for row in data["rows"] if row["address"] == OLD_LAPTOP.email)
    assert old == {
        "address": OLD_LAPTOP.email,
        "status": "not_counted",  # a suggestion never changes the status
        "marks": ["probably_yours"],
        "user_email_repositories": 0,
        "commits": 5,
        "already_counted": 3,
        "would_add": 2,
        "adds_through_mailmap": 0,
        "not_pushed": 0,
        "merges": 0,
        "names": [{"name": OLD_LAPTOP.name, "count": 5}],
        "mailmap": [{"address": ME.email, "repository": "app"}],
        "repositories": [
            {"name": "app", "path": "/code/app", "count": 3},
            {"name": "api", "path": "/code/api", "count": 2},
        ],
        "evidence": [
            {
                "rule": "mailmap",
                "detail": "",
                "yours": ME.email,
                "repositories": [{"name": "app", "path": "/code/app", "count": 3}],
            }
        ],
        "not_you": None,
    }
    alike = next(row for row in data["rows"] if row["address"] == LOOKALIKE.email)
    assert (alike["marks"], alike["evidence"]) == (["not_you"], [])
    assert alike["not_you"] == {"name": LOOKALIKE.name, "like": ME.name}
    assert (data["repositories_read"], data["not_scanned"], data["user_email"]) == (2, [], [])
    assert data["your_names_left_out"] == 0


def test_a_hostile_name_is_printed_harmlessly_in_text_and_json() -> None:
    eve = Who("Eve\x1b]52;c;cHduZWQ=\x07\x1b[2J", "eve@mail.test")  # OSC 52 + clear screen
    found = listing(collection(held("app", *made(eve, 1))), None, window=REVIEW_PERIOD)
    text, data = render_listing(found, CONFIG), listing_json(found)
    assert "\x1b" not in text and "\x07" not in text
    assert "\x1b" not in data and "\x07" not in data
    assert json.loads(data)["rows"][0]["names"] == [{"name": eve.name, "count": 1}]  # exact


def test_not_scanned_lists_each_path_with_its_reason() -> None:
    reason = "history could not be read: git log (exit 128)"
    found = listing(collection(held("app", *made(ME, 1))), MINE, window=REVIEW_PERIOD,
                    not_scanned=(Skipped(Path("/code/broken"), reason),))  # fmt: skip
    text = render_listing(found, CONFIG)
    assert section(text, "Not scanned") == ["Not scanned (1)", f"- /code/broken — {reason}"]
    assert json.loads(listing_json(found))["not_scanned"] == [
        {"path": "/code/broken", "reason": reason}
    ]


def test_the_listing_ends_with_the_next_step_naming_the_config_file() -> None:
    nothing = listing(collection(held("app", *made(ME, 1))), None, window=REVIEW_PERIOD)
    last = render_listing(nothing, CONFIG).splitlines()[-1]
    assert last == (
        "No address is configured yet, so none of these commits is counted. "
        f"Add yours to identity.emails in {CONFIG}."
    )
    some = render_listing(history_of_alex(), CONFIG).splitlines()[-1]
    assert some == f"To count another address of yours, add it to identity.emails in {CONFIG}."


def test_each_suggestion_shows_its_evidence_and_a_look_alike_says_not_you() -> None:
    laptop = Who(ME_ALT_NAME.name, "alex@laptop.acme.test")  # your second display name
    found = listing(
        collection(held("app", *made(ME, 3), *made(ME_ALT_NAME, 1), *made(laptop, 2),
                        *made(LOOKALIKE, 4), *made(COLLEAGUE, 1))),
        MINE,
        window=REVIEW_PERIOD,
    )  # fmt: skip
    text = render_listing(found, CONFIG)
    assert section(text, "Probably yours")[1:3] == [
        f"- {laptop.email}: 2 commits, adding it adds 2",
        f'    probably yours: written as "{ME_ALT_NAME.name}", as {ME.email} is (in app 2)',
    ]
    assert section(text, "Not counted")[1:3] == [
        f"- {LOOKALIKE.email}: 4 commits, adding it adds 4",
        f'    not you: only its name, "{LOOKALIKE.name}", is like yours ("{ME.name}"); '
        "never suggested",
    ]
    assert "Probably yours is a suggestion: none of it is counted until you add it." in text


def test_the_evidence_of_a_squash_and_of_a_login_reads_as_one_line_each() -> None:
    from sijl.models import Reach
    from tests.test_suggest import branch_commit, squash_of

    older = Who("alexgh", "alexgh@users.noreply.github.com")
    mine = branch_commit(ME, "Fix a typo", "1" * 40)
    squash = squash_of(ME_GITHUB, "Fix a typo")
    found = listing(
        collection(held("app", mine, squash, *made(older, 1), github_commits=(squash,),
                        reach={mine.sha: Reach.PUSHED})),
        IdentitySet.from_emails([ME.email, "40400001+alexgh@users.noreply.github.com"]),
        window=REVIEW_PERIOD,
    )  # fmt: skip
    lines = section(render_listing(found, CONFIG), "Probably yours")
    assert f"    probably yours: the same login, alexgh, as {ME_GITHUB.email}" in lines
    configured = section(render_listing(found, CONFIG), "Configured")
    assert f"- {ME_GITHUB.email}: 1 commit, counted" in configured  # yours: no suggestion

    history = collection(
        held("app", mine, squash, github_commits=(squash,), reach={mine.sha: Reach.PUSHED})
    )
    found = listing(history, MINE, window=REVIEW_PERIOD)
    lines = section(render_listing(found, CONFIG), "Probably yours")
    assert (
        "    probably yours: it authored 1 GitHub squash merge of your commits (in app 1)" in lines
    )


def test_a_renamed_account_is_tied_by_its_number_and_the_line_says_so() -> None:
    renamed = Who("alexold", "40400001+alexold@users.noreply.github.com")
    found = listing(
        collection(held("app", *made(ME_GITHUB, 1), *made(renamed, 1))),
        IdentitySet.from_emails([ME_GITHUB.email]),
        window=REVIEW_PERIOD,
    )
    lines = section(render_listing(found, CONFIG), "Probably yours")
    assert f"    probably yours: the same account number as {ME_GITHUB.email}" in lines


def test_the_listing_says_how_many_of_your_names_were_not_compared_for_look_alikes() -> None:
    from sijl.suggest import YOUR_NAMES_COMPARED

    many = [c for i in range(YOUR_NAMES_COMPARED + 2)
            for c in made(Who(f"Alex Forged {chr(97 + i)}{chr(97 + i)}", ME.email), 1)]  # fmt: skip
    found = listing(collection(held("app", *made(ME, 5), *many)), MINE, window=REVIEW_PERIOD)
    assert found.your_names_left_out == 3
    assert (
        f"Not you was looked for among your {YOUR_NAMES_COMPARED} most used names only: "
        "3 more were left out."
    ) in render_listing(found, CONFIG)
    assert json.loads(listing_json(found))["your_names_left_out"] == 3
    assert "most used names only" not in render_listing(history_of_alex(), CONFIG)
