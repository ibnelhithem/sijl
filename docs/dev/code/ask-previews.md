# `ai.Session` and `cli.ask_command`: previews, saved and kept requests

User page: [`docs/ai.md`](../../ai.md#what-is-sent-and-when). Issue #3 (`--preview-file`),
[ADR 0011](../decisions/0011-keep-the-requests-sent.md). This note covers where a request's text
goes before it is sent; how it is built, redacted and checked is in the modules' docstrings.

## What it does

```
ai.render_preview(payload, destination=…)   → the preview shown on screen (escaped)
ai.render_exact(payload, destination=…)     → the request as a file holds it: texts byte for byte
ai.render_summary(…, full=exact, saved_to=) → a long request's screen: sizes, where, sha256
ai.render_kept(exact, where)                → the line after a short preview when it is kept
ai.Session(sender, show, confirm, save=None, keep=None).send(payload)
cli._PreviewFiles   (save)  a private temporary folder, removed when the command ends
cli._KeptRequests   (keep)  the one new file `--preview-file` names, kept
```

`Session.send()` builds the preview, then, before anything is shown, asked or sent:

- with `keep` (`--preview-file`): `keep(render_exact(…))` writes the request and returns where;
  a long preview becomes `render_summary(…, saved_to=where)`, a short one gets `render_kept()`
  after it. `save` is not called: no temporary copy is made;
- without `keep`, with `save` (the default for `ask`): only a preview longer than
  `PREVIEW_MAX_CHARS` is saved, to `_PreviewFiles`, and summarised;
- then the preview is shown, the question asked (unless the user already said yes, or `--yes`),
  and only then the request sent.

## Why it is built this way

### Kept before the question (D5)

The file must exist when the answer is no: someone keeping requests for an audit keeps the ones
they refused too. So `keep` runs first, and `_KeptRequests` flushes and `fsync`s each request
before returning: a crash or a `kill` after the preview cannot leave a half-written request
that the screen called kept.

### One file, made once, kept open (D3)

`outfile.create_new()` makes the file at the first request, exclusively and owner-only, in the
folder opened without links (a link on the way is followed only outside every repository, as for
`--out`), unbuffered; `_KeptRequests` keeps that file object and appends every later request to
it, looping until every byte is written. Reopening by name for each request would let a file swapped in between (a link to
someone's hook) receive the next one. A later request follows a heading line
(`───── request 2 ─────`); request 1 has none, so a one-request file is exactly `render_exact()`
and its sha256 is the screen's. Each request's `render_kept()` line, or summary, gives the
sha256 of that request's own bytes.

### Checked three times (D2)

The path is checked before the scan (`check_new()` with no places: what is on disk, that the
name is free, and that the user may write in its folder), again after it with every repository found (`Report.discovered`, as `--out` since
#49), and a third time when the file is made. The first check makes a typo cost nothing; the last
decides on the folder actually written into.

### Failures

A refusal before the scan, or after it, is a usage error (exit 2) from `cli._out()`. A file that
cannot be made or written at the first or a later request (a full disk, a name that appeared
since the check) is an `ai.AiError` (exit 4): the command ends with the reason and nothing more
is sent, as `_PreviewFiles` does for a temporary folder it cannot write. The file is closed
first, quietly: every request in it is already on disk, and an error closing it must not replace
the clean exit with a traceback (the review's full-disk case). The path shown on screen goes
through `printable()`, so a newline in it cannot forge a line of the summary.

## What a change must keep

- **Nothing outlives the command without the flag**: `_PreviewFiles` removes its folder on every
  way out (its docstring lists them).
- **Kept means written**: `keep` returns only after the bytes are on disk.
- **The kept bytes are the sent bytes**: `render_exact()` of the payload `send()` is about to
  send, never a re-rendering.
- **No reopening by name**: append to the file `create_new()` returned.
