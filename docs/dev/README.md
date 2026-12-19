# Sijl developer docs

For people changing Sijl's code. User-facing docs live one level up in [`docs/`](../README.md).

- **[`decisions/`](decisions/)** — architecture decision records (ADRs): one short file per notable
  choice, with its context, the evidence, the alternatives rejected and why, and the consequences.
  Start from the [template](decisions/_TEMPLATE.md). Numbers are four digits, in order.
- **[`code/`](code/)** — notes per module, added as modules change: what the module does, why it
  is built that way, the gotchas. So far:
  - [`authors.py`](code/authors.md), [`suggest.py`](code/suggest.md) and
    [`configedit.py`](code/configedit.md): `sijl identities`
    ([ADR 0005](decisions/0005-sijl-identities.md));
  - [`refreshed.py`](code/refreshed.md): how old each remote's picture is
    ([ADR 0006](decisions/0006-how-old-the-remote-picture-is.md));
  - [`render/fields.py`](code/fields.md): the fields a template can read
    ([ADR 0007](decisions/0007-versioned-template-fields.md));
  - [`tickets.py`](code/tickets.md): the links to Jira
    ([ADR 0008](decisions/0008-jira-ticket-links.md));
  - [`outfile.py`](code/outfile.md): where `--out` may write
    ([ADR 0009](decisions/0009-out-decides-on-disk-too.md));
  - [`export.py`](code/export.md): the report as JSON and CSV
    ([ADR 0010](decisions/0010-the-report-as-json.md),
    [ADR 0012](decisions/0012-the-report-as-csv.md));
  - [`ai.Session` and `sijl ask`'s previews](code/ask-previews.md): saved and kept requests
    ([ADR 0011](decisions/0011-keep-the-requests-sent.md));
  - [`git.py`](code/git.md): the command line every git call gets, and your own mailmap
    ([ADR 0013](decisions/0013-a-personal-mailmap.md)).

## How Sijl fits together

A report is one pass through a pipeline of plain functions passing frozen dataclasses
(`models.py`):

```
discover → collect → normalize (collapse copies) → deliveries → squash → aggregate → render
 repos      commits    one commit per change        MRs / PRs    GitHub     Insights   Markdown
```

`sijl identities` shares the first three steps, for every author instead of yours
(`report.counted()` with `identity.EVERYONE`), then lists one row per address:

```
discover → collect + normalize (every author) → authors + suggest → text / JSON
```

| Module | What it does |
|---|---|
| `discover.py` | Finds every repository under the folders given, once each; names every folder skipped and why |
| `git.py` | The **only** place that starts processes (git, and `ssh -G`): safe environment, no transport, no lazy fetch |
| `collect.py` | Your commits in the period (or every author's), by exact email and author date; how far each travelled (pushed, local, …) |
| `identity.py`, `authors.py`, `suggest.py` | Whose commits count (`IdentitySet`, `EVERYONE`); every author address as one row, and the ones probably yours with their evidence, for `sijl identities` |
| `normalize.py` | Collapses rebased and cherry-picked copies into one commit |
| `deliveries.py`, `squash.py` | Merge requests and pull requests delivered, including GitHub squash merges |
| `classify.py`, `tickets.py` | Conventional-commit kinds, review categories, Jira keys of your own projects |
| `aggregate.py` | The one `Insights` model every renderer reads — numbers are computed once |
| `report.py`, `render/` | The Markdown report from sandboxed Jinja2 templates; every piece of repository text escaped |
| `remotes.py` | Remote URLs parsed strictly (credentials dropped) into GitHub / GitLab links |
| `digest.py`, `ids.py`, `redact.py` | The compact evidence text for AI, its id grammar, and the redaction of other people |
| `ai.py`, `ask.py`, `citations.py` | The optional Claude tier: preview, consent, the client, and positive citation checks |
| `refreshed.py` | When each repository's remote branches were last fetched: read, never fetched |
| `outfile.py`, `configedit.py`, `text.py`, `config.py`, `window.py`, `cli.py` | Safe file writing (the report, and the config with `identities --add`), terminal-safe text, settings, periods, the commands |

## Rules that keep Sijl safe — read before changing how repositories are read

- **Read-only.** Sijl never writes into a repository it reads: no `git status`, `gc` or fetch; no
  network transport at all; partial clones are never asked for file contents.
- **A repository is untrusted input.** Its config can run programs, its remote URLs can hold
  secrets, its names and messages can carry terminal escapes or Markdown. Only `git.py` starts
  processes; ask git for config values instead of parsing them; print through `text.printable()`;
  build Markdown from `report._md()` / `_code()` / `_cell()`.
- **Nothing reaches an AI before the preview and the user's yes**, and only over https.
- **No silent loss.** Every filter, cap or skip is counted and named in the report's *Caveats*.
- **People are matched by exact email, never by name.**

## Checks and CI

`scripts/check.sh` runs the linter, the formatter and the whole test suite.
[`.github/workflows/ci.yml`](../../.github/workflows/ci.yml) runs it on Linux and macOS for every
pull request and every push to `main`.
[`.github/workflows/release.yml`](../../.github/workflows/release.yml) tests both systems before
publishing; a pull-request dry run of that workflow stays Linux-only. A tag build packages a
README whose relative links point at that tag, then puts the short links back in the checkout.
A dry run has no tag, so `README.md` stays as stored. Twine 7.0.0 `check --strict` runs on the
wheel and the sdist before they are uploaded, and `scripts/release-check.sh` does the same on
its temporary build. A tag push uploads those files to PyPI. Linux and macOS then check that
PyPI serves the same sha256, install that version from PyPI and smoke-test it, and only then is
the GitHub release created. A manual run uploads to TestPyPI only when its checkbox is on. A
pull request uploads nowhere. The choices are recorded in
[0004](decisions/0004-publish-on-pypi.md). The choice to run macOS on every pull request is
recorded in [0002](decisions/0002-macos-ci-on-every-pull-request.md).

### Setting up PyPI publishing (once)

Done for 1.0.1. Repeat these steps only if a site, the workflow file or an environment changes.

1. **Accounts.** One account on [PyPI](https://pypi.org) and one on
   [TestPyPI](https://test.pypi.org): separate sites, separate accounts, each with two-factor
   authentication. The account name is shown publicly as the project's owner, so use the same
   public identity as on GitHub.
2. **Trusted publishers.** Before the first upload, add a *pending publisher* under Account
   settings → Publishing (GitHub tab): project `sijl`, owner `ibnelhithem`, repository `sijl`,
   workflow `release.yml`, environment `pypi`. Do the same on TestPyPI with environment
   `testpypi`. A pending publisher does not reserve the name. The first upload creates the
   project, and the publisher then appears under the project's Publishing settings. Renaming
   `release.yml` or an environment stops publishing until the publisher is changed to match.
3. **GitHub environments** (Settings → Environments). `pypi`: deployment rule "Selected
   branches and tags", tag pattern `v*` only. `testpypi`: tag pattern `v*` and branch `main`.
   Neither has a required reviewer or a secret ([0004](decisions/0004-publish-on-pypi.md),
   decision 4). No token is stored anywhere: each upload gets a short-lived one for that job.
4. **Rehearsal.** Actions → release → Run workflow on `main`, with `testpypi` ticked. It
   uploads that build to TestPyPI only and installs nothing from there. TestPyPI never takes the
   same file name twice, so each version can be rehearsed once.
5. **A release.** Raise the version, move the changelog section, merge, then tag that commit
   on `main` and push only the tag (see
   [CONTRIBUTING.md](../../CONTRIBUTING.md#releasing-maintainers)). On PyPI, both files then
   show an attestation that names `release.yml` and the `pypi` environment.

### When a release is wrong

PyPI will not take the same file name again, even after a delete. Yank that version so a new
install does not choose it, then release a new patch version: raise the version, move the
changelog section, and tag that commit. Leave the old tag where it is. A yanked version can
still be installed by an exact pin.

If the upload failed before any file from that version reached PyPI, re-run the failed jobs.
That reuses the tested files. Re-run every job only when nothing from that version is on PyPI.
A second build is not known to be the same bytes.

## Secrets and private data

Two different things must not become public: a credential, and a word from someone's real work.
A finding in CI is already on the remote. **Revoke the credential first**, then remove it; a
listed word is rewritten out of the text it is in.

| Layer | What it catches | When |
|---|---|---|
| `pre-commit` hook (opt-in) | Credentials in the staged changes (Betterleaks) | Before a commit, on your machine |
| `pre-push` hook (opt-in) | Listed words in each new commit (author, committer, message, the files it adds or changes), in the pushed ref's name, and in an annotated tag | Before a push, on your machine |
| GitHub push protection | Provider tokens GitHub already knows | Before the push is accepted |
| `secret-scan` job in `ci.yml` | Private-key blocks, passwords in URLs, other generic credentials, in the whole history | Every pull request and every push to `main` |
| `guard.yml` (the word list) | Listed words in the tree, each new commit, the branch name, and the pull request's title and body | Every pull request from this repository, again when its title or body is edited, and every push to `main`; forks and Dependabot skip it |
| The release | Credentials in the unpacked wheel and sdist; listed words in the tree and in both files | Before anything is published |

Only the first three act before anything is public. Neither CI check is required to merge: by
the time it runs the text is public, so read a red one before you merge.

A credential finding names only its file, line, rule and commit (`scripts/secret-scan.tmpl`); the
scan checks a pinned checksum before it runs, redacts what it prints, does not send a found
secret to its provider, and stops after 10 minutes. Deliberate fixtures are allowed one exact
value at a time, each with a reason, in `.betterleaks.toml`. A word-list finding names the place
and the number of the list's entry, never the word (`scripts/publication_guard.py`).

### The hooks

```bash
git config core.hooksPath scripts/hooks                 # turn both hooks on, in this clone
git config publicationGuard.list /path/to/your/list     # pre-push's list, unless PUBLICATION_GUARD_LIST is set
git config --unset core.hooksPath                       # turn them off again
```

`pre-commit` needs `betterleaks` on `PATH` (the version `scripts/secret-scan.sh` pins), and
`pre-push` needs `python3` and the list. Without one of them, the hook warns loudly and lets the
commit or push go. `--no-verify` skips the hooks once. The hooks only read. `pre-push` checks
what the remote's tracking branches do not have yet; pushed to a URL instead of a remote's name,
it checks the whole history of what is pushed.

The choices for every layer are recorded in [0003](decisions/0003-secrets-and-private-data.md).

## Writing these docs

Use made-up examples only (`alex@example.test`, `acme/app`, `PROJ-123`, `~/code/work`). When a
decision rests on measurements, measure on synthetic repositories (the test suite's
`tests/gitfactory.py` builds them deterministically) and say how — never quote numbers from
anyone's real work. The publication guard (`tests/test_publication_guard.py`) checks every file.
