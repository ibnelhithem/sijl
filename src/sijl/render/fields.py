"""The fields a report template can read: the public interface of `--template` (issue #7,
ADR 0007).

`FIELDS` names every one by its path (`repositories[].rows[].sha`: `[]` is each item of a
list), with its kind (an id; `page()` words it) and the Sijl version that added it. `CHANGED`
names every path renamed or removed since, with its replacement ("" when removed) and the
`CONTEXT_VERSION` that changed it. Templates read the number as `{{ context_version }}`, and
it follows the rule of `sijl identities --json`'s `schema_version` (ADR 0005, D8): a new field
keeps it; a field renamed, removed or changed in kind raises it, only in a major release, with
a CHANGELOG line. A change of kind keeps the name, so it has no `CHANGED` entry.

The registry is kept true by tests (`tests/test_template_fields.py`): a full report's context
must hold exactly these paths, and a full and an empty one only values of these kinds; a path
that leaves the committed snapshot (`tests/golden/template_fields.txt`) needs a raised
`CONTEXT_VERSION` and a `CHANGED` entry naming a field that exists, a changed kind a raised
`CONTEXT_VERSION`; a new field's version is a release still to come; `docs/template-fields.md`
is `page()` word for word; every `CHANGED` path is in the CHANGELOG. `label()` gives each
`View` its path, so a missing field's message can find it in `CHANGED`.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping

from sijl.render.safety import Markdown, Text, View, fields, set_path

CONTEXT_VERSION = 1

# The kinds: stable ids, which the snapshot holds; WORDS is how the docs say them.
TEXT, MARKDOWN, NUMBER, YES_NO, LIST, GROUP = "text", "markdown", "number", "bool", "list", "group"
OR_NONE = "|none"  # a kind's id + OR_NONE: some reports have nothing there
WORDS = {
    TEXT: "text from your repositories",
    MARKDOWN: "text Sijl wrote",
    NUMBER: "number",
    YES_NO: "yes or no",
    LIST: "list",
    GROUP: "group",
}

FIELDS: dict[str, tuple[str, str]] = {
    "appendix_note": (MARKDOWN, "1.0.0"),
    "caveats": (LIST, "1.0.0"),
    "caveats[]": (MARKDOWN, "1.0.0"),
    "context_version": (NUMBER, "1.1.0"),
    "delivered": (GROUP, "1.0.0"),
    "delivered.groups": (LIST, "1.0.0"),
    "delivered.groups[]": (GROUP, "1.0.0"),
    "delivered.groups[].heading": (MARKDOWN, "1.0.0"),
    "delivered.groups[].repos": (LIST, "1.0.0"),
    "delivered.groups[].repos[]": (GROUP, "1.0.0"),
    "delivered.groups[].repos[].count": (NUMBER, "1.0.0"),
    "delivered.groups[].repos[].name": (TEXT, "1.0.0"),
    "delivered.groups[].repos[].rows": (LIST, "1.0.0"),
    "delivered.groups[].repos[].rows[]": (GROUP, "1.0.0"),
    "delivered.groups[].repos[].rows[].commits": (NUMBER, "1.0.0"),
    "delivered.groups[].repos[].rows[].merged": (MARKDOWN, "1.0.0"),
    "delivered.groups[].repos[].rows[].merged_by": (MARKDOWN + OR_NONE, "1.0.0"),
    "delivered.groups[].repos[].rows[].request": (MARKDOWN, "1.0.0"),
    "delivered.groups[].repos[].rows[].squash": (YES_NO, "1.0.0"),
    "delivered.groups[].repos[].rows[].tickets": (LIST, "1.0.0"),
    "delivered.groups[].repos[].rows[].tickets[]": (TEXT, "1.0.0"),
    "delivered.groups[].repos[].rows[].title": (TEXT, "1.0.0"),
    "delivered.groups[].repos[].rows[].your_commits": (MARKDOWN + OR_NONE, "1.0.0"),
    "delivered.groups[].yours": (YES_NO, "1.0.0"),
    "delivered.paragraph": (MARKDOWN, "1.0.0"),
    "delivered.tickets_column": (YES_NO, "1.0.0"),
    "emails": (LIST, "1.0.0"),
    "emails[]": (TEXT, "1.0.0"),
    "footer": (MARKDOWN, "1.0.0"),
    "generated": (MARKDOWN, "1.0.0"),
    "highlights": (GROUP, "1.0.0"),
    "highlights.deliveries": (LIST, "1.0.0"),
    "highlights.deliveries[]": (GROUP, "1.0.0"),
    "highlights.deliveries[].commits": (NUMBER, "1.0.0"),
    "highlights.deliveries[].merged": (MARKDOWN, "1.0.0"),
    "highlights.deliveries[].repo": (TEXT, "1.0.0"),
    "highlights.deliveries[].request": (MARKDOWN, "1.0.0"),
    "highlights.deliveries[].squash": (YES_NO, "1.0.0"),
    "highlights.deliveries[].title": (TEXT, "1.0.0"),
    "highlights.deliveries[].yours": (NUMBER, "1.0.0"),
    "highlights.deliveries_of": (NUMBER, "1.0.0"),
    "highlights.month": (GROUP + OR_NONE, "1.0.0"),
    "highlights.month.active_days": (NUMBER, "1.0.0"),
    "highlights.month.commits": (NUMBER, "1.0.0"),
    "highlights.month.label": (MARKDOWN, "1.0.0"),
    "highlights.note": (MARKDOWN, "1.0.0"),
    "highlights.shown": (YES_NO, "1.0.0"),
    "highlights.tickets": (LIST, "1.0.0"),
    "highlights.tickets[]": (GROUP, "1.0.0"),
    "highlights.tickets[].commits": (NUMBER, "1.0.0"),
    "highlights.tickets[].deliveries": (NUMBER, "1.0.0"),
    "highlights.tickets[].first": (MARKDOWN, "1.0.0"),
    "highlights.tickets[].key": (TEXT, "1.0.0"),
    "highlights.tickets[].last": (MARKDOWN, "1.0.0"),
    "highlights.tickets[].link": (MARKDOWN + OR_NONE, "1.1.0"),
    "highlights.tickets[].named": (MARKDOWN, "1.0.0"),
    "highlights.tickets_of": (NUMBER, "1.0.0"),
    "kinds": (GROUP, "1.0.0"),
    "kinds.breaking": (MARKDOWN + OR_NONE, "1.0.0"),
    "kinds.categories": (LIST, "1.0.0"),
    "kinds.categories[]": (GROUP, "1.0.0"),
    "kinds.categories[].commits": (NUMBER, "1.0.0"),
    "kinds.categories[].label": (MARKDOWN, "1.0.0"),
    "kinds.categories[].name": (MARKDOWN, "1.0.0"),
    "kinds.categories[].share": (MARKDOWN + OR_NONE, "1.0.0"),
    "kinds.kinds": (LIST, "1.0.0"),
    "kinds.kinds[]": (GROUP, "1.0.0"),
    "kinds.kinds[].commits": (NUMBER, "1.0.0"),
    "kinds.kinds[].kind": (MARKDOWN, "1.0.0"),
    "kinds.kinds[].share": (MARKDOWN + OR_NONE, "1.0.0"),
    "kinds.note": (MARKDOWN, "1.0.0"),
    "months": (LIST, "1.0.0"),
    "months[]": (GROUP, "1.0.0"),
    "months[].active_days": (NUMBER, "1.0.0"),
    "months[].commits": (NUMBER, "1.0.0"),
    "months[].label": (MARKDOWN, "1.0.0"),
    "not_pushed": (GROUP, "1.0.0"),
    "not_pushed.count": (NUMBER, "1.0.0"),
    "not_pushed.repos": (LIST, "1.0.0"),
    "not_pushed.repos[]": (GROUP, "1.0.0"),
    "not_pushed.repos[].count": (NUMBER, "1.0.0"),
    "not_pushed.repos[].name": (TEXT, "1.0.0"),
    "not_pushed.repos[].rows": (LIST, "1.0.0"),
    "not_pushed.repos[].rows[]": (GROUP, "1.0.0"),
    "not_pushed.repos[].rows[].commit": (MARKDOWN, "1.0.0"),
    "not_pushed.repos[].rows[].date": (MARKDOWN, "1.0.0"),
    "not_pushed.repos[].rows[].subject": (TEXT, "1.0.0"),
    "not_pushed.repos[].rows[].where": (MARKDOWN, "1.0.0"),
    "not_pushed.sentence": (MARKDOWN + OR_NONE, "1.0.0"),
    "period": (GROUP, "1.0.0"),
    "period.described": (MARKDOWN, "1.0.0"),
    "period.end": (MARKDOWN, "1.0.0"),
    "period.first_day": (MARKDOWN, "1.0.0"),
    "period.label": (MARKDOWN, "1.0.0"),
    "period.last_day": (MARKDOWN, "1.0.0"),
    "period.rule": (MARKDOWN, "1.0.0"),
    "period.start": (MARKDOWN, "1.0.0"),
    "period.to_date": (YES_NO, "1.0.0"),
    "person": (TEXT, "1.0.0"),
    "quiet": (LIST, "1.0.0"),
    "quiet[]": (TEXT, "1.0.0"),
    "repositories": (LIST, "1.0.0"),
    "repositories[]": (GROUP, "1.0.0"),
    "repositories[].commits": (NUMBER, "1.0.0"),
    "repositories[].name": (TEXT, "1.0.0"),
    "repositories[].path": (TEXT, "1.0.0"),
    "repositories[].projects": (LIST, "1.0.0"),
    "repositories[].projects[]": (MARKDOWN, "1.0.0"),
    "repositories[].rows": (LIST, "1.0.0"),
    "repositories[].rows[]": (GROUP, "1.0.0"),
    "repositories[].rows[].commit": (MARKDOWN, "1.0.0"),
    "repositories[].rows[].date": (MARKDOWN, "1.0.0"),
    "repositories[].rows[].sha": (MARKDOWN, "1.0.0"),
    "repositories[].rows[].subject": (TEXT, "1.0.0"),
    "repositories[].share": (MARKDOWN, "1.0.0"),
    "shares_note": (MARKDOWN, "1.0.0"),
    "streak": (GROUP, "1.0.0"),
    "streak.first": (MARKDOWN + OR_NONE, "1.0.0"),
    "streak.last": (MARKDOWN + OR_NONE, "1.0.0"),
    "streak.weekdays": (NUMBER, "1.0.0"),
    "summary": (MARKDOWN, "1.0.0"),
    "tickets": (GROUP, "1.0.0"),
    "tickets.positions_note": (MARKDOWN, "1.0.0"),
    "tickets.projects": (LIST, "1.0.0"),
    "tickets.projects[]": (TEXT, "1.0.0"),
    "tickets.requests_column": (YES_NO, "1.0.0"),
    "tickets.rows": (LIST, "1.0.0"),
    "tickets.rows[]": (GROUP, "1.0.0"),
    "tickets.rows[].commits": (NUMBER, "1.0.0"),
    "tickets.rows[].deliveries": (NUMBER, "1.0.0"),
    "tickets.rows[].first": (MARKDOWN, "1.0.0"),
    "tickets.rows[].key": (TEXT, "1.0.0"),
    "tickets.rows[].last": (MARKDOWN, "1.0.0"),
    "tickets.rows[].link": (MARKDOWN + OR_NONE, "1.1.0"),
    "tickets.sentence": (MARKDOWN + OR_NONE, "1.0.0"),
    "tickets.shown": (YES_NO, "1.0.0"),
    "tickets.suggestions": (LIST, "1.0.0"),
    "tickets.suggestions[]": (GROUP, "1.0.0"),
    "tickets.suggestions[].commits": (NUMBER, "1.0.0"),
    "tickets.suggestions[].example": (TEXT, "1.0.0"),
    "tickets.suggestions[].in_position": (NUMBER, "1.0.0"),
    "tickets.suggestions[].prefix": (TEXT, "1.0.0"),
    "tickets.suggestions_more": (NUMBER, "1.0.0"),
    "totals": (GROUP, "1.0.0"),
    "totals.active_days": (NUMBER, "1.0.0"),
    "totals.breaking": (NUMBER, "1.0.0"),
    "totals.commits": (NUMBER, "1.0.0"),
    "totals.delivered": (NUMBER, "1.0.0"),
    "totals.delivered_by_you": (NUMBER, "1.0.0"),
    "totals.delivered_squashed": (NUMBER, "1.0.0"),
    "totals.merged_for_others": (NUMBER, "1.0.0"),
    "totals.non_conventional": (NUMBER, "1.0.0"),
    "totals.not_pushed": (NUMBER, "1.0.0"),
    "totals.quiet_repositories": (NUMBER, "1.0.0"),
    "totals.repositories": (NUMBER, "1.0.0"),
    "totals.repositories_scanned": (NUMBER, "1.0.0"),
    "totals.tickets": (NUMBER, "1.0.0"),
    "totals.with_ticket": (NUMBER, "1.0.0"),
    "version": (MARKDOWN, "1.0.0"),
}

# A path renamed or removed → (its replacement, "" when removed; the CONTEXT_VERSION that did it).
CHANGED: dict[str, tuple[str, int]] = {}

# What each top-level field holds, for the docs page.
GROUPS: dict[str, str] = {
    "appendix_note": "the sentence above the appendix",
    "caveats": "every Caveats line (not readable in a custom template: Sijl adds them after it)",
    "context_version": "this list's version: raised only when a field is renamed, removed or "
    "changes kind",
    "delivered": "merge requests and pull requests, grouped as *Delivered* shows them",
    "emails": "your configured addresses",
    "footer": "the closing line (not readable in a custom template: Sijl adds it after it)",
    "generated": "the day the report was made, YYYY-MM-DD",
    "highlights": "the busiest month, the largest deliveries, the most active tickets",
    "kinds": "the kinds of work and your review categories, with their shares",
    "months": "each month of the period, with its commits and active days",
    "not_pushed": "your commits on no remote branch, per repository",
    "period": "the period: its first and last day, how it was chosen and counted",
    "person": "your name, as the title shows it",
    "quiet": "the repositories read with no commit of yours in the period",
    "repositories": "each repository with commits of yours, busiest first, with every commit",
    "shares_note": "the sentence under the kinds' shares",
    "streak": "your longest run of weekdays with commits",
    "summary": "the summary paragraph",
    "tickets": "the tickets your work names, and the prefixes that look like projects",
    "totals": "every total of the report",
    "version": "the Sijl version that made the report",
}


def paths(values: Mapping[str, object]) -> Iterator[tuple[str, object]]:
    """Every path in a template context, with each value found there: a list's items are
    `path[]`, a group's fields `path.name`."""
    stack = sorted(values.items(), reverse=True)
    while stack:
        path, value = stack.pop()
        yield path, value
        if isinstance(value, View):
            stack += sorted(((f"{path}.{k}", v) for k, v in fields(value).items()), reverse=True)
        elif isinstance(value, tuple):
            stack += [(f"{path}[]", item) for item in reversed(value)]


def label(values: Mapping[str, object]) -> None:
    """Give every `View` in the context its path, so a missing field's message can name it."""
    for path, value in paths(values):
        if isinstance(value, View):
            set_path(value, path)


def kind(value: object) -> str:
    """A value's kind, as `FIELDS` writes it (None is "none")."""
    if isinstance(value, View):
        return GROUP
    if isinstance(value, tuple):
        return LIST
    if isinstance(value, bool):
        return YES_NO
    if isinstance(value, int):
        return NUMBER
    if isinstance(value, Text):
        return TEXT
    if isinstance(value, Markdown):
        return MARKDOWN
    return "none" if value is None else type(value).__name__


def changed(path: str) -> str:
    """What a missing field's message adds when `path` was renamed or removed; "" otherwise."""
    if path not in CHANGED:
        return ""
    replacement, version = CHANGED[path]
    what = f"was renamed to {replacement!r}" if replacement else "was removed"
    return f"{what} in context version {version} (see the CHANGELOG)"


def page() -> str:
    """The field list of `docs/template-fields.md`, as that page holds it."""
    out = ["| Field | Kind | Since |", "|---|---|---|"]
    for path, (what, since) in FIELDS.items():
        words = WORDS[what.removesuffix(OR_NONE)] + (", or none" if what.endswith(OR_NONE) else "")
        out.append(f"| `{path}` | {words} | {since} |")
    groups = ["| Field | What it holds |", "|---|---|"]
    groups += [f"| `{name}` | {text} |" for name, text in sorted(GROUPS.items())]
    return "\n".join([*groups, "", *out]) + "\n"
