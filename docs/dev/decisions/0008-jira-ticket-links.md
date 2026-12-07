# 0008. Ticket links come whole from Sijl, built from an address no looser than its own links

**Status:** proposed
**Date:** 2026-12-06
**Issue:** #2

## Context

`jira.base_url` (issue #2) lets *Tickets* and *Highlights* link `PROJ-123` to
`<base_url>/browse/PROJ-123`. Three forces constrain how:

- **The address is the user's own text and may hold a secret.** People paste addresses with
  `alex:token@`, `?token=…` or a fragment. A refusal that repeats the value would print it to
  the terminal and to CI logs.
- **Every link Sijl writes passes one pattern**, `report._LINK` (a lower-case host, a port of 1
  to 5 digits, path segments of `[A-Za-z0-9._~%-]`). `_link()` prints plain text for an address
  that does not fit, without a word. The first check of #2 was looser than `_LINK` in two
  places, found in review on synthetic values: `https://jira.example.test:000443` (port 443,
  six digits) was accepted, and every ticket then printed as a bare `PROJ-3`, in the built-in
  report and in a custom template. A port of 5000 digits made `int()` raise Python's own
  message ("Exceeds the limit (4300 digits)…") instead of the rule.
- **A custom template may print only the links Sijl built** (`render/safety.py`). The check
  renders the template a second time over masked values, every text becoming `x`, and refuses
  any link in that output. A template that writes `[{{ t.key }}]({{ t.url }})` produces a link
  in the masked output too, so it is refused even when the address is one Sijl built
  (`tests/test_jira_links.py` showed this before the field was changed).

1.0.0 also shipped `remotes.ticket_url()`, written for this feature but never called, with
other rules: it refused `.` and `..` path segments, which the first check of #2 accepted, and
accepted `+` in a path, which `_LINK` refuses.

## Decision

1. **One check, at the settings**: `tickets.jira_base_url()` runs where every setting is
   parsed (`config._PARSE`), so a wrong address stops the run (exit code 2) before any
   repository is read. Its only message is `BASE_URL_RULE`, which names the rule and never the
   value.
2. **The accepted addresses are a strict part of `_LINK`**: ASCII only; `https://`, then a
   host matching `models.HOST_NAME` (lower-cased after it matched); an optional port of 1 to 5
   digits, from 1 to 65535, its length checked before `int()`; path segments of unreserved
   characters only (`[A-Za-z0-9._~-]`), never `.` or `..`; one last `/` dropped. A test builds a
   link from every accepted address and checks it against `_LINK`.
3. **`ticket_url(base, key)` checks the key again** against the ticket finder's own key shape
   (`_KEY`, anchored with `\A`). Only the finder's keys reach it, so a refusal is a bug.
4. **Templates get a whole link**, `tickets.rows[].link` and `highlights.tickets[].link`
   (Markdown, or none without the setting), not a bare address. The masked render replaces the
   whole value, so no link appears in it; the real address is in `built_urls()` for the check
   of the real output. Both fields were added in context version 1, since 1.1.0 (ADR 0007).
5. **`remotes.ticket_url()` is removed**, and its tests' addresses join
   `tests/test_jira_links.py`.

## Alternatives considered

- **Accept what `_LINK` accepts, `%` included.** Rejected: `%` alone or `%zz` is no escape, and
  `%2F..` leaves it to the server whether a segment is `..`. A Jira under a path with
  percent-encoded characters is unusual, and refusing `%` keeps the rule one sentence long.
- **Check with `urllib.parse.urlsplit`.** Rejected: it takes `https://a\b/x` and
  `https://a b/x` as hosts `a\b` and `a b`, and an empty port as none, and its port error
  quotes the value ("Port could not be cast to integer value as 'abc'"), all checked on
  Python 3.12. A regular expression per part says exactly what is allowed
  and is checked for linear time by `tests/test_regex_budget.py`.
- **Keep `remotes.ticket_url()` next to the new check.** Rejected: two checks of one address
  had already drifted apart, each accepting what the other refused. One check, in the module
  that builds the link and run once where settings are read, cannot drift, and gives the
  "exit 2, names the key" behaviour every other setting has.
- **A bare `url` field for templates.** Rejected: any template using it builds a link the
  masked render shows, so the field could never be used without `--allow-template-links`,
  which also lets every other link through.
- **Print a warning when `_link()` falls back to plain text.** Rejected as the fix for this
  case: an address that is accepted must make working links. A warning would only describe a
  fault the check can prevent.

## Consequences

- The check refuses some real addresses: a Jira under a path with `+`, `%` or `;`. The
  message says which characters are allowed; widening the rule means widening `_LINK` first,
  then this check, and the test against `_LINK` keeps the two in step.
- If another output links tickets (the JSON export, #5, say), it calls `ticket_url()` with a
  key the finder read and the checked address on `Report.jira_base_url`; nothing checks again.
- A future change to `_LINK` must keep every address `jira_base_url()` accepts, or narrow this
  check in the same change: `test_every_accepted_address_makes_links_the_report_keeps` fails
  otherwise.
- The digest (`sijl digest`, and what `sijl ask` sends) keeps plain ticket ids: links are
  for people reading the report, not for an AI.
