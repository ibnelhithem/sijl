# `tickets.py`: ticket keys, and the links to Jira

User pages: [`docs/report.md`](../../report.md#tickets) and
[`docs/configuration.md`](../../configuration.md#links-to-your-jira-jirabase_url). Issue #2
(links), [ADR 0008](../decisions/0008-jira-ticket-links.md). How keys are found and refused is described in the module's docstring; this page
covers what a change to the module must keep in mind.

## The links to Jira (issue #2, [ADR 0008](../decisions/0008-jira-ticket-links.md))

```
jira_base_url(text) → "https://jira.example.com" (checked, one last "/" dropped, host lower-cased)
ticket_url(base, key) → "<base>/browse/PROJ-123"
report.ticket_address(report, key) → that, or "" without jira.base_url
```

- **Checked once, where settings are read** (`config._PARSE`), so a wrong address stops the run
  before any repository is read (exit code 2). The message is always `BASE_URL_RULE`, never the
  value: an address with `user:password@` would otherwise be printed. `report.build_report()`
  keeps the checked form on `Report.jira_base_url`.
- **The address is a strict part of `report._LINK`**, the pattern every link Sijl builds must
  fit; `_link()` prints plain text for one that does not, so a looser check would silently
  drop every ticket's link. The host is `models.HOST_NAME` (lower-cased only after it matched,
  since `"\u212a".lower()` is an ASCII `k`), the port 1 to 5 digits (`_PORT`, checked before
  `int()`, which refuses more than 4300 digits with its own message), the path segments
  unreserved characters only (`_PATH`: no `%`, `+` or `;`) and never `.` or `..`, which a
  browser resolves to another page. `tests/test_jira_links.py` checks every accepted address
  against `_LINK`.
- **The key is checked again** (`_KEY_SHAPE`, the finder's own `_KEY`): only the finder's keys
  reach `ticket_url()`, so a refusal there is a bug, never a user's mistake. `\A` keeps the
  pattern linear under `search` (`tests/test_regex_budget.py`).
- **Only keys of `jira.projects` are linked**: `ticket_address()` is called for
  `insights.tickets.per_ticket` and the Highlights' tickets, which hold those keys only; a
  suggested prefix is never passed to it.
- **Templates get a whole link, not a bare address** (`tickets.rows[].link`,
  `highlights.tickets[].link`): the custom-template check renders a template again over masked
  values, so a link a template builds itself (`[{{ key }}]({{ url }})`) is always one Sijl did
  not build, and is refused. A link Sijl built is one value: masked whole. Its address is in
  `built_urls()` for the plain check of the real output.
- **The digest never sees it**: `digest.build()` reads the report's model, not the template
  context, so it keeps plain ids (`tests/test_jira_links.py` compares the two digests).
- **One place only.** 1.0.0 shipped an unused `remotes.ticket_url()` with looser rules (`+` in
  a path); it was removed with this change, and its tests' addresses moved to
  `tests/test_jira_links.py`.
