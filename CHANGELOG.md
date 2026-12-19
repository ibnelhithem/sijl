# Changelog

Every notable change to Sijl, newest first. The format follows
[Keep a Changelog 1.1.0](https://keepachangelog.com/en/1.1.0/) and Sijl uses
[Semantic Versioning](https://semver.org/spec/v2.0.0.html): each release is the git tag
`v<version>`, and `sijl --version` prints that same version.

New entries go under **[Unreleased]**; a release moves them under the new version's heading.

## [Unreleased]

## [1.1.0] - 2026-12-18

### Added

- `sijl identities` lists every author address in your repositories, with its commits in the period and what adding it to `identity.emails` would add to your report, counted the way `sijl report` counts. It works before any address is configured, marks the address git commits with (`user.email`), and prints `--json` too. `--all-time` reads the whole history.
- `sijl identities` suggests the addresses that are probably yours, each with its evidence: your git's `user.email`, a `.mailmap` that ties it to one of yours, the same GitHub or GitLab noreply account, GitHub squash merges of your commits, or a name you commit with. An address with only a name like yours is shown as "not you" and never suggested. A suggestion is never counted until you add the address. In `--json`, rows gain `evidence` and `not_you`, `marks` gains the values `probably_yours` and `not_you`, and the object gains `your_names_left_out` (`schema_version` stays 1).
- Ticket keys link to Jira: set `jira.base_url` (or `SIJL_JIRA_BASE_URL`) to your Jira's `https://` address, and every ticket of `jira.projects` in *Tickets* and *Highlights* links to `<address>/browse/PROJ-123`. Sijl never contacts Jira, suggested prefixes are never linked, and the digest keeps plain ids. Only a plain address is accepted (a host, an optional port and a path of letters, digits and `.` `_` `~` `-`); one with a user name, a password, a query or a fragment stops the run without printing it. Templates gain `tickets.rows[].link` and `highlights.tickets[].link`.
- Your own `--template` can read `{{ context_version }}`, the version of the fields a template can read (1). [docs/template-fields.md](docs/template-fields.md) lists every field with its kind and the version that added it. A field is renamed, removed or changed in kind only in a major release, which raises the version, and a template using a renamed or removed field stops with the new name.
- The report's *Caveats* says how long ago the remote branches it read were last refreshed (`git fetch`), and names the clones not refreshed within `scan.stale_after` (30 days by default) or with no fetch recorded: merges and pushes made since are missing until you fetch there. `sijl repos` shows each repository's last refresh, and its `--json` gains `remote_refreshed` and `remote_refreshed_unknown`. Sijl still never fetches.
- `sijl identities --add ADDRESS` adds your addresses to `identity.emails` in your config file. It shows what each one adds to the report and the change to the file, and writes only after your yes at a terminal, keeping the file's comments and layout. An address marked "not you" is refused, and so is a config file that is a symbolic link or sits inside a repository Sijl reads.
- `sijl report --format json` writes the same report as data: every number, counted commit, delivery and ticket, every suggested prefix, and the caveats, with ISO dates, full SHAs and text exactly as written. A JSON Schema ships with Sijl, and `schema_version` (1) changes only when a field is renamed, removed, retyped or given new values. Colleagues appear no more than in the Markdown (the day of a merge, no time, no branch). [docs/export.md](docs/export.md)
- `sijl ask --preview-file FILE` keeps every request of the command in a new file you name, written before you are asked (so it is there when you answer no): every text exactly as sent, between Sijl's headings, with each request's sha256 on screen. It is created readable by you alone, never overwrites a file, and follows the rules of `--out`. Without it, no copy of a request outlives the command. [docs/ai.md](docs/ai.md#keeping-what-was-sent---preview-file)
- `sijl report --format csv --table commits|deliveries|tickets` writes one table of the report for a spreadsheet: the JSON's list with its fields as columns. Every cell is quoted; a cell that a spreadsheet would run as a formula (starting with `=`, `+`, `-` or `@`, after any spaces, or with a tab) starts with `'` instead, and so does one that already starts with `'`, so removing one leading `'` gives the text back. The caveats go to the error stream. [docs/export.md](docs/export.md#csv-one-table-at-a-time)
- `identity.mailmap` (or `SIJL_MAILMAP`) names a mailmap file of your own, in git's format, applied to every repository Sijl reads: a commit under an old address of yours counts in every repository, as if each one's `.mailmap` mapped it. Your line replaces the repository's for the same address, as git rules (a line naming the old name too wins over one naming the address alone). A file Sijl cannot read stops the run (exit code 2) instead of being skipped. [docs/configuration.md](docs/configuration.md#your-own-mailmap-identitymailmap)

### Fixed

- `report --out` and `digest --out` protected only the repositories whose history Sijl could read: a path into one listed under *Not scanned* (a missing object, say), its `.git` folder included, was written, and so was a path through the `.git` folder of a repository Sijl never found (a clone inside a project, one outside your folders). They now protect every repository Sijl found, never write into a folder named `.git` or laid out as git's own, and treat any folder holding a `.git` as a repository: a relative `--out` there is refused, the full path is written. [docs/report.md](docs/report.md#where---out-writes)
- The digest, and so `sijl ask`'s request, kept a colleague's name when a `.mailmap` line mapped only the address it was written with onto one of yours (`<you@…> <shared@…>`): git keeps the name as written, and Sijl took it for yours. A name is now yours only when it was written with one of your addresses, or a mailmap line gives it together with one. [docs/digest.md](docs/digest.md)

## [1.0.2] - 2026-10-22

### Changed

- Sijl is installed from PyPI with `uv tool install sijl`. `uv tool upgrade sijl` moves to a later release, and a pin or a git tag still installs one exact version.

## [1.0.1] - 2026-10-22

### Added

- A version tag publishes the tested wheel and sdist to PyPI. The GitHub release is created only after PyPI is serving those same files.

## [1.0.0] - 2026-10-10

The first public release of Sijl (Arabic سِجِلّ, "a record, a register"): your work, on the
record.

### Added

- **`sijl report`:** a Markdown summary of the commits *you* authored in a period, across every
  repository under the folders you name (`--root`) or listed directly (`--repo`), printed in the
  terminal or written to a file with `--out`. Commits are matched by your exact email addresses
  (`--author-email`), never by name. The report is laid out for a review: *Summary*,
  *Highlights* (your busiest month, your largest merge requests and pull requests and your most
  active tickets, picked by a fixed, stated rule), *Per repository*, *Tickets*, *Per month*,
  *Kinds of work*, *Delivered*, *Not pushed yet*, *Caveats* and an *Appendix* listing every
  counted commit.
- **Periods by name:** `--last 30d|6w|6m|1y`, `--quarter 2026Q3`, `--half 2026H1` and
  `--year 2026`, beside `--since` / `--until`. Days are counted by author date, in each commit's
  own timezone, both ends included; a period that is still running is labelled "to date".
- **A configuration file**, `~/.config/sijl/config.toml` (or `$XDG_CONFIG_HOME/sijl/config.toml`),
  for your name, emails, folders, period, Jira projects and company GitHub/GitLab hosts, so
  `sijl report` runs with no flags. Environment variables (`SIJL_*`) and flags override it.
  `sijl config show` lists every setting, its value and where that value came from. A mistyped
  key gets a "did you mean"; anything that looks like a password or token is refused.
- **Work counted wherever it lives:** local branches, remote branches, tags and the main
  checkout — never stash entries, notes or scratch worktrees (`--include-worktrees` adds
  detached worktrees). Commits you have not pushed are listed in their own *Not pushed yet*
  section and kept out of the totals.
- **Copies counted once:** a commit you rebased, cherry-picked or amended after pushing is one
  piece of work, shown under the copy a reviewer can open, with the other copies' SHAs beside it.
  `--dedupe patch-id` also requires the copies to make the same change.
- **`sijl repos` (and `--json`):** every repository Sijl reads — each once, with its linked
  worktrees — and every folder it skipped, with the reason.
- **Evidence links:** each commit SHA links to its project on GitHub or GitLab, including your
  company's own GitHub Enterprise or GitLab hosts and ssh shortcuts from `~/.ssh/config` (such
  as `github-alt`). Repositories on hosts Sijl does not know keep plain SHAs.
- **Merge requests and pull requests delivered:** the *Delivered* section lists the GitLab merge
  requests and GitHub pull requests of yours merged in the period — number, title, date and a
  link, whether you or a colleague pressed *Merge* — and the ones you merged for colleagues,
  read from the forges' merge commits on each project's main line. Back-merges and branch
  updates are never listed, merges never count as commits, and *Caveats* explains every merge
  commit you made and what git alone cannot show (fast-forward and rebase merges).
- **GitHub squash merges counted once:** each pull request of yours merged with "Squash and
  merge" is listed under *Delivered*, and its work counts exactly once — as its branch commits
  when they are still around (even in another copy of the project, or written up to 90 days
  before the period, so reports for adjacent periods add up), or as the squash itself with its
  lines. A commit title merely ending in "(#12)", or a commit GitHub rebased, is not a squash.
- **Kinds of work, months and your longest streak:** your commits divided by the kind their
  messages declare (`feat:`, `fix:`, … — Conventional Commits, read forgivingly) and by review
  heading (features, fixes, quality, documentation, tooling); every month of the period with its
  commits and active days; your longest run of weekdays with commits (weekends neither break nor
  extend it). Tests count as features in a test-suite repository: one whose name ends in `-tests`
  or `-test`, or one you list in `[categories] test_suites` (`SIJL_TEST_SUITES`).
- **Work grouped by Jira ticket:** name your Jira projects once — `[jira] projects = ["PROJ"]`,
  `SIJL_JIRA_PROJECTS` or `--jira-project PROJ` — and the *Tickets* section lists every ticket
  your commits and your merge requests or pull requests name (in a scope, a title, a branch
  name, a `Closes` line or a trailer), with how many commits and on which days. Without projects
  it suggests the prefixes that look like your projects, with the evidence. Standards and
  look-alikes (`UTF-8`, `SHA-256`, `ISO-8601`, `TC-UI-07`, versions) are never tickets.
- **Your own layout with `--template FILE`:** a Jinja2 template of yours gets every number and
  piece of evidence the built-in report has, and can include its sections. Text from your
  repositories is always printed safely, a template can read no other file, and a mistake stops
  the command with the file, the line and a suggestion. Sijl always adds its Caveats and footer
  after your template, and a template may write no link, picture, address or HTML of its own
  unless you pass `--allow-template-links`.
- **`sijl digest`: ask Claude Code, or any AI chat, about your work (Tier 1).** One compact text
  file holds the evidence of your period — the exact totals, then your commits grouped by
  ticket, by merge request or pull request, and by repository, each line starting with an id to
  quote (a short SHA, `webapp!42`, `app#12`, a ticket key). `--with-prompt` adds instructions
  (answer only from the file, cite the ids, say "not in the data" otherwise). Colleagues' names
  and email addresses are replaced by `[person N]` / `[email N]` unless you pass `--no-redact`.
  `--max-chars N` keeps it within N characters and says what it left out wherever it cut.
  Nothing is sent anywhere, and the same input always gives the same file.
- **`sijl ask "…"`: ask Claude about your period (Tier 2)**, with your own Anthropic API key or
  `ant auth login`. Nothing is sent before Sijl has shown you exactly what will be sent, with a
  cost estimate, and you said yes. The answer comes back as an AI-written block; after it, Sijl
  lists every id the answer cited that is exactly one of your digest's ids, each with your
  digest's line for it. An id not in your evidence — invented, mis-copied, written with
  look-alike or invisible characters — is marked where it stands, and the command exits 5. `-i`
  (or no question) asks follow-ups with one yes, re-reading the evidence from Claude's cache.
  When Claude cannot be used, `ask` prints the Tier 1 route with your question and your period
  and scope flags filled in.
- **`sijl ai status` and `sijl ai check`:** whether AI is on and why, and a one-line test that
  your credentials work (after showing what it sends, and asking).
- **`--out` never writes into a repository Sijl read** unless you give the file's full path
  (no symbolic link on the way), never into git's own files, and never through a symbolic or
  hard link.
- **Read-only and offline by design:** Sijl never writes into the repositories it reads, never
  runs commands a repository's own settings name, and makes no network calls except `sijl ask`
  and `sijl ai check` after your yes. Folder names, commit subjects and remote addresses are
  shown safely: control and invisible characters appear as visible escapes, passwords or tokens
  inside remote addresses are never printed, and no commit subject can turn into a link.
- **`sijl report --help`** says what a report needs (your emails, a folder, a period — unless
  the config file sets them) and shows an example.

[Unreleased]: https://github.com/ibnelhithem/sijl/compare/v1.1.0...HEAD
[1.1.0]: https://github.com/ibnelhithem/sijl/compare/v1.0.2...v1.1.0
[1.0.2]: https://github.com/ibnelhithem/sijl/compare/v1.0.1...v1.0.2
[1.0.1]: https://github.com/ibnelhithem/sijl/compare/v1.0.0...v1.0.1
[1.0.0]: https://github.com/ibnelhithem/sijl/releases/tag/v1.0.0
