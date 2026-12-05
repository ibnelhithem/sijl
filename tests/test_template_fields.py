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
import tomllib
from datetime import date
from pathlib import Path

import pytest

from sijl.git import GitRunner
from sijl.identity import IdentitySet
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
def history(tmp_path_factory) -> Path:
    """The golden report's history: every section has something in it."""
    root = tmp_path_factory.mktemp("fields")
    scenario(root)
    return root / "repos"


def built(repos: Path, identities: IdentitySet) -> Report:
    return build_report(
        roots=[repos], paths=[], identities=identities, window=REVIEW_PERIOD,
        git=GitRunner(), generated_on=date(2026, 10, 8), jira_projects=["PROJ"],
    )  # fmt: skip


@pytest.fixture(scope="module")
def full(history) -> Report:
    return built(history, MINE)


@pytest.fixture(scope="module")
def empty(history) -> Report:
    """The same history, for someone with no commit in it: the optional fields are none."""
    return built(history, IdentitySet.from_emails(["nobody@example.test"]))


def walked(report: Report) -> dict[str, set[str]]:
    found: dict[str, set[str]] = {}
    for path, value in paths(context(report)):
        found.setdefault(path, set()).add(kind(value))
    return found


def rendered(report: Report, source: str) -> str:
    return render_report(report, CustomTemplate(source, "mine.md.j2")).text


def test_the_context_holds_exactly_the_registered_fields(full):
    differ = sorted(set(walked(full)) ^ set(FIELDS))
    assert not differ, (
        f"these paths are in the context or in FIELDS, not both: {differ}. Register a new field "
        "in src/sijl/render/fields.py with the release it ships in; renaming or removing one "
        "needs a raised CONTEXT_VERSION and a CHANGED entry; a path missing from the context "
        "may mean tests/test_report_golden.scenario() lost what showed it"
    )


@pytest.mark.parametrize("which", ["full", "empty"])
def test_every_value_is_of_its_registered_kind_in_a_full_and_an_empty_report(which, request):
    """The empty report is where "…, or none" fields are none: a field that can be none and is
    not registered so fails here."""
    for path, kinds in walked(request.getfixturevalue(which)).items():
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
    for path in old:
        if path not in FIELDS:  # renamed or removed
            assert was < CONTEXT_VERSION, f"{path} left: raise CONTEXT_VERSION"
            assert path in CHANGED and was < CHANGED[path][1] <= CONTEXT_VERSION, path
        elif FIELDS[path][0] != old[path][0]:  # the same name, another kind
            assert was < CONTEXT_VERSION, f"{path} changed kind: raise CONTEXT_VERSION"
        else:
            assert FIELDS[path][1] == old[path][1], f"{path}: when it was added is history"
    for path in FIELDS.keys() - old.keys():
        assert _release(FIELDS[path][1]) > _release(_current()), (
            f"{path} is new: it ships in a release after {_current()}"
        )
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


def _release(text: str) -> tuple[int, ...]:
    return tuple(int(part) for part in text.split("."))


def _current() -> str:
    """The version pyproject.toml names: the last release, or the one being made."""
    return tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"][
        "version"
    ]


def test_a_changed_fields_replacement_is_a_field():
    for path, (replacement, _) in CHANGED.items():
        assert replacement == "" or replacement in FIELDS, (path, replacement)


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
