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
from tests.gitfactory import COLLEAGUE, LOOKALIKE, ME, REVIEW_PERIOD, Who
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
    sections = ("Configured", "Not counted", "Not scanned")
    titles = [line.split(" (")[0] for line in text.splitlines() if line.startswith(sections)]
    assert titles == list(sections)
    assert section(text, "Configured") == ["Configured (0)", "- none"]
    assert section(text, "Not scanned") == ["Not scanned (0)", "- none"]


def test_a_row_shows_its_split_count_names_mailmap_and_repositories() -> None:
    text = render_listing(history_of_alex(), CONFIG)
    assert section(text, "Configured")[1] == f"- {ME.email}: 5 commits, counted"
    [old] = [i for i, line in enumerate(section(text, "Not counted")) if OLD_LAPTOP.email in line]
    lines = section(text, "Not counted")[old : old + 4]
    assert lines[0] == (
        f"- {OLD_LAPTOP.email}: 5 commits, adding it adds 2 (3 already counted through .mailmap)"
    )
    assert lines[1] == f"    names: {OLD_LAPTOP.name} (5)"
    assert lines[2] == f"    .mailmap: {ME.email} in app"
    assert lines[3] == "    in app 3, api 2"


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
    app = [*made(ME, 2), *made(OLD_LAPTOP, 2, mapped_to=ME), *made(COLLEAGUE, 2)]
    api = [*made(OLD_LAPTOP, 1), *made(COLLEAGUE, 1, email="Sam.Colleague@ACME.test")]
    forward = collection(held("app", *app), held("api", *api))
    backward = collection(held("api", *reversed(api)), held("app", *reversed(app)))
    texts = [
        render_listing(listing(c, MINE, window=REVIEW_PERIOD, user_email={ME.email: 2}), CONFIG)
        for c in (forward, backward)
    ]
    assert texts[0] == texts[1]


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
    assert json.loads(listing_json(found))["rows"][0]["marks"] == ["user_email"]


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
        OLD_LAPTOP.email,  # 5 commits
        LOOKALIKE.email,  # 4 commits; "alex.examplov@…" before "sam.colleague@…"
        COLLEAGUE.email,
    ]
    old = next(row for row in data["rows"] if row["address"] == OLD_LAPTOP.email)
    assert old == {
        "address": OLD_LAPTOP.email,
        "status": "not_counted",
        "marks": [],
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
    }
    assert (data["repositories_read"], data["not_scanned"], data["user_email"]) == (2, [], [])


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
