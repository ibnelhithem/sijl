# The report as data — `sijl report --format json` or `--format csv`

The Markdown report is written for people. When you want its numbers somewhere else — a
spreadsheet for your own review notes, a script that compares two periods, another tool — ask
for the same report as JSON, or one of its tables as CSV (see [CSV](#csv-one-table-at-a-time)):

```sh
sijl report --format json --out review.json
sijl report --format json --last 6m | python -m json.tool
sijl report --format csv --table commits --out commits.csv
```

It is the same report: the same repositories, period and identities, built once, so every
total equals the Markdown's. Like the report, it is made on your computer and sent nowhere.

## What is in it

One JSON object (its keys are written in alphabetical order). Its parts:

- **`schema_version`**, **`sijl_version`**, **`generated_on`** — which shape this is (see
  *Versions* below), which Sijl wrote it, and the day it was made.
- **`person`**, **`emails`**, **`period`**, **`roots`** — whose work, which addresses, which days
  (both included), which folders.
- **`totals`** — every headline number: commits, active days, repositories, deliveries, merges
  for others, breaking changes, tickets, the longest streak of weekdays, and more.
- **`months`**, **`kinds`**, **`categories`**, **`areas`** — the breakdowns. Every month of the
  period is listed, empty ones too; every kind and category, zeros too.
- **`repositories`** — each repository with counted commits, busiest first, with **every counted
  commit**: its full SHA, its author date (with the author's own UTC offset), its subject exactly
  as written, its kind, and its link when it has one.
- **`not_pushed`** — your commits on no remote branch, counted in no other number.
- **`deliveries`** — your merge requests and pull requests merged in the period, then the ones
  you merged for others: number, title, the day it was merged, who merged it (`null` for a
  GitHub squash merge, whose merger is not recorded), commits, tickets and link.
- **`tickets`** — your Jira projects, every ticket with its counts and link (when
  [`jira.base_url`](configuration.md#links-to-your-jira-jirabase_url) is set), and **every**
  prefix that looks like a project key but is not yours, every id refused as a ticket key, and
  the tickets named only by merge requests: where the Markdown names the first 10 of a list, the
  JSON lists all of it.
- **`quiet_repositories`**, **`not_scanned`**, **`not_searched`**, **`refreshed`** — what was read
  without a commit of yours, what was not read and why, and how old each remote's picture is.
- **`caveats`** — the report's *Caveats*, line by line, as Markdown exactly as the report prints
  them: everything the report left out and why, so nothing is lost on the way.

Not in it: *Highlights*, which the Markdown picks from the data above by a fixed rule.

### What it shows that the Markdown does not

The JSON is as private as the report it comes from, with two additions about **you**: the exact
time of each of your commits (the Markdown shows the day) and of your last `git fetch` in each
repository. About colleagues it shows no more than the Markdown: for a request they merged or
you merged for them, the day only — never the time or time zone of their merge — and no branch
names.

### How values are written

- Dates are ISO 8601: a commit's author date with its own offset (`2026-05-04T10:00:00+02:00`),
  days as `2026-05-04`, months as `2026-05`.
- SHAs are full (40 characters, or 64 for SHA-256 repositories).
- `null` means "none" or "not recorded", and each field's description says which.
- Text from your repositories — subjects, titles, folder names — is kept **exactly as
  written**. Anything a terminal would act on (escape sequences, invisible characters) is written
  as a `\uNNNN` escape, so printing the file is safe, and a JSON reader gives back the exact
  text. A folder name that is not UTF-8 is the one exception: its odd bytes come out as escapes
  of half a character (`\udcXX`), which Python reads back exactly but some other readers replace
  or refuse.
- Keys are sorted and indented by two spaces, so two files of the same report are the same, and
  a diff of two periods is readable.

### What works only with Markdown

`--template` and `--allow-template-links` lay out Markdown; with `--format json` or
`--format csv` they are a usage error (exit code 2). `--out` keeps every rule of the report (see
[Where `--out` writes](report.md#where---out-writes)); the data goes only to standard output or
to that file, and `Wrote …` to the error stream.

## CSV: one table at a time

A spreadsheet wants one table, so `--format csv` writes one, chosen with `--table`:

- **`commits`** — one row per counted commit, with its repository: `repository`, `path`, `sha`, `date`, `day`, `subject`, `kind`, `area`, `breaking`, `conventional`, `url`, `copies`, `delivered_via`, `squash_merge`.
- **`deliveries`** — one row per merge request or pull request, yours then the ones you merged
  for others: `repository`, `path`, `forge`, `number`, `ref`, `title`, `merge_sha`, `merged_on`, `yours`, `role`, `merged_by`, `squash`, `commits`, `your_commits`, `lines_added`, `lines_removed`, `lines_binary`, `tickets`, `url`.
- **`tickets`** — one row per ticket of your Jira projects: `key`, `commits`, `deliveries`, `first`, `last`, `url`.

The columns are the JSON's fields of that list, with the same names and meanings (see
[Every field](#every-field)): `lines_added` is `lines.added`, and a list such as `tickets` or
`copies` is one cell, its items separated by a space.

- **The file**: a header row, then the rows; UTF-8 without a byte order mark, every cell in
  double quotes (RFC 4180: a `"` inside is written `""`), lines ending in `\r\n`. If a
  spreadsheet shows accented letters wrongly, open the file through its import command and
  choose UTF-8 (in Excel: *Data* → *From Text/CSV*). The quotes keep a cell whole even where a
  spreadsheet splits on `;` or a tab rather than `,`.
- **Values**: an empty cell for `null`, `true` or `false` for a yes-or-no, dates as in the JSON.
  A spreadsheet may still turn some text into a date or a number of its own — a ticket key such
  as `DEC-12`, a SHA made only of digits: if one does, import the file and mark those columns
  as text.
- **Text a spreadsheet would run.** A cell that starts with `=`, `+`, `-` or `@` (also after
  spaces, and in their full-width forms `＝＋－＠`) or with a tab could be read as a formula — a
  commit subject such as `=HYPERLINK(…)` would become a link, or worse. Such a cell starts with
  `'` instead, which spreadsheets show as text: `'=HYPERLINK(…)`, `'-fixed the build`. A cell
  that already starts with `'` gets one more (`''quoted`), so a leading `'` is always Sijl's:
  remove one and you have the text as written. Nothing else is changed; the JSON has every text
  as written.
- **One line per cell.** Anything a terminal would act on, or that hides what a text is, is
  written as a visible code (`\x1b`, a carriage return as `\x0d`), as Sijl prints it
  everywhere.
- **The caveats** cannot fit in a table, so each goes to the error stream as a line
  `sijl: caveat: …`, and standard output holds only the table. Save them with
  `2> caveats.txt` if you keep the table.

`--table` works only with `--format csv`, and `--format csv` needs it: either mistake, or a table
name that is not one of the three, stops the command before anything is read (exit code 2).

## Versions

The JSON's shape is described by a [JSON Schema](https://json-schema.org/) that ships with Sijl
(`sijl/schemas/report.schema.json` in the installed package, and
[in the repository](../src/sijl/schemas/report.schema.json)). Every object lists all its fields,
and no other field may appear, so a file validates against the schema of the Sijl version that
wrote it.

The CSV columns follow the same rule: one is renamed, removed, moved or changed only when the
JSON's field is, with a raised `schema_version`; a new column is added at the end of its table.
A CSV file has no line for its version (a table has nowhere to put one): its columns are those
of the JSON's `schema_version` that the same Sijl writes (`sijl report --format json`), and the
CHANGELOG names every change to them.

**`schema_version`** says which shape a file has. It is `1` today, and the rule is the one
[`sijl identities --json`](identities.md) and [the template fields](template-fields.md) follow:

- a **new field** keeps `schema_version`: a program reading the JSON should ignore fields it
  does not know;
- a field **renamed, removed or given another type** raises it — and so does a field whose
  values are a fixed list (`role`, `squash`, `where`…) gaining or losing a value, since a
  program may expect only the values it knows — only in a major release of Sijl, with a line in
  the CHANGELOG naming the field.

So a script that checks `schema_version == 1` keeps working until a release says otherwise.

## Every field

Paths use `.` for a field inside an object and `[]` for each item of a list:
`deliveries[].merged_by` is the `merged_by` of every delivery.

<!-- generated from src/sijl/schemas/report.schema.json -->

| Field | Type | What it is |
|---|---|---|
| `schema_version` | always 1 | The shape of this JSON: raised only when a field is renamed, removed, given another type or new values (an enum). |
| `sijl_version` | string | The Sijl that wrote it. |
| `generated_on` | string | YYYY-MM-DD. |
| `person` | string | Whose work: `person.name` when set, else the name on most of the commits, else the first email. |
| `emails` | list | The addresses counted as yours, sorted. |
| `emails[]` | string | An address. |
| `period` | object | The period, both days included. |
| `period.start` | string | The first day, YYYY-MM-DD. |
| `period.end` | string | The last day, YYYY-MM-DD. |
| `period.description` | string | As the report words it: the days, then how it was chosen (`Q4 2026 to date`). |
| `roots` | list | The folders searched for repositories. |
| `roots[]` | string | A folder. |
| `totals` | object | The headline numbers, as the Markdown report shows them. |
| `totals.commits` | integer | Your counted commits: no merges, once across clones and copies. |
| `totals.active_days` | integer | Distinct days with a counted commit. |
| `totals.repositories` | integer | Repositories with counted commits. |
| `totals.repositories_scanned` | integer | Repositories whose history was read. |
| `totals.quiet_repositories` | integer | Repositories read with no counted commit. |
| `totals.not_pushed` | integer | Your commits on no remote branch: in no other number. |
| `totals.delivered` | integer | Your merge requests and pull requests merged in the period. |
| `totals.delivered_by_you` | integer | Of those, the ones you merged yourself. |
| `totals.delivered_squashed` | integer | Of those, GitHub squash merges: who merged is not recorded. |
| `totals.merged_for_others` | integer | Colleagues' requests you merged. |
| `totals.breaking` | integer | Counted commits marked as breaking changes. |
| `totals.non_conventional` | integer | Counted commits without a `prefix: `, counted as `other`. |
| `totals.tickets` | integer | Tickets of `jira.projects` named by your work. |
| `totals.with_ticket` | integer | Counted commits naming at least one of them. |
| `totals.longest_streak` | object | Consecutive weekdays with a commit, weekends neutral. |
| `totals.longest_streak.weekdays` | integer | How many weekdays. |
| `totals.longest_streak.first` | string or null | Its first day; null with no commit. |
| `totals.longest_streak.last` | string or null | Its last day; null with no commit. |
| `months` | list | Every month of the period up to the report's day, empty ones too. |
| `months[]` | object | A month. |
| `months[].month` | string | YYYY-MM. |
| `months[].commits` | integer | Counted commits in it. |
| `months[].active_days` | integer | Days with a counted commit in it. |
| `kinds` | list | Every kind, zeros included, in the report's order. |
| `kinds[]` | object | A kind. |
| `kinds[].kind` | string | feat, fix, docs, … or other. |
| `kinds[].commits` | integer | Counted commits of that kind. |
| `categories` | list | Every review category, zeros included. |
| `categories[]` | object | A category. |
| `categories[].category` | string | One of the fixed review categories: feature, fix, quality, docs, tooling or other. |
| `categories[].commits` | integer | Counted commits in it. |
| `areas` | list | Non-standard prefixes, most first, then by name. |
| `areas[]` | object | An area. |
| `areas[].area` | string | A non-standard prefix, as written (`ui`). |
| `areas[].commits` | integer | Counted commits with it. |
| `repositories` | list | The repositories with counted commits, busiest first. |
| `repositories[]` | object | A repository with counted commits. |
| `repositories[].name` | string | Its folder name. |
| `repositories[].path` | string | Its folder. |
| `repositories[].projects` | list | The GitHub or GitLab projects its commits link to. |
| `repositories[].projects[]` | object | A project. |
| `repositories[].projects[].label` | string | `host/group/project`. |
| `repositories[].projects[].url` | string | Its page. |
| `repositories[].commits` | list | Every counted commit, newest first. |
| `repositories[].commits[]` | object | A counted commit. |
| `repositories[].commits[].sha` | string | The full SHA. |
| `repositories[].commits[].date` | string | The author date, ISO 8601 with the author's own UTC offset. |
| `repositories[].commits[].day` | string | The author day, YYYY-MM-DD, in the author's own time zone. |
| `repositories[].commits[].subject` | string | The subject, exactly as written. |
| `repositories[].commits[].kind` | string | feat, fix, docs, … or other: what counts it in `kinds`. |
| `repositories[].commits[].area` | string or null | A non-standard prefix (`ui` in `ui: …`), counted in `areas`; null if none. |
| `repositories[].commits[].breaking` | boolean | `!` before the colon, or a BREAKING CHANGE footer. |
| `repositories[].commits[].conventional` | boolean | The subject had a `prefix: ` at all. |
| `repositories[].commits[].url` | string or null | The commit's page on GitHub or GitLab; null when it has none. |
| `repositories[].commits[].copies` | list | The SHAs of rebased or cherry-picked copies counted as this one. |
| `repositories[].commits[].copies[]` | string | A full SHA. |
| `repositories[].commits[].delivered_via` | string or null | The squash merge that delivered it (`#12`); null if none. |
| `repositories[].commits[].squash_merge` | boolean | It is a GitHub squash merge counted as code: its lines are on its delivery (`deliveries[]`, the same `merge_sha`). |
| `not_pushed` | list | Your commits on no remote branch, by repository, the most first: counted in no other number. |
| `not_pushed[]` | object | A repository with commits not pushed. |
| `not_pushed[].name` | string | Its folder name. |
| `not_pushed[].path` | string | Its folder. |
| `not_pushed[].commits` | list | Newest first. |
| `not_pushed[].commits[]` | object | A commit of yours on no remote branch. |
| `not_pushed[].commits[].sha` | string | The full SHA. |
| `not_pushed[].commits[].date` | string | The author date, ISO 8601 with the author's own UTC offset. |
| `not_pushed[].commits[].day` | string | The author day, YYYY-MM-DD. |
| `not_pushed[].commits[].subject` | string | The subject, exactly as written. |
| `not_pushed[].commits[].where` | one of `"local_branch"`, `"worktree"` | On a local branch, a tag or the main checkout, or only in a detached linked worktree (`--include-worktrees`). |
| `not_pushed[].commits[].copies` | list | The SHAs of rebased or cherry-picked copies counted as this one. |
| `not_pushed[].commits[].copies[]` | string | A full SHA. |
| `deliveries` | list | Yours first, then the ones you merged for others. |
| `deliveries[]` | object | A merge request or pull request merged in the period: yours, or one you merged for someone else. |
| `deliveries[].repository` | string | The repository's folder name. |
| `deliveries[].path` | string | The repository's folder. |
| `deliveries[].forge` | one of `"gitlab"`, `"github"` | A GitLab merge request or a GitHub pull request. |
| `deliveries[].number` | integer | Its number on the forge. |
| `deliveries[].ref` | string | As the forge writes it: `!42` on GitLab, `#12` on GitHub. |
| `deliveries[].title` | string | Its title, exactly as written; "" when the merge commit has none. |
| `deliveries[].merge_sha` | string | The merge commit (or the squash commit). |
| `deliveries[].merged_on` | string | The day it was merged, YYYY-MM-DD. |
| `deliveries[].yours` | boolean | You wrote it (true) or merged it for someone else (false). |
| `deliveries[].role` | one of `"author"`, `"merger"`, `"both"` | You wrote it, merged it, or both. |
| `deliveries[].merged_by` | one of `"you"`, `"colleague"`, `null` | Who merged it; null for a GitHub squash merge: not recorded. |
| `deliveries[].squash` | one of `"linked"`, `"promoted"`, `"unlinked"`, `null` | How a GitHub squash merge was counted; null for a merge. |
| `deliveries[].commits` | integer | The commits it merged, merge commits not counted; a GitHub squash merge counted as code (`promoted`, `unlinked`) is 1, the squash itself. |
| `deliveries[].your_commits` | integer | Of those, the ones you wrote; a squash merge `linked` to your commits: how many are linked to it. |
| `deliveries[].lines` | object or null | A squash merge counted as code: its lines; null otherwise, or when they could not be read. |
| `deliveries[].lines.added` | integer | Lines added. |
| `deliveries[].lines.removed` | integer | Lines removed. |
| `deliveries[].lines.binary` | integer | Binary files changed: they have no lines. |
| `deliveries[].tickets` | list | Keys of `jira.projects` in its branch, title and message, sorted. |
| `deliveries[].tickets[]` | string | `PROJ-123`. |
| `deliveries[].url` | string or null | Its page on GitHub or GitLab; null when it has none. |
| `tickets` | object | Tickets of `jira.projects`. |
| `tickets.projects` | list | `jira.projects`, sorted, each once. |
| `tickets.projects[]` | string | A project key. |
| `tickets.outside` | integer | Counted commits naming a key of a project not in `jira.projects`. |
| `tickets.refused` | list | Ids that only look like ticket keys (standards, versions, parts of longer ids), never counted as tickets; every one, most first. |
| `tickets.refused[]` | object | An id. |
| `tickets.refused[].id` | string | As written: `ISO-9001`, `UTF-8`. |
| `tickets.refused[].commits` | integer | Counted commits naming it. |
| `tickets.refused_commits` | integer | Counted commits naming at least one refused id. |
| `tickets.only_in_your_requests` | list | Tickets named only by your merge requests and pull requests, by no counted commit. |
| `tickets.only_in_your_requests[]` | string | `PROJ-123`. |
| `tickets.only_in_requests_for_others` | list | Tickets named only by requests you merged for colleagues: not counted as yours. |
| `tickets.only_in_requests_for_others[]` | string | `PROJ-123`. |
| `tickets.rows` | list | Every ticket of those projects your work names, as *Tickets* lists them. |
| `tickets.rows[]` | object | A ticket. |
| `tickets.rows[].key` | string | `PROJ-123`. |
| `tickets.rows[].commits` | integer | Counted commits naming it. |
| `tickets.rows[].deliveries` | integer | Your merge requests and pull requests naming it. |
| `tickets.rows[].first` | string | The first day it is named, YYYY-MM-DD. |
| `tickets.rows[].last` | string | The last day it is named, YYYY-MM-DD. |
| `tickets.rows[].url` | string or null | Its Jira page with `jira.base_url`; null without. |
| `tickets.suggestions` | list | Every ticket-shaped prefix not in `jira.projects`: none cut. |
| `tickets.suggestions[]` | object | A prefix. |
| `tickets.suggestions[].prefix` | string | `QA`: written like a project key. |
| `tickets.suggestions[].commits` | integer | Counted commits naming one of its keys. |
| `tickets.suggestions[].in_position` | integer | Of those, the ones naming it where tickets are written (a branch, a scope, a lead). |
| `tickets.suggestions[].example` | string | Its key named most, such as `QA-12`. |
| `quiet_repositories` | list | Repositories read with no counted commit, by name. |
| `quiet_repositories[]` | object | A repository. |
| `quiet_repositories[].name` | string | Its folder name. |
| `quiet_repositories[].path` | string | Its folder. |
| `not_scanned` | list | Repositories found but not read, and folders named with no repository inside, and why. |
| `not_scanned[]` | object | A folder and why it was not read or searched. |
| `not_scanned[].path` | string | The folder. |
| `not_scanned[].reason` | string | Why, in the words the report's Caveats use. |
| `not_searched` | list | Folders not searched, by rule (hidden, dependency and build folders). |
| `not_searched[]` | object | A folder and why it was not read or searched. |
| `not_searched[].path` | string | The folder. |
| `not_searched[].reason` | string | Why, in the words the report's Caveats use. |
| `refreshed` | list | When each repository read last refreshed its remote branches (`git fetch`). |
| `refreshed[]` | object | A repository read. |
| `refreshed[].name` | string | Its folder name. |
| `refreshed[].path` | string | Its folder. |
| `refreshed[].at` | string or null | ISO 8601 in UTC; null when unknown. |
| `refreshed[].unknown` | string or null | Why it is unknown; null when known. |
| `refreshed[].out_of_date` | boolean | Older than `scan.stale_after`, or unknown with remote branches. |
| `caveats` | list | The report's Caveats lines: what it left out and why. |
| `caveats[]` | string | A line, as Markdown, exactly as the report prints it. |
<!-- end of the generated list -->

## Related

- [The report — `sijl report`](report.md): what each section means.
- [Configuration](configuration.md): the settings the report reads.
