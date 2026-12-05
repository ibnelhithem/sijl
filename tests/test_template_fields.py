"""The fields a report template can read are a public interface (issue #7, ADR 0007).

A full report's context holds exactly the paths `render/fields.py` registers, each of the kind
it says; a path that leaves the committed snapshot needs a raised `CONTEXT_VERSION` and a
`CHANGED` entry; `docs/template-fields.md` is generated from the registry; a template reads
`{{ context_version }}`, and a renamed or removed field says what it became.

When the fields change on purpose, update the snapshot and review its diff like code:

    UPDATE_GOLDEN=1 uv run pytest tests/test_template_fields.py
"""

from __future__ import annotations

import os
from datetime import date
from pathlib import Path

import pytest

from sijl.git import GitRunner
from sijl.render import fields as registry
from sijl.render.context import context
from sijl.render.fields import (
    CHANGED,
    CONTEXT_VERSION,
    FIELDS,
    OR_NONE,
    kind,
    page,
    paths,
)
from sijl.render.markdown import CustomTemplate, render_report
from sijl.render.safety import TemplateProblem
from sijl.report import Report, build_report
from tests.gitfactory import REVIEW_PERIOD
from tests.test_report_golden import MINE, scenario

ROOT = Path(__file__).parent.parent
SNAPSHOT = Path(__file__).parent / "golden" / "template_fields.txt"
UPDATE = os.environ.get("UPDATE_GOLDEN") == "1"
BEGIN, END = (
    "<!-- generated from src/sijl/render/fields.py -->",
    "<!-- end of the generated list -->",
)


@pytest.fixture(scope="module")
def full(tmp_path_factory) -> Report:
    """The golden report's history: every section has something in it."""
    root = tmp_path_factory.mktemp("fields")
    scenario(root)
    return build_report(
        roots=[root / "repos"], paths=[], identities=MINE, window=REVIEW_PERIOD,
        git=GitRunner(), generated_on=date(2026, 10, 8), jira_projects=["PROJ"],
    )  # fmt: skip


def rendered(report: Report, source: str) -> str:
    return render_report(report, CustomTemplate(source, "mine.md.j2")).text


def test_the_context_holds_exactly_the_registered_fields_each_of_its_kind(full):
    found: dict[str, set[str]] = {}
    for path, value in paths(context(full)):
        found.setdefault(path, set()).add(kind(value))
    assert sorted(found) == sorted(FIELDS), (
        "the template fields changed: register a new one in src/sijl/render/fields.py with the "
        "version it is added in; renaming or removing one needs a raised CONTEXT_VERSION and a "
        "CHANGED entry"
    )
    for path, kinds in found.items():
        what = FIELDS[path][0]
        allowed = {what.removesuffix(OR_NONE)} | ({"none"} if what.endswith(OR_NONE) else set())
        assert kinds <= allowed, (path, kinds, what)


def _snapshot() -> str:
    lines = [f"context_version {CONTEXT_VERSION}"]
    lines += [f"{path}\t{what}\t{since}" for path, (what, since) in FIELDS.items()]
    return "\n".join(lines) + "\n"


def test_a_field_leaves_only_with_a_raised_version_and_its_replacement_named():
    before = SNAPSHOT.read_text(encoding="utf-8").splitlines()
    was = int(before[0].removeprefix("context_version "))
    old = {line.split("\t")[0]: tuple(line.split("\t")[1:]) for line in before[1:]}
    gone = [p for p in old if p not in FIELDS or FIELDS[p][0] != old[p][0]]  # removed, re-meant
    for path in gone:
        assert was < CONTEXT_VERSION, f"{path} changed: raise CONTEXT_VERSION"
        assert path in CHANGED and was < CHANGED[path][1] <= CONTEXT_VERSION, path
    for path in set(old) & set(FIELDS):
        assert FIELDS[path][1] == old[path][1], f"{path}: the version it was added in is history"
    if UPDATE:
        SNAPSHOT.write_text(_snapshot(), encoding="utf-8")
    assert SNAPSHOT.read_text(encoding="utf-8") == _snapshot(), (
        "the registry changed: run UPDATE_GOLDEN=1 uv run pytest tests/test_template_fields.py "
        "and review the diff of tests/golden/template_fields.txt"
    )


def test_the_docs_list_every_field_exactly_as_registered():
    text = (ROOT / "docs" / "template-fields.md").read_text(encoding="utf-8")
    listed = text.split(BEGIN, 1)[1].split(END, 1)[0]
    assert listed == "\n\n" + page() + "\n", "regenerate docs/template-fields.md from page()"


def test_every_changed_field_is_in_the_changelog():
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    for path, (replacement, _) in CHANGED.items():
        assert f"`{path}`" in changelog, path
        if replacement:
            assert f"`{replacement}`" in changelog, replacement


def test_a_template_reads_the_context_version(full):
    assert rendered(full, "v{{ context_version }}\n").startswith(f"v{CONTEXT_VERSION}\n")


@pytest.mark.parametrize(
    ("source", "said"),
    [
        ("{{ totals.total }}", "'total' was renamed to 'totals.commits' in context version 2"),
        ("{{ who }}", "'who' was renamed to 'person' in context version 2"),
        (
            "{% for repo in repositories %}{{ repo.label }}{% endfor %}",
            "'label' was removed in context version 2 (see the CHANGELOG)",
        ),
    ],
)
def test_a_renamed_or_removed_field_says_what_it_became(full, monkeypatch, source, said):
    monkeypatch.setattr(
        registry,
        "CHANGED",
        {
            "totals.total": ("totals.commits", 2),
            "who": ("person", 2),
            "repositories[].label": ("", 2),
        },
    )
    with pytest.raises(TemplateProblem) as problem:
        rendered(full, source + "\n")
    assert said in problem.value.message


def test_a_field_that_never_was_still_gets_the_suggestion(full):
    with pytest.raises(TemplateProblem) as problem:
        rendered(full, "{{ totals.comits }}\n")
    assert "'comits' is not a field here — did you mean 'commits'?" in problem.value.message


def test_a_template_cannot_read_where_a_group_sits(full):
    """The path each View learns for the messages is not a field."""
    with pytest.raises(TemplateProblem):
        rendered(full, "{{ totals._path }}\n")
