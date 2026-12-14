"""`sijl report --format csv --table …` (issue #5, D6): one table of the report per run, its rows
the JSON's list and its columns the JSON's fields, flattened; text a spreadsheet would run as a
formula is neutralised; the caveats go to the error stream, so standard output is only the table.

When a table changes on purpose, update the golden files and review their diffs:

    UPDATE_GOLDEN=1 uv run pytest tests/test_export_csv.py
"""

from __future__ import annotations

import csv
import io
import json
import os
from datetime import date
from pathlib import Path

import pytest
from typer.testing import CliRunner

from sijl import __version__
from sijl.cli import app
from sijl.export import (
    COLUMNS,
    SCHEMA_PATH,
    SCHEMA_VERSION,
    TABLES,
    report_csv,
    report_data,
)
from sijl.git import GitRunner
from sijl.identity import IdentitySet
from sijl.report import Report, build_report
from tests.gitfactory import ME, PERIOD_ARGS, REVIEW_PERIOD, RepoBuilder
from tests.test_report_golden import MINE, scenario

GOLDEN = Path(__file__).parent / "golden"
COLUMNS_SNAPSHOT = GOLDEN / "report_csv_columns.txt"
UPDATE = os.environ.get("UPDATE_GOLDEN") == "1"
SCHEMA = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
runner = CliRunner()


@pytest.fixture(scope="module")
def built(tmp_path_factory) -> tuple[Path, Report]:
    root = tmp_path_factory.mktemp("csv")
    scenario(root)
    report = build_report(
        roots=[root / "repos"], paths=[], identities=MINE, window=REVIEW_PERIOD,
        git=GitRunner(), generated_on=date(2026, 10, 8), jira_projects=["PROJ"],
    )  # fmt: skip
    return root, report


def table(text: str) -> list[list[str]]:
    return list(csv.reader(io.StringIO(text, newline="")))


def json_rows(report: Report, name: str) -> list[dict]:
    data = report_data(report)
    if name == "commits":
        return [{"repository": r["name"], "path": r["path"], **c}
                for r in data["repositories"] for c in r["commits"]]  # fmt: skip
    if name == "deliveries":
        return data["deliveries"]
    return data["tickets"]["rows"]


@pytest.mark.parametrize("name", TABLES)
def test_each_table_is_the_jsons_list_row_for_row(built, name):
    _, report = built
    header, *rows = table(report_csv(report, name))
    assert header == list(COLUMNS[name])
    expected = json_rows(report, name)
    assert len(rows) == len(expected) > 0
    for row, item in zip(rows, expected, strict=True):
        cells = dict(zip(header, row, strict=True))
        for column in ("sha", "key", "number", "title", "subject", "merged_on", "url"):
            if column in cells:
                value = item[column]
                assert cells[column] == ("" if value is None else str(value)), column


def test_the_columns_follow_the_jsons_fields():
    """A column is a field of the JSON list's items (a nested object flattened, `lines.added` →
    `lines_added`), so a field added, renamed or removed in the schema cannot leave a column
    behind or go without one."""
    items = {
        "commits": SCHEMA["$defs"]["commit"]["properties"],
        "deliveries": SCHEMA["$defs"]["delivery"]["properties"],
        "tickets": SCHEMA["properties"]["tickets"]["properties"]["rows"]["items"]["properties"],
    }
    extra = {"commits": {"repository", "path"}, "deliveries": set(), "tickets": set()}
    for name in TABLES:
        fields = set(extra[name])
        for field, shape in items[name].items():
            inner = shape.get("properties", {})
            fields |= {f"{field}_{part}" for part in inner} if inner else {field}
        assert set(COLUMNS[name]) == fields, name


def test_a_column_leaves_or_moves_only_with_a_raised_schema_version():
    """ADR 0012: the columns are read by position as well as by name, so a new one goes at the
    end of its table, and one renamed, removed or moved waits for a raised `schema_version`."""
    first = [f"schema_version {SCHEMA_VERSION}"]  # no snapshot yet: nothing can have moved
    exists = COLUMNS_SNAPSHOT.exists()
    before = COLUMNS_SNAPSHOT.read_text(encoding="utf-8").splitlines() if exists else first
    was = int(before[0].removeprefix("schema_version "))
    for line in before[1:]:
        name, columns = line.split("\t")
        old = tuple(columns.split(","))
        if COLUMNS[name][: len(old)] != old:
            assert was < SCHEMA_VERSION, f"a {name} column left or moved: raise SCHEMA_VERSION"
    if UPDATE:
        COLUMNS_SNAPSHOT.write_text(_columns_snapshot(), encoding="utf-8")
    assert COLUMNS_SNAPSHOT.read_text(encoding="utf-8") == _columns_snapshot(), (
        "the columns changed: run UPDATE_GOLDEN=1 uv run pytest tests/test_export_csv.py and "
        "review the diff of tests/golden/report_csv_columns.txt"
    )


def _columns_snapshot() -> str:
    lines = [f"schema_version {SCHEMA_VERSION}"]
    lines += [f"{name}\t{','.join(COLUMNS[name])}" for name in TABLES]
    return "\n".join(lines) + "\n"


def test_a_column_with_no_field_stops_the_export(built, monkeypatch):
    """A column whose field has gone is a mistake to see, not a column of empty cells."""
    _, report = built
    monkeypatch.setitem(COLUMNS, "tickets", (*COLUMNS["tickets"], "owner"))
    with pytest.raises(KeyError, match="owner"):
        report_csv(report, "tickets")


def test_the_docs_list_every_tables_columns():
    page = (Path(__file__).parent.parent / "docs" / "export.md").read_text(encoding="utf-8")
    for name in TABLES:
        assert ", ".join(f"`{c}`" for c in COLUMNS[name]) in page, name


@pytest.mark.parametrize(
    ("subject", "cell"),
    [
        ('=HYPERLINK("https://x.test","click")', '\'=HYPERLINK("https://x.test","click")'),
        ("+1 more", "'+1 more"),
        ("-fixed the build", "'-fixed the build"),
        ("@here ship it", "'@here ship it"),
        ("\tstarts with a tab", "'\tstarts with a tab"),
        ("  =1+1 after spaces", "'  =1+1 after spaces"),  # some programs remove the spaces
        ("\u3000-after a wide space", "'\u3000-after a wide space"),
        ("\uff1dSUM(A1) full-width", "'\uff1dSUM(A1) full-width"),
        ("'quoted already", "''quoted already"),  # so one leading ' is always Sijl's
        ("\rstarts with a carriage return", "\\x0dstarts with a carriage return"),
        ("feat: =ok in the middle", "feat: =ok in the middle"),
        ("a;=1+1;b", "a;=1+1;b"),  # kept whole by the quotes: see the next test
    ],
)
def test_text_a_spreadsheet_would_run_is_shown_as_text(tmp_path, subject, cell):
    header, row = table(report_csv(_one_commit(tmp_path, subject), "commits"))
    assert dict(zip(header, row, strict=True))["subject"] == cell


def _one_commit(tmp_path: Path, subject: str) -> Report:
    RepoBuilder(tmp_path / "repos" / "app").commit(subject, at="2026-05-04T10:00:00+02:00")
    return build_report(
        roots=[tmp_path / "repos"], paths=[], identities=IdentitySet.from_emails([ME.email]),
        window=REVIEW_PERIOD, git=GitRunner(), generated_on=date(2026, 10, 8),
    )  # fmt: skip


def split_like_a_spreadsheet(line: str, separators: str) -> list[str]:
    """How a spreadsheet told to split on any of `separators` reads one line: a quoted cell is
    kept whole (RFC 4180), an unquoted one is cut at every separator."""
    cells, cell, quoted, at = [], [], False, 0
    while at < len(line):
        char = line[at]
        if quoted and char == '"' and line[at + 1 : at + 2] == '"':
            cell.append('"')
            at += 1
        elif char == '"':
            quoted = not quoted
        elif char in separators and not quoted:
            cells.append("".join(cell))
            cell = []
        else:
            cell.append(char)
        at += 1
    return [*cells, "".join(cell)]


@pytest.mark.parametrize("subject", ["a;=1+1;b", "fix\t=1+1", "\t=1+1", "x;@SUM(A1);y"])
@pytest.mark.parametrize("separators", [",", ",;", ",;\t", ";"])
def test_a_separator_inside_a_cell_cannot_start_a_new_one(tmp_path, subject, separators):
    """A spreadsheet in a country that writes `1,5` splits a CSV on `;`, and LibreOffice by
    default on `,`, `;` and a tab: every cell is quoted, so none is cut in two, and the part after
    a separator never becomes a cell of its own that could start a formula (ADR 0012)."""
    text = report_csv(_one_commit(tmp_path, subject), "commits")
    expected = table(text)
    lines = text.removesuffix("\r\n").split("\r\n")
    if separators == ";":  # a program that splits only on ; sees each line as one cell
        assert all(len(split_like_a_spreadsheet(line, ";")) == 1 for line in lines)
        return
    assert [split_like_a_spreadsheet(line, separators) for line in lines] == expected


def test_one_leading_quote_is_always_sijls(tmp_path):
    """Removing one leading `'` from a cell gives the text back exactly, so a script can undo the
    rule; the JSON has the text as written."""
    subjects = ["=1+1", "'=1+1", "''x", "plain", " -x", "\t@y"]
    builder = RepoBuilder(tmp_path / "repos" / "app")
    for day, subject in enumerate(subjects, start=1):
        builder.commit(subject, at=f"2026-05-{day:02d}T10:00:00+02:00")
    report = build_report(
        roots=[tmp_path / "repos"], paths=[], identities=IdentitySet.from_emails([ME.email]),
        window=REVIEW_PERIOD, git=GitRunner(), generated_on=date(2026, 10, 8),
    )  # fmt: skip
    header, *rows = table(report_csv(report, "commits"))
    cells = [dict(zip(header, row, strict=True))["subject"] for row in rows]
    undone = {cell.removeprefix("'") for cell in cells}
    assert undone == set(subjects) and len(set(cells)) == len(subjects)


def test_a_folder_name_cannot_run_or_act_on_a_terminal(tmp_path):
    """A repository's folder name is text from disk: one starting a formula is shown as text,
    and an escape sequence as its code. (A name holding a newline is never read: discovery
    refuses it, and `_cell()` would show it as a code too.)"""
    name = "=1+1\x1b[2Japp"
    RepoBuilder(tmp_path / "repos" / name).commit("feat: one", at="2026-05-04T10:00:00+02:00")
    report = build_report(
        roots=[tmp_path / "repos"], paths=[], identities=IdentitySet.from_emails([ME.email]),
        window=REVIEW_PERIOD, git=GitRunner(), generated_on=date(2026, 10, 8),
    )  # fmt: skip
    text = report_csv(report, "commits")
    assert text.count("\r\n") == 2 and "\x1b" not in text  # a header and one row
    header, row = table(text)
    assert dict(zip(header, row, strict=True))["repository"] == "'=1+1\\x1b[2Japp"


def test_the_file_is_rfc_4180_utf8_without_a_byte_order_mark(built):
    _, report = built
    text = report_csv(report, "commits")
    assert not text.startswith("﻿") and text.endswith("\r\n")
    assert all(line.endswith("\r") for line in text.split("\n")[:-1])


def test_values_are_written_plainly(built):
    _, report = built
    header, *rows = table(report_csv(report, "deliveries"))
    cells = [dict(zip(header, row, strict=True)) for row in rows]
    assert {c["yours"] for c in cells} == {"true", "false"}  # booleans as words
    assert any(c["merged_by"] == "" for c in cells)  # null: an empty cell
    assert all(c["number"].isdigit() for c in cells)


@pytest.mark.parametrize("name", TABLES)
def test_the_golden_tables(built, name):
    root, report = built
    text = report_csv(report, name)
    for folder in {str(root.resolve()), str(root)}:
        text = text.replace(folder, "<tmp>")
    golden = GOLDEN / f"report_{name}.csv"
    if UPDATE:
        golden.write_bytes(text.encode("utf-8"))
    assert text.encode("utf-8") == golden.read_bytes(), (
        f"the {name} table changed: if on purpose, run UPDATE_GOLDEN=1 uv run pytest "
        "tests/test_export_csv.py and review the diff"
    )
    assert __version__ not in text  # nothing run-specific


# ------------------------------------------------------------------------------------ the CLI


@pytest.fixture
def where(tmp_path) -> list[str]:
    RepoBuilder(tmp_path / "repos" / "app").commit("feat: shipped", at="2026-05-04T10:00:00+02:00")
    (tmp_path / "repos" / "notes").mkdir()  # a caveat: not scanned
    return ["report", "--root", str(tmp_path / "repos"), "--author-email", ME.email, *PERIOD_ARGS]


def test_standard_output_is_only_the_table_and_the_caveats_go_to_the_error_stream(where):
    result = runner.invoke(app, [*where, "--format", "csv", "--table", "commits"])
    assert result.exit_code == 0, result.output
    header, row = table(result.stdout)
    assert header[:3] == ["repository", "path", "sha"] and row[0] == "app"
    assert "sijl: caveat: Not scanned: " in result.stderr


def test_the_table_is_written_to_out(where, tmp_path):
    target = tmp_path / "tickets.csv"
    result = runner.invoke(app, [*where, "--format", "csv", "--table", "tickets", "--out",
                                 str(target)])  # fmt: skip
    assert result.exit_code == 0, result.output
    assert result.stdout == "" and f"Wrote {target}" in result.stderr
    assert table(target.read_text(encoding="utf-8")) == [list(COLUMNS["tickets"])]


@pytest.mark.parametrize(
    ("more", "said"),
    [
        (["--format", "csv"], "--format csv needs --table commits, deliveries or tickets"),
        (["--format", "csv", "--table", "people"], "--table must be commits, deliveries or"),
        (["--table", "commits"], "--table works only with --format csv"),
        (["--format", "json", "--table", "commits"], "--table works only with --format csv"),
        (["--format", "csv", "--table", "commits", "--template", "x.j2"], "--template works"),
    ],
)
def test_a_missing_or_wrong_table_is_a_usage_error(where, more, said):
    result = runner.invoke(app, [*where, *more])
    assert result.exit_code == 2, result.output
    assert said in result.stderr and result.stdout == ""
