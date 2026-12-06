# The fields a template can read

Your own template (`sijl report --template FILE`, see [the report](report.md#your-own-template---template))
reads the report's numbers and evidence by name. This page lists every name, what kind of value
it is, and the Sijl version it was added in.

## How to read the list

- A **path** says where a field is: `totals.commits` is the field `commits` of the group
  `totals`. `[]` means each item of a list, so `repositories[].name` is what `repo.name` prints
  in `{% for repo in repositories %}`.
- **Kinds:**
  - *text from your repositories*: names, subjects, titles. Always made safe, wherever you print
    it.
  - *text Sijl wrote*: sentences, dates, labels and links, already formatted.
  - *number*, *yes or no*: as they are.
  - *list*: loop over it with `{% for … in … %}`.
  - *group*: read its fields with a dot.
  - *…, or none*: some reports have nothing there. Test it first: `{% if streak.first %}`.
- **Since** is the Sijl version that added the field.

## Which version your template was written for

`{{ context_version }}` is the version of this list. It is 1 today.

- A new field keeps it.
- A field renamed, removed or changed in meaning raises it, only in a major release of Sijl, and
  the changelog names the field.
- If your template uses a field that was renamed or removed, it stops with the replacement and the
  version that changed it, for example `'total' was renamed to 'totals.commits' in context version
  2 (see the CHANGELOG)`.

A template can also check the version itself, for example
`{% if context_version is not defined or context_version != 1 %}This template was written for
version 1.{% endif %}` (Sijl 1.0.2 and earlier have no `context_version`: `is not defined`
keeps such a template working there too).

## Every field

The first table says what each top-level field holds; the second lists every path.

<!-- generated from src/sijl/render/fields.py -->

| Field | What it holds |
|---|---|
| `appendix_note` | the sentence above the appendix |
| `caveats` | every Caveats line (not readable in a custom template: Sijl adds them after it) |
| `context_version` | this list's version: raised only when a field is renamed, removed or changes kind |
| `delivered` | merge requests and pull requests, grouped as *Delivered* shows them |
| `emails` | your configured addresses |
| `footer` | the closing line (not readable in a custom template: Sijl adds it after it) |
| `generated` | the day the report was made, YYYY-MM-DD |
| `highlights` | the busiest month, the largest deliveries, the most active tickets |
| `kinds` | the kinds of work and your review categories, with their shares |
| `months` | each month of the period, with its commits and active days |
| `not_pushed` | your commits on no remote branch, per repository |
| `period` | the period: its first and last day, how it was chosen and counted |
| `person` | your name, as the title shows it |
| `quiet` | the repositories read with no commit of yours in the period |
| `repositories` | each repository with commits of yours, busiest first, with every commit |
| `shares_note` | the sentence under the kinds' shares |
| `streak` | your longest run of weekdays with commits |
| `summary` | the summary paragraph |
| `tickets` | the tickets your work names, and the prefixes that look like projects |
| `totals` | every total of the report |
| `version` | the Sijl version that made the report |

| Field | Kind | Since |
|---|---|---|
| `appendix_note` | text Sijl wrote | 1.0.0 |
| `caveats` | list | 1.0.0 |
| `caveats[]` | text Sijl wrote | 1.0.0 |
| `context_version` | number | 1.1.0 |
| `delivered` | group | 1.0.0 |
| `delivered.groups` | list | 1.0.0 |
| `delivered.groups[]` | group | 1.0.0 |
| `delivered.groups[].heading` | text Sijl wrote | 1.0.0 |
| `delivered.groups[].repos` | list | 1.0.0 |
| `delivered.groups[].repos[]` | group | 1.0.0 |
| `delivered.groups[].repos[].count` | number | 1.0.0 |
| `delivered.groups[].repos[].name` | text from your repositories | 1.0.0 |
| `delivered.groups[].repos[].rows` | list | 1.0.0 |
| `delivered.groups[].repos[].rows[]` | group | 1.0.0 |
| `delivered.groups[].repos[].rows[].commits` | number | 1.0.0 |
| `delivered.groups[].repos[].rows[].merged` | text Sijl wrote | 1.0.0 |
| `delivered.groups[].repos[].rows[].merged_by` | text Sijl wrote, or none | 1.0.0 |
| `delivered.groups[].repos[].rows[].request` | text Sijl wrote | 1.0.0 |
| `delivered.groups[].repos[].rows[].squash` | yes or no | 1.0.0 |
| `delivered.groups[].repos[].rows[].tickets` | list | 1.0.0 |
| `delivered.groups[].repos[].rows[].tickets[]` | text from your repositories | 1.0.0 |
| `delivered.groups[].repos[].rows[].title` | text from your repositories | 1.0.0 |
| `delivered.groups[].repos[].rows[].your_commits` | text Sijl wrote, or none | 1.0.0 |
| `delivered.groups[].yours` | yes or no | 1.0.0 |
| `delivered.paragraph` | text Sijl wrote | 1.0.0 |
| `delivered.tickets_column` | yes or no | 1.0.0 |
| `emails` | list | 1.0.0 |
| `emails[]` | text from your repositories | 1.0.0 |
| `footer` | text Sijl wrote | 1.0.0 |
| `generated` | text Sijl wrote | 1.0.0 |
| `highlights` | group | 1.0.0 |
| `highlights.deliveries` | list | 1.0.0 |
| `highlights.deliveries[]` | group | 1.0.0 |
| `highlights.deliveries[].commits` | number | 1.0.0 |
| `highlights.deliveries[].merged` | text Sijl wrote | 1.0.0 |
| `highlights.deliveries[].repo` | text from your repositories | 1.0.0 |
| `highlights.deliveries[].request` | text Sijl wrote | 1.0.0 |
| `highlights.deliveries[].squash` | yes or no | 1.0.0 |
| `highlights.deliveries[].title` | text from your repositories | 1.0.0 |
| `highlights.deliveries[].yours` | number | 1.0.0 |
| `highlights.deliveries_of` | number | 1.0.0 |
| `highlights.month` | group, or none | 1.0.0 |
| `highlights.month.active_days` | number | 1.0.0 |
| `highlights.month.commits` | number | 1.0.0 |
| `highlights.month.label` | text Sijl wrote | 1.0.0 |
| `highlights.note` | text Sijl wrote | 1.0.0 |
| `highlights.shown` | yes or no | 1.0.0 |
| `highlights.tickets` | list | 1.0.0 |
| `highlights.tickets[]` | group | 1.0.0 |
| `highlights.tickets[].commits` | number | 1.0.0 |
| `highlights.tickets[].deliveries` | number | 1.0.0 |
| `highlights.tickets[].first` | text Sijl wrote | 1.0.0 |
| `highlights.tickets[].key` | text from your repositories | 1.0.0 |
| `highlights.tickets[].last` | text Sijl wrote | 1.0.0 |
| `highlights.tickets[].link` | text Sijl wrote, or none | 1.1.0 |
| `highlights.tickets[].named` | text Sijl wrote | 1.0.0 |
| `highlights.tickets_of` | number | 1.0.0 |
| `kinds` | group | 1.0.0 |
| `kinds.breaking` | text Sijl wrote, or none | 1.0.0 |
| `kinds.categories` | list | 1.0.0 |
| `kinds.categories[]` | group | 1.0.0 |
| `kinds.categories[].commits` | number | 1.0.0 |
| `kinds.categories[].label` | text Sijl wrote | 1.0.0 |
| `kinds.categories[].name` | text Sijl wrote | 1.0.0 |
| `kinds.categories[].share` | text Sijl wrote, or none | 1.0.0 |
| `kinds.kinds` | list | 1.0.0 |
| `kinds.kinds[]` | group | 1.0.0 |
| `kinds.kinds[].commits` | number | 1.0.0 |
| `kinds.kinds[].kind` | text Sijl wrote | 1.0.0 |
| `kinds.kinds[].share` | text Sijl wrote, or none | 1.0.0 |
| `kinds.note` | text Sijl wrote | 1.0.0 |
| `months` | list | 1.0.0 |
| `months[]` | group | 1.0.0 |
| `months[].active_days` | number | 1.0.0 |
| `months[].commits` | number | 1.0.0 |
| `months[].label` | text Sijl wrote | 1.0.0 |
| `not_pushed` | group | 1.0.0 |
| `not_pushed.count` | number | 1.0.0 |
| `not_pushed.repos` | list | 1.0.0 |
| `not_pushed.repos[]` | group | 1.0.0 |
| `not_pushed.repos[].count` | number | 1.0.0 |
| `not_pushed.repos[].name` | text from your repositories | 1.0.0 |
| `not_pushed.repos[].rows` | list | 1.0.0 |
| `not_pushed.repos[].rows[]` | group | 1.0.0 |
| `not_pushed.repos[].rows[].commit` | text Sijl wrote | 1.0.0 |
| `not_pushed.repos[].rows[].date` | text Sijl wrote | 1.0.0 |
| `not_pushed.repos[].rows[].subject` | text from your repositories | 1.0.0 |
| `not_pushed.repos[].rows[].where` | text Sijl wrote | 1.0.0 |
| `not_pushed.sentence` | text Sijl wrote, or none | 1.0.0 |
| `period` | group | 1.0.0 |
| `period.described` | text Sijl wrote | 1.0.0 |
| `period.end` | text Sijl wrote | 1.0.0 |
| `period.first_day` | text Sijl wrote | 1.0.0 |
| `period.label` | text Sijl wrote | 1.0.0 |
| `period.last_day` | text Sijl wrote | 1.0.0 |
| `period.rule` | text Sijl wrote | 1.0.0 |
| `period.start` | text Sijl wrote | 1.0.0 |
| `period.to_date` | yes or no | 1.0.0 |
| `person` | text from your repositories | 1.0.0 |
| `quiet` | list | 1.0.0 |
| `quiet[]` | text from your repositories | 1.0.0 |
| `repositories` | list | 1.0.0 |
| `repositories[]` | group | 1.0.0 |
| `repositories[].commits` | number | 1.0.0 |
| `repositories[].name` | text from your repositories | 1.0.0 |
| `repositories[].path` | text from your repositories | 1.0.0 |
| `repositories[].projects` | list | 1.0.0 |
| `repositories[].projects[]` | text Sijl wrote | 1.0.0 |
| `repositories[].rows` | list | 1.0.0 |
| `repositories[].rows[]` | group | 1.0.0 |
| `repositories[].rows[].commit` | text Sijl wrote | 1.0.0 |
| `repositories[].rows[].date` | text Sijl wrote | 1.0.0 |
| `repositories[].rows[].sha` | text Sijl wrote | 1.0.0 |
| `repositories[].rows[].subject` | text from your repositories | 1.0.0 |
| `repositories[].share` | text Sijl wrote | 1.0.0 |
| `shares_note` | text Sijl wrote | 1.0.0 |
| `streak` | group | 1.0.0 |
| `streak.first` | text Sijl wrote, or none | 1.0.0 |
| `streak.last` | text Sijl wrote, or none | 1.0.0 |
| `streak.weekdays` | number | 1.0.0 |
| `summary` | text Sijl wrote | 1.0.0 |
| `tickets` | group | 1.0.0 |
| `tickets.positions_note` | text Sijl wrote | 1.0.0 |
| `tickets.projects` | list | 1.0.0 |
| `tickets.projects[]` | text from your repositories | 1.0.0 |
| `tickets.requests_column` | yes or no | 1.0.0 |
| `tickets.rows` | list | 1.0.0 |
| `tickets.rows[]` | group | 1.0.0 |
| `tickets.rows[].commits` | number | 1.0.0 |
| `tickets.rows[].deliveries` | number | 1.0.0 |
| `tickets.rows[].first` | text Sijl wrote | 1.0.0 |
| `tickets.rows[].key` | text from your repositories | 1.0.0 |
| `tickets.rows[].last` | text Sijl wrote | 1.0.0 |
| `tickets.rows[].link` | text Sijl wrote, or none | 1.1.0 |
| `tickets.sentence` | text Sijl wrote, or none | 1.0.0 |
| `tickets.shown` | yes or no | 1.0.0 |
| `tickets.suggestions` | list | 1.0.0 |
| `tickets.suggestions[]` | group | 1.0.0 |
| `tickets.suggestions[].commits` | number | 1.0.0 |
| `tickets.suggestions[].example` | text from your repositories | 1.0.0 |
| `tickets.suggestions[].in_position` | number | 1.0.0 |
| `tickets.suggestions[].prefix` | text from your repositories | 1.0.0 |
| `tickets.suggestions_more` | number | 1.0.0 |
| `totals` | group | 1.0.0 |
| `totals.active_days` | number | 1.0.0 |
| `totals.breaking` | number | 1.0.0 |
| `totals.commits` | number | 1.0.0 |
| `totals.delivered` | number | 1.0.0 |
| `totals.delivered_by_you` | number | 1.0.0 |
| `totals.delivered_squashed` | number | 1.0.0 |
| `totals.merged_for_others` | number | 1.0.0 |
| `totals.non_conventional` | number | 1.0.0 |
| `totals.not_pushed` | number | 1.0.0 |
| `totals.quiet_repositories` | number | 1.0.0 |
| `totals.repositories` | number | 1.0.0 |
| `totals.repositories_scanned` | number | 1.0.0 |
| `totals.tickets` | number | 1.0.0 |
| `totals.with_ticket` | number | 1.0.0 |
| `version` | text Sijl wrote | 1.0.0 |

<!-- end of the generated list -->

## See also

- [The report: your own template](report.md#your-own-template---template)
- [Why the list is versioned this way](dev/decisions/0007-versioned-template-fields.md)
- [All user docs](README.md)
