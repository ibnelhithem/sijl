# Which addresses your commits use — `sijl identities`

A command that lists every author address in your repositories, with how many commits each one
has in the period, and what adding it to `identity.emails` would add to your report. It counts
the way `sijl report` counts, so the number it promises is the number the report grows by. It
suggests the addresses that are probably yours, each with its evidence, and says which ones only
have a name like yours. It works before you have configured any address: that is the moment you
need it most.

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
- **Safe.** It only reads. It changes nothing in your repositories and contacts nothing over the
  network. It writes your config file only with `--add`, after showing the change and asking.

## How to use it

```bash
sijl identities --last 6m                       # folders from your configuration
sijl identities --root ~/code/work --all-time   # every commit ever, in one folder
sijl identities --last 6m --json                # the same data, as JSON
sijl identities --last 6m --add alex@old-laptop.example.test   # add one of yours, after a yes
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
- `--add` — an address of yours to add to `identity.emails` in your config file (repeatable).
  The change is shown first and written only after your yes ([Adding your
  addresses](#adding-your-addresses---add)).

For example, Alex has `alex@example.test` configured, and their repositories `app` and `api`
also hold commits from an old laptop, GitHub squash merges of Alex's pull requests, a colleague
and someone with a name like Alex's:

```text
Period: 5 May 2026 to 4 November 2026 — the last 6 months (inclusive; by author date, in each commit's own timezone) · 2 repositories read

Configured (1)
- alex@example.test: 50 commits, counted
    your git's user.email, in 2 repositories
    names: Alex Doe (45), alex (5)
    in app 50

Probably yours (2)
- alex@old-laptop.example.test: 42 commits, adding it adds 12 (30 already counted through .mailmap)
    probably yours: .mailmap ties it to alex@example.test (in app 30)
    probably yours: written as "Alex Doe", as alex@example.test is (in app 30, api 12)
    names: Alex Doe (42)
    .mailmap: alex@example.test in app
    in app 30, api 12
- 40400001+alexdoe@users.noreply.github.com: 6 commits, adding it adds 6
    probably yours: it authored 6 GitHub squash merges of your commits (in app 6)
    names: alexdoe (6)
    in app 6

Not counted (2)
- sam@example.test: 61 commits, adding it adds 61
    names: Sam Lee (61)
    in api 61
- alex.dow@example.test: 9 commits, adding it adds 9
    not you: only its name, "Alex Dow", is like yours ("Alex Doe"); never suggested
    names: Alex Dow (9)
    in api 9

Not scanned (0)
- none

Probably yours is a suggestion: none of it is counted until you add it.
To count another address of yours, add it to identity.emails in ~/.config/sijl/config.toml.
```

The listing has these parts, always in this order and always present (an empty part says
"none"):

1. **Period** — the period, worded as in the report's header, and how many repositories were
   read.
2. **Configured** — the addresses in `identity.emails`: their commits are counted now. One
   with no commits in the period says so (`no commits in this period`), so a typo shows.
3. **Probably yours** — the addresses with evidence that they are yours (see
   [Probably yours, and not you](#probably-yours-and-not-you)). A suggestion: none of them is
   counted until you add it.
4. **Not counted** — every other author address. This is everyone else: your colleagues are
   listed too. Add only your own addresses.
5. **Not scanned** — every repository that could not be read, with the reason, as in
   `sijl repos`. A repository missing here can hide an address.
6. **The next step** — where to add an address. With nothing configured yet it says so: none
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
  onto one you have configured, so the report counts those commits already. Here and below,
  "`.mailmap`" includes your own mailmap file, when you set one
  ([`identity.mailmap`](configuration.md#your-own-mailmap-identitymailmap)).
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
- **`probably yours: …`** — one line per piece of evidence that the address is yours (below).
- **`not you: …`** — the address has nothing linking it to you but a name like yours. It is
  never suggested.
- **`names:`** — every name written with the address, with its count. Names are shown, never
  used to match: someone else can have your name.
- **`.mailmap:`** — the address a repository's `.mailmap` turns this one into, for each
  repository where it differs.
- **`in …`** — the repositories where the address appears, most first. The text names three and
  says how many more; `--json` lists them all.

### Probably yours, and not you

Every suggestion starts from **your addresses**: the configured ones and your git's `user.email`.
It goes one step only: an address suggested is never used to suggest another, so one wrong
suggestion cannot pull in a colleague's other addresses. With no address of yours, nothing is
suggested. An address is probably yours when:

| Evidence line | When |
|---|---|
| `your git's user.email, in N repositories` | git commits with it here, and it is not configured yet |
| `.mailmap ties it to …` | a repository's `.mailmap` turns it into one of your addresses, or one of yours into it |
| `the same login, alexdoe, as …` | it is a GitHub or GitLab noreply address of the same account as a noreply address of yours, on the same host |
| `the same account number as …` | the same, for an account renamed since: only the number in the two addresses is the same |
| `it authored N GitHub squash merges of your commits` | GitHub's "Squash and merge" wrote it as the author of N squash merges in the period, of your commits only |
| `written as "Alex Doe", as … is` | it is written with a name one of your addresses is written with |

- **Your login** comes only from a noreply address of yours. Sijl asks no server, and a remote
  URL's owner (`github.com/acme/app`) can be an organisation or a colleague, so it is never used.
  When both addresses carry the account's number (`40400001+alexdoe@…`), the number decides: a
  renamed account keeps it, and a login someone gave up and someone else took gets a new one.
  GitHub's older addresses have no number (`alexdoe@users.noreply.github.com`): then the login
  decides, and a login someone else took later looks the same.
- **A squash merge** is paired with commits on no default branch, written before it, in the
  repository folders holding it, with two of the signals the report uses to link a squash to its
  branch: a subject its message names, or a branch tip with the squash's tree. When its message
  lists the pull request's commits (`* …`, GitHub's default), every one of them must pair with a
  commit of yours, or the title must pair with a commit of yours whose own message lists exactly
  those lines (a one-commit pull request: GitHub copies the commit's message). When it lists
  none, its title must pair, or its tree must pair with a branch tip whose whole branch below,
  down to the default branch, is yours: a commit there that Sijl did not read (written before
  the period's lookback, say) means the branch is not known to be yours.
- **Anything someone else's is evidence against.** If a squash names a commit of someone
  else's, in any repository folder, the address that authored it gets no squash evidence at
  all, from that squash or any other: Sam's address squash-merged Sam's own pull requests, so
  one pull request holding only your commits does not make it yours. Only squash merges in the
  period are counted.
- **A name** is compared ignoring case, accents and spacing (`ALEX  DÖE` is `Alex Doe`), and only
  a name of two words or more counts: `alex` alone names half an office.
- **Not you:** an address with no evidence whose name is at most two letters away from one of
  yours (`Alex Dow` and `Alex Doe`). It is only a name, so it is never suggested; if it really is
  yours (a typo on another computer), you can still add it yourself. Names are compared with
  your 10 most used names only, so a history that writes thousands of names with your address
  cannot slow the listing down; when you have more, the listing ends with `Not you was looked for
  among your 10 most used names only: N more were left out.` A "name" longer than 100 characters
  is never compared: no name is that long.

A suggestion is only a line of text: the report counts an address only once it is in
`identity.emails`, and a name never makes a commit count.

### Adding your addresses: `--add`

Once you know which addresses are yours, `--add` writes them into your config file, so you do
not have to edit it by hand:

```bash
sijl identities --last 6m --add alex@old-laptop.example.test --add 40400001+alexdoe@users.noreply.github.com
```

The listing is printed as usual. Then, on the terminal's error stream, Sijl shows what would
change and asks:

```text
+ alex@old-laptop.example.test: adds 12 commits to the report
+ 40400001+alexdoe@users.noreply.github.com: adds 9 commits to the report

--- /Users/you/.config/sijl/config.toml
+++ /Users/you/.config/sijl/config.toml
@@ -3,3 +3,3 @@

 [identity]
-emails = ["alex@example.test"]
+emails = ["alex@example.test", "alex@old-laptop.example.test", "40400001+alexdoe@users.noreply.github.com"]

Write this change to /Users/you/.config/sijl/config.toml? [y/N]
```

- **Only "y" or "yes" writes.** Anything else, or no answer, writes nothing. Without a terminal
  (in a script, or with input from a pipe) the change is shown and nothing is written.
- **Each address says what it adds**, the number in its row. One that nothing links to you says
  `Sijl found no evidence that it is yours`: adding a colleague's address would count their work
  as yours, and the digest would stop hiding their name. An address with no commits in the
  period says `Sijl cannot tell whether it is yours` (a typo, perhaps): Sijl judges only the
  period it read, so run it with `--all-time` to see the whole history first.
- **An address marked "not you" is refused.** Its name is only like yours. If it really is yours
  (a typo in your name on another computer), add it to the file by hand. Like every mark, "not
  you" is judged on the period read.
- **The file keeps its comments and layout.** The addresses go into `emails = [...]` under
  `[identity]` (one per line if the list is written over several lines); without that line or
  that table, Sijl adds them. Before writing, Sijl reads the new file back and checks that it
  holds exactly the old settings plus the new addresses; if your file is laid out in a way the
  edit does not know (`identity.emails = [...]` at the top, say), nothing is written and Sijl
  shows the line to add by hand. An address already in the list, in any case, is named and not
  added twice.
- **Which file:** the one Sijl reads (`--config`, `SIJL_CONFIG`, or the usual place). Without
  one, it is made, readable only by you. `--add` cannot be combined with `--author-email`, which
  replaces the list for one run. If `SIJL_EMAILS` is set, Sijl says so: while it is set, it
  replaces the file's list.
- **Refused, with nothing changed:** a config file that is a symbolic link (Sijl names the file
  it leads to: give that one with `--config`), anything that is not a regular file, one inside a
  repository Sijl found (read or not: Sijl never writes into one), one changed by something else
  while Sijl was asking, and an address holding a byte that is not UTF-8 text. Characters that
  hide what text is (a right-to-left override, say) are written escaped, as `\u202E`.

### JSON

`--json` prints one object with `schema_version` (1), `period` (`start`, `end`,
`description`), `configured` (the configured addresses), `rows`, `user_email` (each address git
commits with and in how many repositories), `repositories_read`, `not_scanned` (`path`,
`reason`) and `your_names_left_out` (your names no look-alike was looked for against; 0 almost
always). Each row has `address`, `status` (`configured` or `not_counted`; a suggestion does
not change it), `marks` (`not_you`, `probably_yours`, `user_email`, sorted),
`user_email_repositories`, the counts `commits`, `already_counted`, `would_add`,
`adds_through_mailmap`, `not_pushed` and `merges`, the lists `names` (`name`, `count`), `mailmap`
(`address`, `repository`) and `repositories` (`name`, `path`, `count`), `evidence` (each with
`rule`: `user_email`, `mailmap`, `noreply_login`, `squash` or `name`; `detail`: the name, the
login, or `""` (`mailmap`, `squash`, `user_email`, and a renamed account's `noreply_login`);
`yours`: the address of yours it ties to, `""` for `user_email` and `squash`; `repositories`,
where `count` is commits, or squash merges for `squash`, and `[]` for `user_email` and
`noreply_login`; listed only for a row marked `probably_yours`), and `not_you` (`name`, `like`,
or `null`). The counts in `names` and `repositories` include merges and commits not pushed yet:
they say where the address is used. Rows come in the text's order. A new field, or a new value
in `marks` or `rule`, keeps `schema_version` at 1, so read `marks` as a set and skip a value you
do not know; a renamed, removed or re-meant field raises it, and the changelog says so.

## Exit codes

- **0** — the listing was printed, also when no address is configured or no commit is in the
  period. With `--add`: the change was written, you said no, there was no terminal to ask at, or
  every address was already there.
- **1** — git is missing or failing as a whole. One repository that cannot be read goes to *Not
  scanned* and the run still succeeds.
- **2** — a usage or configuration error: no folder, no period (the message names
  `--all-time`), or `--all-time` together with another period flag. With `--add`: an address
  marked "not you", `--author-email` too, or a config file Sijl will not write (see above).
  Found before asking, nothing is printed; found when writing (the file changed meanwhile), it
  comes after the listing.
- **3** — no repository was found.

## Behaviour & limits

- **GitHub squash merges can make the report differ.** The report links a squash merge of yours
  to the branch commits it squashed and counts that work once. When your history has squash
  merges, adding an address can change the report's total by a different number than listed, in
  either direction: the address the squash merges carry (often GitHub's noreply address), or the
  one their branch commits were written with. That is the double-count protection working, not
  lost work.
- **Authors only, like the report.** Committers and `Co-authored-by` people are not listed.
- **What a suggestion can miss or get wrong.** It errs towards suggesting nothing. A squash
  merge is paired only with commits in the repository folders that hold it: a branch you pushed
  from a clone that has not fetched the squash yet is not seen. A pull request of yours stacked
  on a colleague's branch, or forked from the default branch before the period's lookback, is no
  evidence; neither is an address that ever squash-merged a colleague's commit, nor one whose
  squash names a subject a colleague also used. Wrongly suggested: someone with exactly your
  name; a colleague whose pull request holds only your commits and who squash-merged nothing
  else here; a colleague's pull request whose message lists no commits and whose title is the
  very subject of an unmerged commit of yours, or whose change is exactly one of yours (the same
  lockfile update made twice from the same start) while their own commit is gone from your
  clone. Read the evidence before you add an address.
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
colleagues included. It is only printed in your terminal; nothing is saved or sent. `--add`
writes only the addresses you name, into your own config file. Do not paste
it into an issue, a chat or anything public. To report a problem, copy only the lines you need
and replace the names and addresses.

## See also

- [Configuration](configuration.md) — `identity.emails`, `scan.roots`, the period
- [Why it works this way](dev/decisions/0005-sijl-identities.md) — the decisions, D1 to D9
- [The report — `sijl report`](report.md)
- [Which repositories Sijl reads — `sijl repos`](repos.md)
- [All user docs](README.md) · [Project README](../README.md)
