"""Ticket keys link to Jira when `jira.base_url` is set (issue #2): only a plain https address is
accepted (no user name, password, query or fragment; a path of plain segments, no `.` or `..`),
and a refusal never repeats the value (it may hold a password). Every accepted address makes
links `report._LINK` takes, so a ticket never falls back to plain text. Only keys of
`jira.projects` are linked; without the setting nothing changes; the digest keeps ids."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest
from typer.testing import CliRunner

from sijl.cli import app
from sijl.config import ConfigError
from sijl.digest import build
from sijl.git import GitRunner
from sijl.identity import IdentitySet
from sijl.render.markdown import CustomTemplate, render_report
from sijl.report import _LINK, Report, build_report, render_markdown
from sijl.tickets import BASE_URL_RULE, jira_base_url, ticket_url
from tests.gitfactory import ME, REVIEW_PERIOD, RepoBuilder
from tests.test_config import load

JIRA = "https://jira.example.test"
ACCEPTED = [
    ("https://jira.example.test", JIRA),
    ("  https://Jira.Example.TEST/  ", JIRA),
    ("https://acme.example.test:8443/jira/", "https://acme.example.test:8443/jira"),
    ("https://jira_1.example.test/a~b/c-d.e_f", "https://jira_1.example.test/a~b/c-d.e_f"),
    ("https://acme.example.test:1/x...y", "https://acme.example.test:1/x...y"),
]


@pytest.mark.parametrize(("given", "kept"), [*ACCEPTED, ("", "")])
def test_an_https_address_is_kept_without_its_last_slash(given, kept):
    assert jira_base_url(given) == kept


@pytest.mark.parametrize(("given", "kept"), ACCEPTED)
def test_every_accepted_address_makes_links_the_report_keeps(given, kept):
    """`report._link()` prints plain text for an address `_LINK` refuses: an accepted base that
    did not fit would silently drop every ticket's link."""
    assert _LINK.fullmatch(ticket_url(jira_base_url(given), "PROJ_SUB-1"))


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
        "https://jira.example.test:000443",  # 443, but `_LINK` takes five digits at most
        pytest.param("https://jira.example.test:" + "4" * 5000, id="more digits than int() reads"),
        "https://jira.example.test:0",
        "https://jira.example.test:",
        "https://jira.example.test/..",
        "https://jira.example.test/../x",
        "https://jira.example.test/./browse",
        "https://jira.example.test/%2F..",
        "https://jira.example.test/%",
        "https://jira.example.test/a+b",
        "https://jira.example.test/a;b",
        "https://jira.example.test/a)b",
        "https://jira.example.test//",
        "https://\u212aira.example.test",  # the Kelvin sign: lower-cased, an ASCII "k"
        "HTTPS://jira.example.test",
        "https://.jira.example.test",
        "https://jira.example.test/a b",
        "https://jira.example.test/\x1b[2J",
        "https://jira.example.test/a\\b",
        "jira.example.test",
        "//jira.example.test",
        "/browse",
        "javascript:alert(1)",
        "data:text/html,x",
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


def test_a_wrong_setting_stops_the_report_with_exit_2_and_never_prints_it(tmp_path):
    result = CliRunner().invoke(
        app, ["report", "--root", str(tmp_path), "--author-email", ME.email],
        env={"SIJL_JIRA_BASE_URL": "https://alex:s3cret@jira.example.test"},
    )  # fmt: skip
    assert result.exit_code == 2, result.output
    assert "jira.base_url" in result.output and "s3cret" not in result.output


def test_a_ticket_links_to_its_browse_page():
    assert ticket_url(JIRA, "PROJ-123") == f"{JIRA}/browse/PROJ-123"
    assert ticket_url(JIRA, "PROJ_SUB-7") == f"{JIRA}/browse/PROJ_SUB-7"


@pytest.mark.parametrize("key", ["proj-1", "PROJ-", "PROJ-1)", "-1", "PROJ-1/../x", "P-1"])
def test_only_a_ticket_key_is_put_in_a_link(key):
    with pytest.raises(ValueError):
        ticket_url(JIRA, key)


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


def test_the_links_are_the_only_difference_the_setting_makes(history):
    """Without the setting nothing is linked; with it, only the project's keys become links."""
    plain = render_markdown(report_of(history))
    linked = render_markdown(report_of(history, JIRA))
    assert "/browse/" not in plain and linked != plain
    assert linked.replace(f"[PROJ-123]({JIRA}/browse/PROJ-123)", "PROJ-123") == plain


def test_a_custom_template_may_print_the_ticket_links_without_allowing_links(history):
    source = "{% for t in tickets.rows %}{{ t.link }}\n{% endfor %}"
    text = render_report(report_of(history, JIRA), CustomTemplate(source, "mine.md.j2")).text
    assert text.startswith(f"[PROJ-123]({JIRA}/browse/PROJ-123)\n")


def test_the_digest_keeps_ids_not_links(history):
    with_links = build(report_of(history, JIRA))
    without = build(report_of(history))
    assert with_links.text == without.text and "/browse/" not in with_links.text
