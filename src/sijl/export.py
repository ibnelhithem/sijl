"""The report as data: `sijl report --format json` (issue #5, ADR 0010).

The Markdown report is written for people; this is the same report for programs. It is built
from the report's model (`Report`, whose `Insights` the Markdown counts from), never from the
template's fields, which are made for writing Markdown (escaped cells, sentences, linked SHAs).
Values are raw: ISO 8601 dates (a commit's author date with its own UTC offset, days as
`YYYY-MM-DD`), full SHAs, integers, booleans, `null` for "not recorded" or "none", and
repository text exactly as written. `text.json_text()` writes it, as `identities --json` is
written: keys sorted, two-space indent, every terminal control and invisible character as a
`\\uNNNN` escape, so `json.loads()` gives back the exact text and a terminal never acts on it.

Two limits keep it no more revealing than the Markdown about anyone else: a delivery has its
day, never its merge time (the merger's local time and time zone), and no source branch. The
caveats are the report's lines exactly as it prints them (`printable()`), and every list the
Markdown cuts at a few names is here whole.

`schemas/report.schema.json` (shipped in the package, `SCHEMA_PATH`) names every field and its
type; every object lists all its fields as required and allows no other. `SCHEMA_VERSION`
follows the rule of `identities --json` (ADR 0005, D8) and of the template fields (ADR 0007):
a new field keeps it; a field renamed, removed, retyped or given new values (an enum) raises
it, only in a major release, with a CHANGELOG line. `tests/test_export_json.py` holds the
code, the schema and a snapshot of its paths together.
"""

from __future__ import annotations

import csv
import io
from datetime import date
from pathlib import Path

from sijl import __version__
from sijl.classify import parse_conventional
from sijl.collect import RepoCommits
from sijl.models import BOTH, MERGER, Delivery, Lines, RawCommit, Reach
from sijl.refreshed import out_of_date
from sijl.report import Report, caveats, ticket_address
from sijl.text import json_text, printable
from sijl.tickets import key_order

SCHEMA_VERSION = 1  # of the JSON: a renamed, removed or retyped field raises it, a new one not
SCHEMA_PATH = Path(__file__).parent / "schemas" / "report.schema.json"
_WHERE = {Reach.LOCAL: "local_branch", Reach.WORKTREE: "worktree"}  # *Not pushed yet*'s Where


def report_json(report: Report) -> str:
    """The report as stable JSON text (`text.json_text()`), ending in a newline."""
    return json_text(report_data(report))


def report_data(report: Report) -> dict[str, object]:
    """The report as plain data: what `report_json()` writes."""
    insights = report.insights
    tickets = insights.tickets
    return {
        "schema_version": SCHEMA_VERSION,
        "sijl_version": __version__,
        "generated_on": report.generated_on.isoformat(),
        "person": report.person,
        "emails": list(report.emails),
        "period": {
            "start": report.window.start.isoformat(),
            "end": report.window.end.isoformat(),
            "description": report.window.describe(),
        },
        "roots": [str(root) for root in report.roots],
        "totals": _totals(report),
        "months": [
            {"month": m.month, "commits": m.commits, "active_days": m.active_days}
            for m in insights.per_month
        ],
        "kinds": [{"kind": kind, "commits": n} for kind, n in insights.per_kind],
        "categories": [{"category": name, "commits": n} for name, n in insights.per_category],
        "areas": [{"area": area, "commits": n} for area, n in insights.areas],
        "repositories": [_repository(report, rc) for rc in report.active_repos],
        "not_pushed": _not_pushed(report),
        "deliveries": [
            _delivery(report, rc, d)
            for yours in (True, False)
            for rc, items in report.deliveries(yours=yours)
            for d in items
        ],
        "tickets": {
            "projects": list(tickets.projects),
            "rows": [
                {
                    "key": t.key,
                    "commits": t.commits,
                    "deliveries": t.deliveries,
                    "first": t.first.isoformat(),
                    "last": t.last.isoformat(),
                    "url": ticket_address(report, t.key) or None,
                }
                for t in tickets.per_ticket
            ],
            "outside": tickets.outside,
            "refused": [{"id": key, "commits": n} for key, n in tickets.rejected],
            "refused_commits": tickets.rejected_commits,
            "only_in_your_requests": list(tickets.from_deliveries),
            "only_in_requests_for_others": list(tickets.others_only),
            "suggestions": [  # every one: the Markdown names the first PREFIXES_SHOWN
                {
                    "prefix": s.project,
                    "commits": s.commits,
                    "in_position": s.in_position,
                    "example": s.example,
                }
                for s in tickets.suggestions
            ],
        },
        "quiet_repositories": [
            {"name": repo.name, "path": str(repo.path)} for repo in insights.quiet_repos
        ],
        "not_scanned": [{"path": str(s.path), "reason": s.reason} for s in report.not_scanned],
        "not_searched": [{"path": str(s.path), "reason": s.reason} for s in report.not_searched],
        "refreshed": [
            {
                "name": repo.name,
                "path": str(repo.path),
                "at": last.at.isoformat() if last.at is not None else None,
                "unknown": last.unknown or None,
                "out_of_date": out_of_date(last, report.stale_after, report.generated_on),
            }
            for repo, last in report.refreshed
        ],
        "caveats": [printable(line) for line in caveats(report)],  # as the Markdown prints
    }


def _totals(report: Report) -> dict[str, object]:
    """The headline numbers: the same expressions as the template's `totals` group, which the
    Markdown is written from (`render/context.py`), and the longest streak."""
    insights = report.insights
    streak = insights.longest_streak
    return {
        "commits": insights.total,
        "active_days": insights.active_days,
        "repositories": len(insights.per_repo),
        "repositories_scanned": report.repos_scanned,
        "quiet_repositories": len(insights.quiet_repos),
        "not_pushed": insights.not_pushed,
        "delivered": insights.delivered,
        "delivered_by_you": insights.delivered_by_you,
        "delivered_squashed": insights.delivered_squashed,
        "merged_for_others": insights.merged_for_others,
        "breaking": insights.breaking,
        "non_conventional": insights.non_conventional,
        "tickets": len(insights.tickets.per_ticket),
        "with_ticket": insights.tickets.with_ticket,
        "longest_streak": {
            "weekdays": streak.weekdays,
            "first": _day(streak.first),
            "last": _day(streak.last),
        },
    }


def _repository(report: Report, rc: RepoCommits) -> dict[str, object]:
    """A repository with counted commits, and every one of them, newest first."""
    return {
        "name": rc.repo.name,
        "path": str(rc.repo.path),
        "projects": [
            {"label": p.label, "url": p.url} for p in report.links.of(rc.repo.path).projects
        ],
        "commits": [_commit(report, rc, c) for c in rc.commits],
    }


def _commit(report: Report, rc: RepoCommits, commit: RawCommit) -> dict[str, object]:
    """A counted commit: kind, area and breaking as `aggregate()` counts them (the same
    `parse_conventional()`), so the commits sum to `kinds`, `areas` and `totals.breaking`."""
    parsed = parse_conventional(commit.subject, commit.body)
    via = rc.via.get(commit.sha)
    return {
        "sha": commit.sha,
        "date": commit.author_date.isoformat(),
        "day": commit.author_day.isoformat(),
        "subject": commit.subject,
        "kind": parsed.kind,
        "area": parsed.area or None,
        "breaking": parsed.breaking,
        "conventional": parsed.conventional,
        "url": report.links.commit_url(rc.repo.path, commit.sha) or None,
        "copies": list(rc.copies.get(commit.sha, ())),
        "delivered_via": via.ref if via is not None else None,
        "squash_merge": commit.sha in rc.lines,  # counted as code: its lines are its delivery's
    }


def _not_pushed(report: Report) -> list[dict[str, object]]:
    """*Not pushed yet*: by repository, the most first, then by name, as the Markdown lists it."""
    repos = sorted(
        (rc for rc in report.collection.repos if rc.local_only),
        key=lambda rc: (-len(rc.local_only), rc.repo.name),
    )
    return [
        {
            "name": rc.repo.name,
            "path": str(rc.repo.path),
            "commits": [
                {
                    "sha": c.sha,
                    "date": c.author_date.isoformat(),
                    "day": c.author_day.isoformat(),
                    "subject": c.subject,
                    "where": _WHERE[rc.reach[c.sha]],
                    "copies": list(rc.copies.get(c.sha, ())),
                }
                for c in rc.local_only
            ],
        }
        for rc in repos
    ]


def _delivery(report: Report, rc: RepoCommits, d: Delivery) -> dict[str, object]:
    """A merge request or pull request merged in the period: yours, or one you merged for
    someone else. Colleagues appear no more than in the Markdown: the day a request was merged,
    never the merge's time (the merger's local time and time zone), and no source branch (named
    by whoever opened the request)."""
    return {
        "repository": rc.repo.name,
        "path": str(rc.repo.path),
        "forge": d.forge,
        "number": d.number,
        "ref": d.ref,
        "title": d.title,
        "merge_sha": d.merge.sha,
        "merged_on": d.merged_on.isoformat(),  # the day only, as the Markdown: see the docstring
        "yours": d.is_yours,
        "role": d.role,
        "merged_by": _merged_by(d),
        "squash": d.squash or None,
        "commits": d.commits,
        "your_commits": d.yours,
        "lines": _lines(d.lines),
        "tickets": sorted(d.tickets, key=key_order),
        "url": report.links.request_url(rc.repo.path, d) or None,
    }


def _merged_by(d: Delivery) -> str | None:
    """ "you" or "colleague", as *Merged by* says it; None for a GitHub squash merge, whose
    merger is not recorded (`report.merged_by_cell()`)."""
    if d.squash:
        return None
    return "you" if d.role in (BOTH, MERGER) else "colleague"


def _lines(lines: Lines | None) -> dict[str, int] | None:
    if lines is None:
        return None
    return {"added": lines.added, "removed": lines.removed, "binary": lines.binary}


def _day(day: date | None) -> str | None:
    return day.isoformat() if day is not None else None


# ---------------------------------------------------------------------------- CSV (#5, D6)

TABLES = ("commits", "deliveries", "tickets")  # `--table`
# Each table's columns: its JSON list's fields, flattened (`lines.added` → `lines_added`); a
# list such as `tickets` becomes one cell, its items joined with a space.
COLUMNS = {
    "commits": (
        "repository", "path", "sha", "date", "day", "subject", "kind", "area", "breaking",
        "conventional", "url", "copies", "delivered_via", "squash_merge",
    ),
    "deliveries": (
        "repository", "path", "forge", "number", "ref", "title", "merge_sha", "merged_on",
        "yours", "role", "merged_by", "squash", "commits", "your_commits", "lines_added",
        "lines_removed", "lines_binary", "tickets", "url",
    ),
    "tickets": ("key", "commits", "deliveries", "first", "last", "url"),
}  # fmt: skip
# What a spreadsheet may run as a formula when a cell starts with it, after any spaces (OWASP's
# CSV injection list, and the full-width signs an input method types). A carriage return is on
# OWASP's list too, but `printable()` has already shown it as `\x0d`.
_FORMULA = ("=", "+", "-", "@", "\uff1d", "\uff0b", "\uff0d", "\uff20")
# Also given a `'`: a tab (on OWASP's list) and a `'` itself, so that one leading `'` is always
# Sijl's and removing it gives the text back.
_PREFIXED = ("\t", "'")


def report_csv(report: Report, table: str) -> str:
    """One table of the report as CSV: a header row, then one row per counted commit
    (`commits`, with its repository), per delivery (`deliveries`, yours then merged for others)
    or per ticket (`tickets`), in the JSON's order. RFC 4180 (`csv`, `\\r\\n` line ends), UTF-8
    with no byte order mark. A null is an empty cell and a boolean `true` or `false`. Text goes
    through `printable()` (one line per cell, nothing a terminal acts on), and a cell that would
    start a formula gets a leading `'`, so a spreadsheet shows it as text. Every cell is quoted:
    a spreadsheet that splits on `;` or a tab (Excel where `,` is the decimal sign, LibreOffice by
    default) cannot cut one in two and start a formula after the separator (ADR 0012)."""
    data = report_data(report)
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\r\n", quoting=csv.QUOTE_ALL)
    writer.writerow(COLUMNS[table])
    for item in _items(data, table):
        writer.writerow(_cell(item[column]) for column in COLUMNS[table])  # none left out
    return out.getvalue()


def _items(data: dict, table: str) -> list[dict]:
    """The JSON list `table` is made of, each item flattened to its columns: `lines` becomes
    `lines_added`, `lines_removed` and `lines_binary`, each empty when `lines` is null."""
    if table == "commits":
        return [
            {"repository": repo["name"], "path": repo["path"], **commit}
            for repo in data["repositories"]
            for commit in repo["commits"]
        ]
    if table == "deliveries":
        flat = []
        for delivery in data["deliveries"]:
            item = dict(delivery)
            lines = item.pop("lines")
            for column in COLUMNS["deliveries"]:
                if column.startswith("lines_"):
                    item[column] = None if lines is None else lines[column.removeprefix("lines_")]
            flat.append(item)
        return flat
    return data["tickets"]["rows"]


def _cell(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    text = printable(" ".join(value) if isinstance(value, list) else str(value))
    risky = text.startswith(_PREFIXED) or text.lstrip().startswith(_FORMULA)
    return "'" + text if risky else text
