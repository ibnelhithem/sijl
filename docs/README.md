# Sijl user docs

How to install Sijl, set it up and read what it gives you. Start with the
[project README](../README.md) for a five-minute first run.

- [Install, upgrade and uninstall](install.md) — requirements, the install command, upgrades,
  installing from a downloaded file, troubleshooting.
- [Configuration](configuration.md) — the config file, every setting, its environment variable
  and flag, and which one wins.
- [Which repositories Sijl reads — `sijl repos`](repos.md) — what is found, what is skipped and
  why.
- [Which addresses your commits use — `sijl identities`](identities.md) — every author address,
  its commits in the period, what adding it to `identity.emails` would add to your report, and
  the ones probably yours, with their evidence.
- [The report — `sijl report`](report.md) — every section of the Markdown report, periods,
  tickets, deliveries, links, your own template, and where `--out` may write.
- [The fields a template can read](template-fields.md) — every name your own template can use,
  its kind and the version that added it, and how the list is versioned.
- [The report as data — `sijl report --format json` or `csv`](export.md) — the same report as
  JSON for a script, or one of its tables as CSV for a spreadsheet: what it holds, how values are
  written, every field, and how its `schema_version` changes.
- [Asking Claude Code with the digest — `sijl digest`](digest.md) — the free route: the
  evidence of your period as one file for Claude Code or any AI chat, with other people's names
  redacted.
- [Asking Claude from Sijl — `sijl ask`, `sijl ai status`](ai.md) — the paid route with your own
  Anthropic API key: preview, consent, costs, and the ids Sijl verifies.

Changing Sijl itself? See the [developer docs](dev/README.md).
