"""Ticket keys link to Jira when `jira.base_url` is set (issue #2): only an https address with no
user name, password, query or fragment is accepted, and a refusal never repeats the value (it
may hold a password). Only keys of `jira.projects` are linked; without the setting nothing
changes; the digest keeps ids."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from sijl.config import ConfigError
from sijl.digest import build
from sijl.git import GitRunner
from sijl.identity import IdentitySet
from sijl.render.markdown import CustomTemplate, render_report
from sijl.report import Report, build_report, render_markdown
from sijl.tickets import BASE_URL_RULE, jira_base_url, ticket_url
from tests.gitfactory import ME, REVIEW_PERIOD, RepoBuilder
from tests.test_config import load

JIRA = "https://jira.example.test"


@pytest.mark.parametrize(
    ("given", "kept"),
    [
        ("https://jira.example.test", JIRA),
        ("  https://Jira.Example.TEST/  ", JIRA),
        ("https://acme.example.test:8443/jira/", "https://acme.example.test:8443/jira"),
        ("", ""),
    ],
)
def test_an_https_address_is_kept_without_its_last_slash(given, kept):
    assert jira_base_url(given) == kept


@pytest.mark.parametrize(
    "given",
    [
        "http://jira.example.test",
        "https://alex:s3cret@jira.example.test",
        "https://alex@jira.example.test",
        "https://jira.example.test/?token=s3cret",
        "https://jira.example.test?",
        "https://jira.example.test/#s3cret",
        "https://",
        "https:///jira",
        "https://-jira.example.test",
        "https://jira.example.test:99999",
        "https://jira.example.test/a b",
        "https://jira.example.test/\x1b[2J",
        "https://jira.example.test/a\\b",
        "jira.example.test",
        "javascript:alert(1)",
    ],
)
def test_anything_else_is_refused_without_repeating_it(given):
    with pytest.raises(ValueError) as refused:
        jira_base_url(given)
    assert str(refused.value) == BASE_URL_RULE  # the rule, never the value


def test_the_setting_is_read_and_a_wrong_one_is_a_configuration_error_naming_it():
    assert load().settings.jira_base_url == ""
    assert load({"SIJL_JIRA_BASE_URL": JIRA}).settings.jira_base_url == JIRA
    with pytest.raises(ConfigError) as wrong:
        load({"SIJL_JIRA_BASE_URL": "https://alex:s3cret@jira.example.test"})
    assert "jira.base_url" in str(wrong.value) and "s3cret" not in str(wrong.value)


def test_a_ticket_links_to_its_browse_page():
    assert ticket_url(JIRA, "PROJ-123") == f"{JIRA}/browse/PROJ-123"


@pytest.fixture(scope="module")
def history(tmp_path_factory) -> Path:
    repo = RepoBuilder(tmp_path_factory.mktemp("jira") / "repos" / "app")
    for day in (4, 5, 6):
        repo.commit(f"feat(PROJ-123): step {day}", at=f"2026-05-0{day}T10:00:00+02:00")
    repo.commit("fix: OPS-7 the build", at="2026-05-07T10:00:00+02:00")  # a suggested prefix
    return repo.path.parent


def report_of(history: Path, base_url: str = "") -> Report:
    return build_report(
        roots=[history], paths=[], identities=IdentitySet.from_emails([ME.email]),
        window=REVIEW_PERIOD, git=GitRunner(), generated_on=date(2026, 10, 8),
        jira_projects=["PROJ"], jira_base_url=base_url,
    )  # fmt: skip


def test_tickets_and_highlights_link_to_jira_and_a_suggested_prefix_never_does(history):
    text = render_markdown(report_of(history, JIRA))
    link = f"[PROJ-123]({JIRA}/browse/PROJ-123)"
    assert f"| {link} | 3 |" in text  # Tickets
    assert f"  - {link} — " in text  # Highlights
    assert "OPS-7" in text and "/browse/OPS" not in text


def test_without_the_setting_the_report_is_the_same_byte_for_byte(history):
    assert render_markdown(report_of(history)) == render_markdown(report_of(history, ""))
    assert "/browse/" not in render_markdown(report_of(history))


def test_a_custom_template_may_print_the_ticket_links_without_allowing_links(history):
    source = "{% for t in tickets.rows %}{{ t.link }}\n{% endfor %}"
    text = render_report(report_of(history, JIRA), CustomTemplate(source, "mine.md.j2")).text
    assert text.startswith(f"[PROJ-123]({JIRA}/browse/PROJ-123)\n")


def test_the_digest_keeps_ids_not_links(history):
    with_links = build(report_of(history, JIRA))
    without = build(report_of(history))
    assert with_links.text == without.text and "/browse/" not in with_links.text
