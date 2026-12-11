# 0011. A kept copy of the requests is opt-in, written before the question, and made once

**Status:** proposed
**Date:** 2026-12-08
**Issue:** #3

## Context

`sijl ask` shows what it will send before it asks. A request too long for the screen goes into a
private temporary folder (0700, a 0600 file) that is removed on every way the command can end, so
the evidence never lingers. Some users want the opposite for one command: to keep exactly what
Claude received, to read it later, compare two runs, or show what a tool was given.

The file holds the user's evidence (commit subjects, titles, repository names, ticket keys;
colleagues redacted as sent). The rules that keep the report file out of repositories and git's
own files exist already (`outfile.py`, ADR 0009), and so does the exact form of a request as a
file (`ai.render_exact()`, whose sha256 the summary shows).

## Decision

1. **Opt-in, per command, no default place**: `sijl ask --preview-file PATH`; no config key.
   Without it, nothing changes.
2. **Every request, short or long, written before its preview is shown and before the
   question** (`ai.Session`'s `keep`), flushed and `fsync`ed: it exists when the answer is no or
   when `--yes` sends at once. A long request's summary names the kept file; no temporary copy is
   made.
3. **The `--out` rules, plus "a new file only"**: checked before the scan, again with every
   repository found, and a third time when the file is made (`outfile.check_new()`,
   `create_new()`): `O_CREAT | O_EXCL | O_NOFOLLOW`, mode 0600, in the folder the path leads to,
   opened one component at a time without following links. As for `--out`, a symbolic link on
   the way is followed only outside every repository and git's own files; the name itself is
   never followed. Any existing name — file, link, dangling link, hard link, folder — and a folder
   the user cannot write in are refused at the checks (exit 2); a name taken after them is
   refused when the file is made (exit 4, nothing sent).
4. **Made once, kept open, appended to**: later requests of an interactive session go into the
   very file created, each after a heading line; request 1 has none, so a one-request file is
   exactly `render_exact()` and its sha256 is the one on screen. Each request's own sha256 is
   shown.
5. **Failures end the command before anything more is sent**: a refusal at the checks is a
   usage error; a file that cannot be made, or a write that fails later, is an `AiError` (exit
   4), as for the temporary folder. The file is unbuffered and closed quietly after a failure, so
   no bytes wait to be written after the screen said the request could not be kept: the review
   found a full disk turning the clean exit into a traceback when a buffered file was closed.

## Alternatives considered

- **Keep the temporary file instead of removing it.** Rejected: the folder is made in `TMPDIR`,
  a place the user did not choose and others may clean, and keeping it would change the default
  that no copy outlives the command.
- **Overwrite or truncate an existing file.** Rejected: a typo could destroy a file, and a link
  at that name would send the evidence somewhere else. `O_EXCL` refuses every existing name in
  one system call, with no window between a check and the open.
- **One file per request (`PATH`, `PATH.2`, …).** Rejected: names Sijl invents are names the
  user did not check; one file with headings keeps one place, and each request's sha256 still
  identifies its bytes.
- **Reopen the file by name for each request.** Rejected: a file swapped in between requests
  would receive the next one; the open file object cannot be redirected.
- **Write after the question, only what was sent.** Rejected: the issue's users want the
  requests they refused too, and the file must not depend on the answer.

## Consequences

- A kept file is the user's to manage: Sijl never removes or rotates it, and the docs say it
  holds the evidence.
- With the flag, the private temporary folder is never made for that command.
- A later change to what a request holds (`render_exact()`) changes what is kept, by design: the
  kept bytes are always the sent bytes.
