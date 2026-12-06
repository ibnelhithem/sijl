# `tickets.py`: ticket keys, and the links to Jira

User pages: [`docs/report.md`](../../report.md#tickets) and
[`docs/configuration.md`](../../configuration.md#links-to-your-jira-jirabase_url). Issues #2
(links). How keys are found and refused is described in the module's docstring; this page
covers what a change to the module must keep in mind.

## The links to Jira (issue #2)

```
jira_base_url(text) → "https://jira.example.com" (checked, last "/" dropped, host lower-cased)
ticket_url(base, key) → "<base>/browse/PROJ-123"
report.ticket_address(report, key) → that, or "" without jira.base_url
```

- **Checked once, where settings are read** (`config._PARSE`), so a wrong address stops the run
  before any repository is read (exit code 2). The message is always `BASE_URL_RULE`, never the
  value: an address with `user:password@` would otherwise be printed. `report.build_report()`
  keeps the checked form on `Report.jira_base_url`.
- **The address must fit `report._LINK`**, the pattern every link Sijl builds passes: a
  lower-case host, an optional port, path segments of `[A-Za-z0-9._~%-]`. `_HOST` and `_PATH`
  hold the same characters, so `_link()` never drops a ticket's link to plain text.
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
