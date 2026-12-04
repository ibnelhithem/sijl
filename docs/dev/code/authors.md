# `authors.py` — the listing of `sijl identities`

User page: [`docs/identities.md`](../../identities.md). Issue #1 (decisions D1, D2, D3, D8, D9 of
[ADR 0005](../decisions/0005-sijl-identities.md)). `Listing.repos` (every repository found, read
or not: `report.build_listing()` fills it from discovery) lets `--add` refuse a config file
inside one ([`configedit.py`](configedit.md)).

## What it does

`authors.py` turns a `Collection` (from `collect.py` and `normalize.py`) into one row per author
address, and prints those rows as text or JSON. It reads no git at all: every rule is tested with
`tests/gitfactory.raw_commit()` and a hand-built `Collection` (`tests/test_authors.py`,
`tests/test_authors_listing.py`).

```
discover → counted(EVERYONE) → user_email per repository → authors.listing() → text / JSON
 repos      collect + collapse   collect.user_email()        rows, in order     render_listing()
            (report.py)          (report.build_listing())                       listing_json()
```

- `rows(collection, configured, user_email)` groups the commits into `Row`s, one per address.
- `listing(...)` adds what [`suggest.py`](suggest.md) finds on each row (`Row.evidence`,
  `Row.look_alike`), orders the rows and keeps the period, the configured addresses, git's
  `user.email` addresses and what was not scanned: a `Listing`.
- `listing_data()` / `listing_json()` and `render_listing()` both read one `Listing`, so the text
  cannot show a number the JSON lacks.

`identity.py` decides who *you* are (`IdentitySet`); `authors.py` lists *everyone*. The names
differ on purpose, so the two are never confused.

## Why it is built this way

### The counting is shared, not copied (D1)

The listing promises: add this address and the report's total grows by exactly "adding it
adds". That only holds if both commands count with the same code. `collect()` used to take an
`IdentitySet` and filter while reading. It now takes a `Matcher` (`identity.py`), a protocol
with one method, `matches(commit)`:

- `report` passes your `IdentitySet`, as before (the golden report test is unchanged);
- `sijl identities` passes `EVERYONE`, which lets every author through.

Every rule after the filter — the period by author day, no merge commits, one clone per commit
(the best reached), *Not pushed yet* apart, the lookback kept apart — then applies to every
author unchanged. `report.counted()` is the one place that runs `collect()` and then
`normalize.collapse()` (rebased and cherry-picked copies); `build_report()` and
`build_listing()` both start from it.

The cost: `reach_of()` gets every author's SHAs instead of yours. It still makes at most three
`rev-list` calls per repository (the SHAs go on stdin), and `collapse()` groups by a key, so the
extra work grows with the number of commits, not with the number of authors.

GitHub squash merges are linked by the report only (`squash.link_squashes()`, after
`counted()`). The listing cannot link them: linking needs to know whose commits are whose, which
is the question the listing answers. The user docs name it, and the `.mailmap` cases under
*Gotchas*, as the known differences.

### One row is one address as written (D2)

The row key is `author_email_raw.casefold()`, the same rule `IdentitySet` matches with. Every
commit is in exactly one row, so the rows add up to the total
(`test_every_commit_is_in_exactly_one_row`). Names are shown with counts and never used to group.
The address after `.mailmap` is shown beside the row, per repository where it differs.

### "Adding it adds" follows `IdentitySet.matches`, which checks two addresses

`IdentitySet.matches()` is true when the address as written **or** the one after `.mailmap` is
configured. So:

- `already_counted`: the row's commits the configured addresses match now (for instance an old
  laptop's commits that a `.mailmap` maps onto your configured work address);
- `would_add`: every counted commit not matched yet whose address as written **or after
  `.mailmap`** is this row's address. It can be larger than the row: adding your work address
  also counts the old laptop's commits that a `.mailmap` maps onto it.
  `adds_through_mailmap` says how many of `would_add` come that way, so the text can explain the
  gap.

`_adds()` computes all of them in one pass over the counted commits: each commit not matched
yet adds 1 under each of its (at most two) addresses. A set makes a commit whose two addresses
are the same count once. The numbers of two rows can overlap, so they do not add up; each is
"this address alone", which is what the tests check against `build_report()`
(`tests/test_authors_counting.py`, the key test of D1).

### git's `user.email` marks a row, never counts it (D3)

`collect.user_email()` asks `git config --null --get user.email` in each repository read: asked,
never parsed, so `includeIf` and every scope count the way git reads them. Exit code 1 means not
set and gives `""`; any other git error is raised. The mark counts the repositories per address
(`Row.user_email_in`). A `user.email` with no row is kept in `Listing.user_email`, so the text can
say it has no commits in the period.

## The command (`cli.py`)

- `identities` reads the same flags as `report` (`_scan_flags()`), minus `--out`, `--template`
  and `--jira-project`, plus `--all-time` and `--json`.
- No configured address is not an error here: `IdentitySet.from_emails()` still refuses an empty
  set, for `report`; the command catches that and passes `None`.
- `--all-time` is a flag, not a setting. The command turns it into `since = "1970-01-01"` and
  `until` = today before `load_settings()`, so it replaces the period of the config file or the
  environment like any flag. `until` matters: `since` and `until` are one choice, so a lower
  layer's `until` would otherwise complete the flag's `since`. Combined with another period flag
  (`--until` included), `--all-time` is refused first, with the sentence
  `config.period_conflict()` builds for two flags.
- `_window()` (taken out of `_summary()`, unchanged for `report`) turns the settings into a
  period; with `all_time=True` its error also names `--all-time`.
- The command name is the longest, so click's command list is wider and it would cut a one-line
  help longer than 64 characters with "...". `repos`, `ask` and `identities` therefore set a
  short `short_help`; their full docstrings are unchanged.

## Gotchas

- **Keep git out of `authors.py`.** Anything that needs git goes in `collect.py` (a read per
  repository) or `report.build_listing()` (the order of the steps).
- **Two clones with different `.mailmap` files.** `collect()` keeps one copy of a commit, from the
  best-reached clone (the first on a tie). With `EVERYONE` both clones keep it, so the copy kept
  can be the clone whose `.mailmap` does not map it, while `report` (filtering first) only ever
  saw the clone where it matched. The listing's split can then differ from the report's. Rare
  (it needs two checkouts with different `.mailmap` files) and named in the user docs. The same
  root cause works inside one clone: `normalize.collapse()` keeps one of two copies that share a
  copy key (address as written, author time, subject); a name-specific `.mailmap` line can map
  one copy and not the other. An exact fix needs, per SHA, each clone's raw and mapped address,
  reach and remote: more than `Collection` keeps.
- **Empty addresses and unused configured addresses.** An empty author address (`<>`) gets a
  row so the rows add up, with `would_add` 0: `IdentitySet.from_emails()` drops empty strings.
  A configured address with no row is printed under Configured as "no commits in this period"
  (`render_listing()`), so the text holds what the JSON's `configured` holds.
- **A merge has no reach.** Merges are counted by SHA per address (`_Found.merges`), so a merge
  found in two clones is one merge.
- **Output safety.** Every text line goes through `text.printable()`, the JSON through
  `text.json_text()`; `tests/test_authors_listing.py` prints a name carrying OSC 52 and a
  clear-screen sequence.
- **JSON stability.** `SCHEMA_VERSION` is 1. A new field keeps it; a renamed, removed or
  re-meant field raises it, with a changelog line.
