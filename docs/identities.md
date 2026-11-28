# Which addresses your commits use — `sijl identities`

A command that lists every author address in your repositories, with how many commits each one
has in the period, and what adding it to `identity.emails` would add to your report. It counts
the way `sijl report` counts, so the number it promises is the number the report grows by. It
works before you have configured any address: that is the moment you need it most.

## Who it's for

- Anyone setting Sijl up for the first time, who does not know which addresses their commits
  carry (a work address, a personal one, GitHub's `…@users.noreply.github.com`, an old laptop's
  default).
- Anyone whose report looks too small: an address you forgot shows up here with its commits.
- Tools and scripts: `--json` gives the same data in a fixed order.

## Why it matters

- **A report only counts the addresses you list.** Sijl matches exact addresses, never names. An
  address you forgot is work that silently stays out of your review.
- **The numbers are the report's numbers.** A plain `git log --format=%ae` count includes merges,
  commits not pushed yet, and the same commit in every clone. Its numbers are higher than what
  the report then counts, and nothing explains the gap. This command uses the report's own
  counting code, so "adding it adds 12" means the report's total grows by 12.
- **Safe.** It only reads. It changes nothing in your repositories, never writes your config
  file, and contacts nothing over the network.

## How to use it

```bash
sijl identities --last 6m                       # folders from your configuration
sijl identities --root ~/code/work --all-time   # every commit ever, in one folder
sijl identities --last 6m --json                # the same data, as JSON
```

- The **period** is chosen exactly as for `sijl report`: `--since`/`--until`, `--last`,
  `--quarter`, `--half`, `--year`, or the `[window]` of your config file. **`--all-time`** reads
  the whole history up to today (the same as `--since 1970-01-01 --until` today); it cannot be
  combined with another period flag, and it replaces the period of your config file or
  environment, an `until` there included.
- `--root`, `--repo`, `--include-worktrees`, `--dedupe` and `--config` work as for
  `sijl report`, so the listing reads what the report reads.
- `--author-email` — an address to treat as configured for this run (repeatable), as for
  `sijl report`. Without any configured address the command still works: every row is then
  "not counted".

For example, Alex has `alex@example.test` configured, and their repositories `app` and `api`
also hold commits from an old laptop and from a colleague:

```text
Period: 5 May 2026 to 4 November 2026 — the last 6 months (inclusive; by author date, in each commit's own timezone) · 2 repositories read

Configured (1)
- alex@example.test: 50 commits, counted
    your git's user.email, in 2 repositories
    names: Alex Doe (45), alex (5)
    in app 50

Not counted (2)
- sam@example.test: 61 commits, adding it adds 61
    names: Sam Lee (61)
    in api 61
- alex@old-laptop.example.test: 42 commits, adding it adds 12 (30 already counted through .mailmap)
    names: Alex Doe (42)
    .mailmap: alex@example.test in app
    in app 30, api 12

Not scanned (0)
- none

To count another address of yours, add it to identity.emails in ~/.config/sijl/config.toml.
```

The listing has these parts, always in this order and always present (an empty part says
"none"):

1. **Period** — the period, worded as in the report's header, and how many repositories were
   read.
2. **Configured** — the addresses in `identity.emails`: their commits are counted now. One
   with no commits in the period says so (`no commits in this period`), so a typo shows.
3. **Not counted** — every other author address. This is everyone: Sijl does not guess which
   ones are yours, so your colleagues are listed too. Add only your own addresses.
4. **Not scanned** — every repository that could not be read, with the reason, as in
   `sijl repos`. A repository missing here can hide an address.
5. **The next step** — where to add an address. With nothing configured yet it says so: none
   of the commits is counted until you add yours.

Inside a part, the row marked as your git's `user.email` comes first, then the rows with the
most commits, then by address, so two runs over the same history print the same text.

### Reading a row

- **One row is one address as written in the commits**, upper and lower case being the same
  address (as Sijl matches them). It is shown in its most frequent spelling. Every commit is in
  exactly one row, so the rows add up to every commit in the period.
- **`N commits`** — what the report would count for this address: commits in the period by
  author date, no merge commits, a commit found in several clones once, rebased and
  cherry-picked copies once.
- **`adding it adds N`** — how much the report's total grows when you add this address. When
  the address is configured the row says **`counted`** instead.
- **`(N already counted through .mailmap)`** — a repository's `.mailmap` file maps this address
  onto one you have configured, so the report counts those commits already.
- **`(N of them written as other addresses that .mailmap turns into this one)`** — the other way
  round: a `.mailmap` maps another address onto this one, so adding this address also counts
  those commits. They stay listed in their own row; only this number includes them.
- **`also N not pushed yet and N merges, never in the total`** — commits that exist only on this
  computer in a repository that has a remote (the report lists yours under *Not pushed yet*),
  and merge commits (the report uses your merges to find deliveries, never as commits). An
  address used only for GitHub's merge button still gets its row this way.
- **`your git's user.email, in N repositories`** — the address git commits with in those
  repositories (`git config user.email`, asked in each repository, so a per-folder setup is
  respected). It is a hint, never counted on its own: add it if it is yours. If it has no
  commits in the period, the listing says so: the folders or the period may be wrong.
- **`(no address)`** — commits whose author address is empty (git accepts `<>`). They are
  listed so the rows still add up, but `identity.emails` cannot hold an empty address, so the
  row says `cannot be added to identity.emails`.
- **`names:`** — every name written with the address, with its count. Names are shown, never
  used to match: someone else can have your name.
- **`.mailmap:`** — the address a repository's `.mailmap` turns this one into, for each
  repository where it differs.
- **`in …`** — the repositories where the address appears, most first. The text names three and
  says how many more; `--json` lists them all.

### JSON

`--json` prints one object with `schema_version` (1), `period` (`start`, `end`,
`description`), `configured` (the configured addresses), `rows`, `user_email` (each address git
commits with and in how many repositories), `repositories_read` and `not_scanned` (`path`,
`reason`). Each row has `address`, `status` (`configured` or `not_counted`), `marks`
(`user_email` when marked), `user_email_repositories`, the counts `commits`,
`already_counted`, `would_add`, `adds_through_mailmap`, `not_pushed` and `merges`, and the lists
`names` (`name`, `count`), `mailmap` (`address`, `repository`) and `repositories` (`name`,
`path`, `count`). The counts in `names` and `repositories` include merges and commits not pushed
yet: they say where the address is used. Rows come in the text's order. A new field keeps
`schema_version` at 1; a renamed, removed or re-meant field raises it, and the changelog says
so.

## Exit codes

- **0** — the listing was printed, also when no address is configured or no commit is in the
  period.
- **1** — git is missing or failing as a whole. One repository that cannot be read goes to *Not
  scanned* and the run still succeeds.
- **2** — a usage or configuration error: no folder, no period (the message names
  `--all-time`), or `--all-time` together with another period flag.
- **3** — no repository was found.

## Behaviour & limits

- **GitHub squash merges can make the report differ.** The report links a squash merge of yours
  to the branch commits it squashed and counts that work once. When your history has squash
  merges, adding an address can change the report's total by a different number than listed, in
  either direction: the address the squash merges carry (often GitHub's noreply address), or the
  one their branch commits were written with. That is the double-count protection working, not
  lost work.
- **Authors only, like the report.** Committers and `Co-authored-by` people are not listed.
- **Each "adding it adds" is for that address alone.** Two rows can include the same commits
  (an address and the one a `.mailmap` maps onto it), so adding both grows the report by less
  than the two numbers added together.
- **Two clones of one repository with different `.mailmap` files** (one checked out at an older
  commit, say) can make a count differ from the report's, because each clone maps the
  addresses its own way and the listing reads the commit from one of them. The same can happen,
  more rarely still, inside one repository: two copies of a commit with the same address,
  author time and subject but different names, and a `.mailmap` line that matches only one of
  the names.
- It reads every author's commits once, as the report's first pass does, plus one
  `git config user.email` per repository.

## Privacy

The listing shows the names and addresses of everyone who committed in your repositories, your
colleagues included. It is only printed in your terminal; nothing is saved or sent. Do not paste
it into an issue, a chat or anything public. To report a problem, copy only the lines you need
and replace the names and addresses.

## See also

- [Configuration](configuration.md) — `identity.emails`, `scan.roots`, the period
- [The report — `sijl report`](report.md)
- [Which repositories Sijl reads — `sijl repos`](repos.md)
- [All user docs](README.md) · [Project README](../README.md)
