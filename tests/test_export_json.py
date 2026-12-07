"""`sijl report --format json`: the report as data (issue #5, ADR 0010).

The JSON is built from the report's model, so its numbers are the Markdown's; it validates
against the committed schema (`src/sijl/schemas/report.schema.json`), which allows no field it
does not list; a field leaves or changes type only with a raised `schema_version`; repository
text round-trips exactly and nothing a terminal acts on is left raw.

When the JSON changes on purpose, update both golden files and review their diffs like code:

    UPDATE_GOLDEN=1 uv run pytest tests/test_export_json.py
"""

from __future__ import annotations

import json
import os
from collections import Counter
from datetime import date
from pathlib import Path

import pytest
from typer.testing import CliRunner

from sijl import __version__
from sijl.cli import app
from sijl.export import SCHEMA_PATH, SCHEMA_VERSION, report_data, report_json
from sijl.git import GitRunner
from sijl.identity import IdentitySet
from sijl.render.context import context
from sijl.report import Report, build_report, caveats
from sijl.text import json_text
from tests.gitfactory import ME, PERIOD_ARGS, REVIEW_PERIOD, RepoBuilder
from tests.jsonschema_lite import errors, unknown_keywords
from tests.test_printable import assert_terminal_safe
from tests.test_report_golden import MINE, scenario

ROOT = Path(__file__).parent.parent
GOLDEN = Path(__file__).parent / "golden"
SNAPSHOT = GOLDEN / "report_json_fields.txt"
UPDATE = os.environ.get("UPDATE_GOLDEN") == "1"
SCHEMA = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
BEGIN, END = (
    "<!-- generated from src/sijl/schemas/report.schema.json -->",
    "<!-- end of the generated list -->",
)
runner = CliRunner()


@pytest.fixture(scope="module")
def built(tmp_path_factory) -> tuple[Path, Report]:
    """The golden report's history: every section has something in it."""
    root = tmp_path_factory.mktemp("export")
    scenario(root)
    report = build_report(
        roots=[root / "repos"], paths=[], identities=MINE, window=REVIEW_PERIOD,
        git=GitRunner(), generated_on=date(2026, 10, 8), jira_projects=["PROJ"],
    )  # fmt: skip
    return root, report


@pytest.fixture(scope="module")
def full(built) -> Report:
    return built[1]


@pytest.fixture(scope="module")
def data(full) -> dict:
    return json.loads(report_json(full))


# ------------------------------------------------------------------------------- the schema


def test_the_json_validates_against_the_committed_schema(data):
    assert errors(data, SCHEMA) == []


def test_a_field_the_schema_does_not_list_or_a_missing_one_fails(data):
    assert errors({**data, "surprise": 1}, SCHEMA) == ["$: 'surprise' is not in the schema"]
    totals = {k: v for k, v in data["totals"].items() if k != "commits"}
    assert errors({**data, "totals": totals}, SCHEMA) == ["$.totals: 'commits' is missing"]


def test_the_schema_uses_only_keywords_the_check_applies():
    assert unknown_keywords(SCHEMA) == set()


def test_every_object_in_the_schema_lists_all_its_fields_as_required_and_allows_no_other():
    """A field added to the code but not to the schema, or one the code stopped writing, then
    fails the validation above."""
    for name, part in _objects(SCHEMA):
        assert part.get("additionalProperties") is False, name
        assert sorted(part.get("required", ())) == sorted(part["properties"]), name


def test_the_schema_names_its_version_and_the_code_writes_it(data):
    assert SCHEMA["properties"]["schema_version"]["const"] == SCHEMA_VERSION
    assert data["schema_version"] == SCHEMA_VERSION and data["sijl_version"] == __version__


def test_a_field_leaves_or_changes_type_only_with_a_raised_schema_version():
    """ADR 0005's rule, ADR 0010: a new field keeps `schema_version`; a removed, renamed or
    retyped one raises it."""
    first = [f"schema_version {SCHEMA_VERSION}"]  # no snapshot yet: nothing can have left
    before = SNAPSHOT.read_text(encoding="utf-8").splitlines() if SNAPSHOT.exists() else first
    was = int(before[0].removeprefix("schema_version "))
    old = dict(line.split("\t") for line in before[1:])
    now = dict(_shape(SCHEMA))
    for path, what in old.items():
        if now.get(path) != what:
            assert was < SCHEMA_VERSION, f"{path} left or changed type: raise SCHEMA_VERSION"
    if UPDATE:
        SNAPSHOT.write_text(_snapshot(), encoding="utf-8")
    assert SNAPSHOT.read_text(encoding="utf-8") == _snapshot(), (
        "the schema changed: run UPDATE_GOLDEN=1 uv run pytest tests/test_export_json.py and "
        "review the diff of tests/golden/report_json_fields.txt"
    )


def _objects(schema: dict, at: str = "$"):
    if "properties" in schema:
        yield at, schema
        for name, inner in schema["properties"].items():
            yield from _objects(inner, f"{at}.{name}")
    for name, inner in schema.get("$defs", {}).items():
        yield from _objects(inner, f"#/$defs/{name}")
    if isinstance(schema.get("items"), dict):
        yield from _objects(schema["items"], f"{at}[]")


def _shape(schema: dict, at: str = "") -> list[tuple[str, str]]:
    """Every path of the JSON and its type, `$ref`s followed: `deliveries[].merged_by` →
    `string|null`; an enum lists its values, a const its value."""
    part = SCHEMA["$defs"][schema["$ref"].removeprefix("#/$defs/")] if "$ref" in schema else schema
    kind = part.get("type", "")
    what = "|".join(kind) if isinstance(kind, list) else kind
    if "enum" in part:
        what += " " + ",".join(json.dumps(v) for v in part["enum"])
    if "const" in part:
        what = f"= {json.dumps(part['const'])}"
    found = [(at, what)] if at else []
    for name, inner in part.get("properties", {}).items():
        found += _shape(inner, f"{at}.{name}" if at else name)
    if isinstance(part.get("items"), dict):
        found += _shape(part["items"], f"{at}[]")
    return found


def _described(schema: dict, at: str = "") -> list[tuple[str, str, str]]:
    """Every path, its type in words and its description, for docs/export.md."""
    part = SCHEMA["$defs"][schema["$ref"].removeprefix("#/$defs/")] if "$ref" in schema else schema
    doc = schema.get("description") or part.get("description", "")
    if "const" in part:
        what = f"always {json.dumps(part['const'])}"
    elif "enum" in part:
        what = "one of " + ", ".join(f"`{json.dumps(v)}`" for v in part["enum"])
    else:
        kind = part["type"]
        what = " or ".join(kind) if isinstance(kind, list) else kind
        if kind == "array" and isinstance(part.get("items"), dict):
            what = "list"
    found = [(at, what, doc)] if at else []
    for name, inner in part.get("properties", {}).items():
        found += _described(inner, f"{at}.{name}" if at else name)
    if isinstance(part.get("items"), dict):
        found += _described(part["items"], f"{at}[]")
    return found


def fields_page() -> str:
    """docs/export.md's list of fields, generated from the schema."""
    rows = [f"| `{path}` | {what} | {doc} |" for path, what, doc in _described(SCHEMA)]
    return "\n".join(["| Field | Type | What it is |", "|---|---|---|", *rows])


def test_every_field_says_what_it_is():
    """The descriptions are the docs' list: a new field comes with its sentence."""
    assert [path for path, _, doc in _described(SCHEMA) if not doc] == []


def test_the_docs_list_every_field_as_the_schema_says():
    page = ROOT / "docs" / "export.md"
    text = page.read_text(encoding="utf-8")
    head, rest = text.split(BEGIN, 1)
    tail = rest.split(END, 1)[1]
    if UPDATE:
        page.write_text(f"{head}{BEGIN}\n\n{fields_page()}\n{END}{tail}", encoding="utf-8")
        text = page.read_text(encoding="utf-8")
    listed = text.split(BEGIN, 1)[1].split(END, 1)[0]
    assert listed == "\n\n" + fields_page() + "\n", (
        "docs/export.md's list differs from the schema: run UPDATE_GOLDEN=1 uv run pytest "
        "tests/test_export_json.py"
    )


def _snapshot() -> str:
    lines = [f"schema_version {SCHEMA_VERSION}", *(f"{p}\t{w}" for p, w in _shape(SCHEMA))]
    return "\n".join(lines) + "\n"


# ----------------------------------------------------------------- the same numbers as Markdown


def test_the_totals_are_the_markdown_reports(full, data):
    """Every headline number the Markdown is written from (the template's `totals`)."""
    shown = context(full)["totals"]
    for name, value in data["totals"].items():
        if name != "longest_streak":
            assert getattr(shown, name) == value, name
    streak = full.insights.longest_streak
    assert data["totals"]["longest_streak"] == {
        "weekdays": streak.weekdays,
        "first": streak.first.isoformat(),
        "last": streak.last.isoformat(),
    }


def test_the_commits_listed_add_up_to_the_totals_kinds_areas_and_months(data):
    commits = [c for repo in data["repositories"] for c in repo["commits"]]
    assert len(commits) == data["totals"]["commits"] > 0
    assert len(data["repositories"]) == data["totals"]["repositories"]
    kinds = Counter(c["kind"] for c in commits)
    assert {k["kind"]: k["commits"] for k in data["kinds"] if k["commits"]} == dict(kinds)
    areas = Counter(c["area"] for c in commits if c["area"] is not None)
    assert {a["area"]: a["commits"] for a in data["areas"]} == dict(areas)
    assert sum(c["breaking"] for c in commits) == data["totals"]["breaking"]
    assert sum(not c["conventional"] for c in commits) == data["totals"]["non_conventional"]
    months = Counter(c["day"][:7] for c in commits)
    assert {m["month"]: m["commits"] for m in data["months"] if m["commits"]} == dict(months)
    assert sum(c["commits"] for c in data["categories"]) == data["totals"]["commits"]


def test_the_deliveries_add_up_to_the_totals(data):
    deliveries = data["deliveries"]
    yours = [d for d in deliveries if d["yours"]]
    assert len(yours) == data["totals"]["delivered"] > 0
    assert sum(d["merged_by"] == "you" for d in yours) == data["totals"]["delivered_by_you"]
    assert sum(d["squash"] is not None for d in yours) == data["totals"]["delivered_squashed"]
    others = [d for d in deliveries if not d["yours"]]
    assert len(others) == data["totals"]["merged_for_others"] > 0
    assert all(d["merged_by"] == "you" and d["role"] == "merger" for d in others)


def test_the_tickets_and_the_rest_are_the_reports(full, data):
    tickets = full.insights.tickets
    assert [t["key"] for t in data["tickets"]["rows"]] == [t.key for t in tickets.per_ticket]
    assert len(data["tickets"]["rows"]) == data["totals"]["tickets"] > 0
    assert data["tickets"]["projects"] == ["PROJ"]
    assert [s["prefix"] for s in data["tickets"]["suggestions"]] == [
        s.project for s in tickets.suggestions
    ]
    assert data["caveats"] == caveats(full)
    assert len(data["not_scanned"]) == len(full.not_scanned) > 0
    assert len(data["quiet_repositories"]) == data["totals"]["quiet_repositories"] > 0
    assert len(data["refreshed"]) == data["totals"]["repositories_scanned"]
    not_pushed = [c for repo in data["not_pushed"] for c in repo["commits"]]
    assert len(not_pushed) == data["totals"]["not_pushed"] > 0


def test_every_suggested_prefix_is_listed_none_cut_at_ten(tmp_path):
    repo = RepoBuilder(tmp_path / "repos" / "app")
    for n in range(12):
        repo.commit(f"fix: Q{chr(65 + n)}-{n + 1} part", at=f"2026-05-{n + 4:02d}T10:00:00+02:00")
    report = build_report(
        roots=[tmp_path / "repos"], paths=[], identities=IdentitySet.from_emails([ME.email]),
        window=REVIEW_PERIOD, git=GitRunner(), generated_on=date(2026, 10, 8),
        jira_projects=["PROJ"],
    )  # fmt: skip
    assert len(report_data(report)["tickets"]["suggestions"]) == 12


# ------------------------------------------------------------------------ text kept exactly


def test_repository_text_round_trips_and_nothing_a_terminal_acts_on_is_left_raw(tmp_path):
    subject = "feat: x\x1b[2J\x7f\x9b‮​é — Zoë"
    RepoBuilder(tmp_path / "repos" / "app").commit(subject, at="2026-05-04T10:00:00+02:00")
    report = build_report(
        roots=[tmp_path / "repos"], paths=[], identities=IdentitySet.from_emails([ME.email]),
        window=REVIEW_PERIOD, git=GitRunner(), generated_on=date(2026, 10, 8),
    )  # fmt: skip
    text = report_json(report)
    assert_terminal_safe(text)
    assert "Zoë" in text  # readable where it is harmless
    assert json.loads(text)["repositories"][0]["commits"][0]["subject"] == subject


def test_a_commit_carries_its_raw_values(full, data):
    """The full SHA and the author date with its own UTC offset, as git recorded them."""
    rc = full.active_repos[0]
    for written, commit in zip(data["repositories"][0]["commits"], rc.commits, strict=True):
        assert written["sha"] == commit.sha and len(commit.sha) == 40
        assert written["date"] == commit.author_date.isoformat()
        assert written["day"] == commit.author_day.isoformat()


# ---------------------------------------------------------------------------- the golden file


def test_the_full_json_matches_the_golden_file(built):
    """The golden report's JSON, the same on every machine: the temporary folder becomes
    `<tmp>`, Sijl's version `<version>`, and a refresh time (the scenario's clones are made
    when the test runs) `<refreshed>`."""
    root, report = built
    data = report_data(report)
    for repo in data["refreshed"]:
        repo["at"] = "<refreshed>" if repo["at"] is not None else None
    text = json_text(data)
    for folder in {str(root.resolve()), str(root)}:
        text = text.replace(folder, "<tmp>")
    text = text.replace(f'"sijl_version": "{__version__}"', '"sijl_version": "<version>"')
    golden = GOLDEN / "report.json"
    if UPDATE:
        golden.write_text(text, encoding="utf-8")
    assert text == golden.read_text(encoding="utf-8"), (
        "the JSON changed: if on purpose, run UPDATE_GOLDEN=1 uv run pytest "
        "tests/test_export_json.py and review the diff of tests/golden/report.json"
    )


# ------------------------------------------------------------------------------------ the CLI


@pytest.fixture
def repos(tmp_path) -> list[str]:
    RepoBuilder(tmp_path / "repos" / "app").commit("feat: shipped", at="2026-05-04T10:00:00+02:00")
    return ["report", "--root", str(tmp_path / "repos"), "--author-email", ME.email, *PERIOD_ARGS]


def test_the_cli_prints_only_the_json_on_standard_output(repos):
    result = runner.invoke(app, [*repos, "--format", "json"])
    assert result.exit_code == 0, result.output
    assert json.loads(result.stdout)["totals"]["commits"] == 1


def test_the_cli_writes_the_json_to_out_and_says_so_on_the_error_stream(repos, tmp_path):
    target = tmp_path / "review.json"
    result = runner.invoke(app, [*repos, "--format", "json", "--out", str(target)])
    assert result.exit_code == 0, result.output
    assert result.stdout == "" and f"Wrote {target}" in result.stderr
    assert json.loads(target.read_text(encoding="utf-8"))["totals"]["commits"] == 1


def test_markdown_stays_the_default(repos):
    result = runner.invoke(app, repos)
    assert result.exit_code == 0 and result.stdout.startswith("# Work summary")
    assert runner.invoke(app, [*repos, "--format", "markdown"]).stdout == result.stdout


@pytest.mark.parametrize(
    ("more", "said"),
    [
        (["--format", "xml"], "--format must be markdown or json"),
        (["--format", "json", "--template", "mine.md.j2"], "--template works only with"),
        (["--format", "json", "--allow-template-links"], "--allow-template-links works only"),
    ],
)
def test_a_wrong_format_or_a_template_with_json_is_a_usage_error(repos, more, said):
    result = runner.invoke(app, [*repos, *more])
    assert result.exit_code == 2, result.output
    assert said in result.stderr and result.stdout == ""
