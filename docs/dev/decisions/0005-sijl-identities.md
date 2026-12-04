# 0005. `sijl identities` counts every address as the report would, suggests yours with evidence, and adds one only after a yes

**Status:** proposed
**Date:** 2026-12-04
**Issue:** #1

## Context

Sijl counts a commit only when its author address is in `identity.emails`, matched exactly
(`identity.py`). Work made under an address that is not listed (a second work address, an old
laptop's git config, the GitHub noreply address that squash merges and edits in the browser
often carry) is left out of the report. Nothing says so: the report is just shorter than the
work. Until this issue, the docs suggested `git log -5 --format=%ae`, which sees five commits of
one repository.

What constrained the answer:

- The person who most needs it has no address configured yet, and `report` refuses to start
  without one (`IdentitySet.from_emails()` raises on an empty set).
- The listing shows everyone who committed, colleagues included: the first Sijl output about
  other people on purpose.
- A name must never make a commit count. Real histories hold another "Alex Doe" (a vendored
  library, a namesake), and the digest's redactor treats configured addresses as yours: adding
  a colleague's address would count their work and send their name unredacted to Claude after
  the user's yes.
- Sijl makes no network call of its own, never writes into a repository it reads, and until now
  wrote one file only: the report (`outfile.py`).
- Names and addresses come from repositories and may carry terminal control codes.

Why D1 matters, as a worked example (made up, not measured): Alex has 40 commits in the period,
in a repository cloned twice; `main` was merged into a branch five times; three commits are not
pushed; a branch from before the period was rebased into it (six commits, author dates still
before). A plain `git log --format=%ae` count gives 80 + 5 + 3 + 6 = 94 for Alex's address; the
report counts 40. Adding the address after reading "94" makes the report grow by 40, and nothing
explains the gap. The promise is tested rather than measured: `tests/test_authors_counting.py`
builds such histories with `tests/gitfactory.py` and checks that the report grows by exactly the
number listed.

## Decision

**D1. What is counted.** Each address's commits are counted as `report` would count them if
that address were configured, by the report's own code (`report.counted()` with `EVERYONE`): the
same period (judged by author date; `--all-time` means `--since 1970-01-01 --until today`), no
merge commits, a commit in several clones once, rebased and cherry-picked copies once, the same
`scan.include_worktrees` and `scan.dedupe`. Commits not pushed and merges are shown apart. The
one known difference, GitHub squash merges the report links to their branch commits, is named
in the user docs.

**D2. One row per author address as written** (`%ae`), compared ignoring case (`casefold()`, as
`IdentitySet` matches), shown in its most frequent spelling, so every commit is in exactly one
row. The row lists every name used with it, the address `.mailmap` turns it into per repository,
and a split count: already counted by the configured addresses (through `.mailmap` too), and
what adding it would add. "Adding it adds" follows `IdentitySet.matches()`, which checks the
address as written **and** after `.mailmap`: adding an address also counts commits written as
other addresses that a `.mailmap` maps onto it (the reverse case: `adds_through_mailmap` says
how many), so a row's "adds" can be larger than the row. Two rows' numbers can overlap; each is
"this address alone". Authors only, like the report.

**D3. Nobody configured yet.** The command works with no address configured: every row is "not
counted". git's `user.email`, asked in each repository (`git config`, never parsed), marks its
row in every run and is never counted or added on its own. Nothing is filtered by matching.
Folders and a period are still needed, with `report`'s errors. A `git config` failure other than
"not set" (exit 1) fails the run, as any other git failure does.

**D4. Your login** comes only from a GitHub or GitLab noreply address of yours (configured, or
`user.email`), on the same host. When both addresses carry the account number, the number
decides: a renamed account is the same account, a login someone else took later is not. GitHub's
older form has no number; then the login decides.

**D5. "Probably yours" and "not you".** Your addresses are the configured ones and `user.email`.
Each rule goes one step from them, never a chain, and gives one line of evidence, strongest
first: `user_email`; `mailmap` (a `.mailmap` ties it to one of yours, either way); the same
noreply account (D4); GitHub squash merges of your commits (D6); a name of two words or more
that one of your addresses is written with, folded as the redactor folds names (your names come
only from commits *written as* your addresses, so a row is never evidence for itself). "Not
you": no evidence, and a name within two letters (Levenshtein) of one of your 10 most used names;
the listing says how many more were left out. Shown, never suggested, never added by `--add`
(D7), never matched (tested through `build_report()`). Nothing changes `status`; JSON gains
`evidence`, `not_you`, `your_names_left_out` and the marks `probably_yours` and `not_you`.

**D6. The GitHub squash pairing, in this issue**, in `suggest.py`'s own code. A squash in the
period, not written by one of your addresses, pairs with commits on no mainline written before
it, in the clones holding it: when its message lists the pull request's commits, every item
pairs with a commit of yours (or the title does, with exactly the items that commit's own
message lists: a one-commit pull request); when it lists none, the title pairs, or its tree
pairs with a tip whose whole branch below, down to a commit read on the mainline, is yours.
Anything it names that is someone else's, in any clone, counts against: that address gets no
squash evidence at all. Each squash counts once across clones.

**D7. `--add` writes the config file.** `sijl identities --add ADDRESS` (repeatable):

- *Which addresses:* the ones the user names; never one Sijl chose. An address marked "not you"
  is refused (exit 2): if it really is theirs, they add it by hand. `--add` with
  `--author-email` is refused (that flag replaces the list for one run); a set `$SIJL_EMAILS` is
  named, because it hides the file's list while it is set.
- *Which file:* the one Sijl reads (`--config`, `SIJL_CONFIG`, else
  `$XDG_CONFIG_HOME/sijl/config.toml`), made if missing: 0600, in a folder made 0700.
- *How:* a text edit, no new dependency. The addresses go into `[identity]`'s `emails = [...]`
  (one line per address in a list written over several lines), else a new `emails` line under
  `[identity]`, else a new `[identity]` table at the end; comments and line ends stay. The new
  text is read back with `tomllib` and must equal the old data with only `identity.emails`
  grown by the new addresses; if not, nothing is written and the refusal gives the line to add
  by hand. Addresses already there (ignoring case) are named and not added again.
- *How safely:* refused when the file is a symbolic link (the refusal names the file it leads
  to) or not a regular file, when it is inside a repository Sijl found, read or not (compared by
  file identity, as `outfile.py` does), and when it changed since it was read. Written as
  `--out` is: the folder opened from `/` down without following a link and decided on, a new
  file in it (`O_CREAT | O_EXCL | O_NOFOLLOW`), flushed, moved over the name with
  `os.replace()`, keeping the old file's permissions. Addresses are written as TOML strings
  with every character `printable()` would escape written as `\uXXXX`.
- *The change and the yes:* the listing on stdout as always; on stderr, one line per address
  (what it adds to the report; "Sijl found no evidence that it is yours" when nothing links it
  to the user; "no commits in this period, so Sijl cannot tell whether it is yours" when it has
  no row: the marks are judged on the period read), then the diff of the file, then `[y/N]`. Only
  "y" or "yes" at a terminal writes. Without a terminal the change is shown and nothing is
  written. A refusal exits 2: before anything is printed when found before asking, after the
  listing when found while writing. Written, "no", no terminal and nothing to add exit 0.

**D8. Output and exit codes.** Text: the period, then Configured, Probably yours, Not counted
and Not scanned, always shown ("none" when empty), in a fixed order; then the next step. `--json`
carries the same data through `json_text()` with `schema_version: 1`; a new field does not change
the version, a renamed, removed or re-meant one does. Lists of names and repositories use the
key `count`. Exit codes: 0 listed (also with nothing configured or a "no" to `--add`), 1 git,
2 usage, 3 no repository.

**D9. Privacy of the output.** Names and addresses are shown as they are (the user must
recognise their own among them), only printed, never written to a file, a cache or a log,
never sent, never an input to `digest` or `ask`. Every line goes through `printable()`, JSON
through `json_text()`. The user page, the README's Privacy section and the bug report template
say not to paste the listing anywhere public. Tests use only `tests/gitfactory.py`'s people on
`.test` domains.

## Alternatives considered

- **D1: a plain count of `git log` addresses.** Rejected: 94 against the report's 40 in the
  example above; the user adds the address and "loses" 54 commits.
- **D1: all history by default.** Rejected: it answers "every address I ever used", not "what
  is missing from this report". Kept as `--all-time`.
- **D2: one row per name and address (`git shortlog -se`).** Rejected: one address becomes
  several rows that look like several people, the config can only hold the address, and a name
  in the identity is the first step towards matching by name.
- **D2: one row per address after `.mailmap`.** Rejected: the commits written as the old address
  disappear from view, and a mistaken `.mailmap` that maps a colleague onto you becomes
  invisible.
- **D2: upper and lower case as different rows.** Rejected: `IdentitySet` already treats them as
  one, and the user would add a duplicate.
- **D3: refuse like `report`, or guess from git's `user.name`.** Rejected: you would need your
  address to find it, and a name proves nothing ("Alex Doe" in a vendored library).
- **D3: count `user.email` as configured.** Rejected: a repository copied from someone else can
  carry their `user.email` in its `.git/config`; marked, never counted.
- **D4: a remote URL's owner, the local part of another address, asking GitHub.** Rejected: an
  organisation or a colleague's fork; a coincidence; a network call. A `--login` flag stays
  possible later.
- **D5: chains of suggestions.** Rejected: one wrong step (an old laptop once used as "Sam") pulls
  in a colleague's real address.
- **D5: one-word names, a fuzzy name as a suggestion, a section for look-alikes, `status:
  probably_yours`.** Rejected: "alex" names half an office; only the exact folded name suggests;
  a line on the row is enough; a re-meant field breaks scripts.
- **D6: running `squash.link_squashes()` itself.** Rejected: it needs to know whose squashes they
  are before it starts, asks git which clones are one project, reads `--numstat` and moves
  totals; this needs only "do the pairs belong to you". So the pairing differs in five named ways
  (`docs/dev/code/suggest.md`).
- **D6: "every paired commit is yours", with the title or one item enough.** Rejected after two
  independent reviews: a colleague's pull request opened from your branch, whose own commit
  GitHub deleted with the branch, pairs by title alone; a commit never read below your tip
  looked like the end of the branch.
- **D7: `tomlkit` (keeps comments).** Rejected: a new dependency for one list, and the read-back
  proof is needed anyway. **`tomli-w` from the parsed data:** drops every comment the user wrote.
- **D7: `--add` with no address, adding every "probably yours".** Rejected: a suggestion would
  become a write, and the known wrong cases of D6 (a colleague's pull request holding only your
  commits) would be one keystroke from counting a colleague's work.
- **D7: a `--yes` flag, or answering through a pipe.** Rejected: the question is the safety; a
  script that wants to change its own config can edit it.
- **D7: writing through a symbolic link** (common with dotfiles). Rejected: replacing the link
  cuts it, and following it can lead into a scanned repository; the refusal names the file to
  give with `--config`.
- **D7: an interactive picker.** Rejected for now: more interface, harder to test; possible later.
- **D8: one table sorted by commits; grouped by repository; JSON without a version; a non-zero
  exit for unconfigured addresses.** Rejected: the small missing row sinks among forty
  colleagues; the same address repeats per repository; the first renamed field breaks scripts
  silently; colleagues are always unconfigured, so every run would "fail".
- **D9: masking colleagues, hiding them without `--all`, redacting like the digest, writing to a
  file by default.** Rejected: the user's own missing address is one of the rows masking would
  hide; placeholders cannot be recognised; a file stays in backups.

## Consequences

- `report.counted()` is shared by `report` and `identities`: a counting rule changed later
  changes both, which is the point of D1.
- Sijl now writes a second file: the config, only with `--add`, only after a yes at a terminal
  (`configedit.py`; `outfile.py`'s docstring says so). Its refusals (a link, a scanned
  repository, a changed file, a layout the edit does not know) leave the file as it was.
- Adding an address changes more than the count: the digest's redactor treats it as yours. That
  is why `--add` shows what each address adds and warns when nothing links it to you, and why
  "not you" is never added.
- Known limits, named in the user docs: two clones of one repository with different `.mailmap`
  files can make a count differ from the report's (the exact fix needs per-clone data); the
  squash pairing still suggests someone with your exact name, a colleague whose only pull
  request here holds only your commits, and a title or tree shared by chance, each with its
  evidence line.
- #5 (JSON export) and #7 (template fields) should reuse the name `schema_version` and its rule.
  A future cache (#25) must not store this listing.
- `repos --json` could gain a `schema_version` later, outside this issue.
