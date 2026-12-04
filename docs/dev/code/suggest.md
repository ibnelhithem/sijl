# `suggest.py` — "probably yours" and "not you" in `sijl identities`

User page: [`docs/identities.md`](../../identities.md#probably-yours-and-not-you). Issue #1
(decisions D4, D5, D6 of [ADR 0005](../decisions/0005-sijl-identities.md)). The listing it marks: [`authors.py`](authors.md).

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
  first, if it is in the period (`rc.commits`: the lookback is read to pair, not to count);
- the branch commits: anyone's, on no mainline (`Reach` below `MAINLINE`), from the period and
  the lookback, in the clones holding the squash, written no later than it;
- paired by two of `squash.py`'s signals, a subject its message names (`squash.message_names()`,
  `normalise_subject()`) or a branch tip with the squash's tree, depending on its message:
  - it lists `* ` items (GitHub's default lists the pull request's commits): every item pairs
    with a commit's subject, or the title pairs with a commit whose own message lists exactly
    these items (a one-commit pull request: GitHub copies the commit's message);
  - it lists none: a tip pairs whose whole branch below is yours, or the title pairs;
- **against**: anything it names (title or item) pairs with someone else's commit, or its tree
  with a tip whose branch holds one, in **any** clone. Such an address gets no squash evidence
  from any of its squashes.

The branch below a tip is walked as `squash.py` step 3 walks it, through merges, down to a
commit read on a mainline (`Reach.MAINLINE`, a `Mainline`'s merges and base). Each commit gets
one of three answers, kept so every commit is walked once for all squashes
(`_branch_is_yours()`, a loop with a stack: a branch can be any length): it and everything below
it are yours (`True`), one is someone else's (`False`), or one was never read (`None`: written
before the lookback and rebased since, a copy collapsed by `normalize.py`, a shallow clone's
end). A tip pairs only on `True`, and only `False` is evidence against: not knowing is neither.
Sam's commit with your fix on top, squashed with the title alone, pairs by tree with your tip;
the walk finds Sam's commit below it (`False`), so Sam is not suggested, and if Sam's commit was
never read (`None`), the tip pairs with nothing.

Why every item, and why the title is not enough beside them: GitHub deletes a merged branch, so
a pull request's own commits are often not in your clone. Sam may open a pull request from your
branch (its title is then your commit's subject) and push a commit of Sam's own; the message
lists both, and only yours is here. Pairing the title alone would make Sam's address yours.
Requiring every listed item closes that, and the exception is exact: a one-commit pull request's
message is the commit's own, so the title pairs together with exactly the items that commit's
message lists.

Why one squash against sinks the address: the rule counts squashes, and a colleague's address
authors many squashes of the colleague's own commits. One of them holding only your commits
(you pushed the fix to their branch) would otherwise read "it authored 1 GitHub squash merge of
your commits". Your own noreply address rarely squash-merges a colleague's commit; when it does,
it loses the squash line (and usually keeps the `name` one). Every rule here errs the same way:
towards no suggestion.

Cost: each clone's commits are folded once into `_Branches` (per subject, per subject with its
items, and per tip's tree: the earliest commit, and the earliest one not yours), so a squash
costs a look-up per name it lists, never a pass over the commits that share them. Before, a
hostile history of thousands of squash-like commits naming one subject cost squashes × commits
(`test_squash_pairing_grows_linearly_with_squashes_and_commits_sharing_one_subject`).

Rejected: *running `squash.link_squashes()` itself.* It needs to know whose squashes they are
before it starts, asks git which clones are one project (`Projects`), reads lines with `git log
--numstat` for squashes it cannot link, and moves commits in and out of totals; this needs only
"do the pairs belong to you", without git. So it differs from the report's linking in five
named ways: no ticket signal; no "one commit, one squash" (any commit of someone else's with a
listed subject is enough to say no, which errs towards no suggestion); clones are joined only
when they hold the same squash (evidence against is looked for in every clone); a squash that
lists items needs every one; and a pull request stacked on a colleague's branch is no
evidence.

### Names: folded as the redactor folds them, two words at least

Names are compared with `redact.name_key()`, the redactor's own folding (case, accents, dashes,
blanks), so `ALEX  EXÄMPLE` is `Alex Example` here exactly as it is in the digest. A one-word
name (`alex`, `root`, `ubuntu`) is never evidence and never a look-alike.

### Look-alikes: two letters, in a few string comparisons

`within_two_letters()` decides "a Levenshtein distance of two or less" exactly, without the
distance table. The letters both names start and end with change nothing, so they are cut off
(`_shared()` finds how many by halving: a few slice comparisons, in C). What is left starts with
an edit, made one of three ways (a letter replaced, deleted or inserted), and after it the two
must be equal or one edit apart, and that edit can only be at the end, because the last letters
differ (`_one_apart()`). That is some thirty comparisons of slices at most, whatever the
names: a table, even one kept near its diagonal and stopped early, cost a hundred rows for two
names of a hundred letters alike until their last ones, which a hostile history can write by
the thousand (several seconds for 4,000 such names). It is never run when the lengths differ
by more than two or a "name" is longer than 100 characters. Two tests check it against the full
distance: every pair of words over two letters up to six long and three letters up to four,
and 3,000 random pairs. Each name is compared once (`like`, by name key), however many
addresses write it.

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
  not paired; a pull request of yours stacked on a colleague's branch, or forked before the
  lookback, is no evidence; an address that ever squash-merged a colleague's commit, or whose
  squash names a subject a colleague also used, gets no squash evidence. Suggested wrongly:
  someone with exactly your name; a colleague whose pull request holds only your commits and
  who squash-merged nothing else here; a colleague's squash that lists no items and whose title
  is the very subject of an unmerged commit of yours, or whose tree is exactly one of your tips
  (the same lockfile update made twice from the same start), while their own commit is gone.
  The evidence line says why, so the user can tell.
- **git's `user.email` seeds every rule**, as a configured address does (D3, D5): a repository
  whose own config holds a colleague's address (a folder copied from them) makes that address
  "yours" for one step. It is marked on its row, so the user sees where it came from.
