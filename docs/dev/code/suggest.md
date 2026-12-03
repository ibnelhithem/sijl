# `suggest.py` — "probably yours" and "not you" in `sijl identities`

User page: [`docs/identities.md`](../../identities.md#probably-yours-and-not-you). Issue #1
(decisions D4, D5, D6). The listing it marks: [`authors.py`](authors.md).

## What it does

`suggest(collection, configured, user_email)` reads the collection `authors.listing()` gets
(every author's commits, counted by `report.counted()` with `EVERYONE`) and returns a `Found`:

- `evidence`: by address (casefolded), the `Evidence` that it is probably yours, one per rule
  that holds, strongest first;
- `look_alikes`: by address, a `LookAlike` (its name, and the name of yours it is like) for an
  address with no evidence whose name is within two letters of one of yours;
- `names_left_out`: your names beyond the `YOUR_NAMES_COMPARED` (10) most used, which no
  look-alike was looked for against. The listing says so in one line and in the JSON
  (`your_names_left_out`): a cap is never silent.

It reads no git: every rule is tested with `raw_commit()` (`tests/test_suggest.py`), and the
squash pairing and the "never matched" promise on real histories too
(`tests/test_suggest_counting.py`). `authors.listing()` copies the result onto each `Row`
(`evidence`, `look_alike`); `Row.probably_yours` is "has evidence and is not configured".

```
your addresses = configured ∪ git's user.email
        │
        ├─ user_email     an address of yours that is not configured
        ├─ mailmap        raw → mapped, exactly one of the two yours
        ├─ noreply_login  the account of a noreply address of yours (number, else login)
        ├─ squash         GitHub squash merges of your branch commits only
        └─ name           a name (two words or more) one of your addresses is written with
                                    │
               no evidence + a name within 2 letters of yours → look-alike ("not you")
```

## Why it is built this way

### One step from your addresses, never a chain (D5)

Every rule compares an address with **your addresses**: the configured ones and git's
`user.email` (D3: the user set it, on this machine). An address suggested is never used as a
starting point. With a chain, one wrong step spreads: the old laptop is suggested by your name,
the laptop was also used once as "Sam Colleague", and Sam's real address would follow. Your
names are therefore collected only from commits **written as** one of your addresses, not from
commits a `.mailmap` maps onto one: otherwise a row could be evidence for itself.

### Where your login comes from (D4)

`login()` reads the account out of a GitHub noreply address (`40400001+alexgh@…`, and the older
form without the number) or a GitLab one (`123-alexgh@users.noreply.<host>`): a `Login` of host,
login and number. `same_account()` ties two only on the same host (`alexgh` on GitHub and
`alexgh` on GitLab may be two people), and only to a noreply address of yours:

- both numbers known: the number decides. A renamed account keeps its number
  (`40400001+alexold` and `40400001+alexnew` are one account: the evidence's `detail` is `""`,
  "the same account number as …"), and a login given up and taken by someone else gets a new
  one (`50500001+alexgh` is not `40400001+alexgh`);
- otherwise (GitHub's older form has no number) the login decides.

Rejected:

- *A remote URL's owner* (`github.com/alexgh/app`): it is as often an organisation or a
  colleague's fork. A guess, not evidence.
- *Asking GitHub or GitLab:* Sijl makes no network call (issue #1, "Never").
- *A `--login` flag or setting:* possible later. Today the listing already shows every noreply
  row, and `--author-email` takes one once you recognise it.
- *The local part of another address* (`alexgh@personal.test` → login `alexgh`): a coincidence
  as often as not.

### The squash pairing (D6)

A GitHub "Squash and merge" is authored by the pull request's author under the address GitHub
holds for them: often the noreply address, which the user's own commits never used.
`squash.py` already links a squash of **yours** to its branch commits; here the squash's author
is the unknown, so the pairing runs the other way (`_squashed()`):

- the squash: a commit in `rc.github_commits` that `deliveries.parse_squash()` accepts, not
  written by one of your addresses, taken once however many clones hold it, and counted in the
  first;
- the branch commits: anyone's, on no mainline (`Reach` below `MAINLINE`), from the period and
  the lookback, in the clones holding the squash, written no later than it;
- paired by two of `squash.py`'s signals: a branch tip with the squash's tree, or a subject its
  message names (`squash.message_names()`, `normalise_subject()`);
- evidence when nothing it pairs with is someone else's, **and** a tip pairs whose whole branch
  below is yours, or its title pairs, or every `* ` item its message lists pairs.

The branch below a tip is walked as `squash.py` step 3 walks it, through merges, and each
commit's answer ("it and everything below it are yours") is kept, so every commit is walked once
for all squashes (`_branch_is_yours()`, a loop with a stack: a branch can be any length). Sam's
commit with your fix on top, squashed with the title alone, pairs by tree with your tip; the
walk finds Sam's commit below it, so Sam is not suggested.

Why "every item": GitHub deletes a merged branch, so Sam's pull request's own commits are often
not in your clone. Its message lists them (`* feat: login`, `* address review comments`); one
unrelated commit of yours with the second subject would make "all paired commits are yours"
true. Requiring every listed item to pair closes that. A title alone is enough, though: in a
one-commit pull request the title is the commit's subject, and GitHub copies the commit's body,
whose bullets are not commits.

Cost: each clone's commits are folded once into `_Branches` (per subject and per tip's tree, the
earliest commit and the earliest one not yours), so a squash costs a look-up per name it lists,
never a pass over the commits that share them. Before, a hostile history of thousands of
squash-like commits naming one subject cost squashes × commits
(`test_squash_pairing_grows_linearly_with_squashes_and_commits_sharing_one_subject`).

Rejected: *running `squash.link_squashes()` itself.* It needs to know whose squashes they are
before it starts, asks git which clones are one project (`Projects`), reads lines with `git log
--numstat` for squashes it cannot link, and moves commits in and out of totals; this needs only
"do the pairs belong to you", without git. So it differs from the report's linking in four
named ways: no ticket signal; no "one commit, one squash" (any commit of someone else's with a
listed subject is enough to say no, which errs towards no suggestion); clones are joined only
when they hold the same squash; and a pull request stacked on a colleague's branch is no
evidence.

### Names: folded as the redactor folds them, two words at least

Names are compared with `redact.name_key()`, the redactor's own folding (case, accents, dashes,
blanks), so `ALEX  EXÄMPLE` is `Alex Example` here exactly as it is in the digest. A one-word
name (`alex`, `root`, `ubuntu`) is never evidence and never a look-alike.

### Look-alikes: two letters, and stopped early

`within_two_letters()` is a Levenshtein distance computed only near the diagonal: a cell more
than two from it is more than two anyway, so it holds `far` (3), and every value is capped
there. A row costs five cells, and the walk stops as soon as a row is all `far`, a few letters
into two different names. It never starts when the lengths differ by more than two or a "name"
is longer than 100 characters. `test_within_two_letters_agrees_with_the_full_distance` checks it
against the full distance on 3,000 random pairs.

Each other address is compared with your `YOUR_NAMES_COMPARED` most used names only. Without
that bound, a history that writes thousands of names with your address cost others' names ×
your names (1,000 of each: several seconds); with it the cost grows with the other names alone
(`test_look_alikes_compare_your_most_used_names_only_and_say_how_many_were_left_out`). Real
people have a handful of names, so the cap bites only on a hostile history, and then the listing
says how many were left out. Rejected: *an index of every name with up to two letters deleted*:
no cap, but up to 5,000 strings per name of 100 characters, so the same hostile history costs
memory instead.

The very same name is not a look-alike: it is the `name` rule, a suggestion with its evidence.

## Gotchas

- **Never let a suggestion count.** `suggest.py` returns marks; only `IdentitySet` decides what
  `report` counts. `tests/test_suggest_counting.py` checks through `build_report()` that a
  look-alike and a person with your very name add nothing to your total.
- **A suggestion never changes `status`** in the JSON: `not_counted` stays true until the
  address is configured. `probably_yours` and `not_you` are new values in the existing `marks`
  list, and `evidence`, `not_you` and `your_names_left_out` are new fields: additive, so
  `schema_version` stays 1 and the user docs tell consumers to read `marks` as a set.
  `tests/test_cli_identities.py` pins the marks, so a change there is seen.
- **Evidence for an address with no row is dropped**: a `.mailmap` can map one of yours onto an
  address that wrote nothing in the period. The `(no address)` row is never suggested nor a
  look-alike: nothing can be added for it.
- **Each commit once.** `_commits()` skips a SHA already seen in an earlier clone, so a merge
  in two clones is one merge in the `name` and `mailmap` counts, as in the row's own counts.
- **Known gaps** (named in the user docs): a branch in a clone that does not hold the squash is
  not paired; a pull request of yours stacked on a colleague's branch is no evidence. Suggested
  wrongly: someone with exactly your name, a colleague whose pull request holds only your
  commits, and a colleague's one-commit pull request whose title is the very subject of an
  unmerged commit of yours while their own commit is gone. The evidence line says why, so the
  user can tell.
