"""Who "you" are: a set of exact email addresses, compared case-insensitively.

Never a name, and never a substring: real repositories hold a different person whose name looks
like yours. Both the raw author email and the one after the repository's .mailmap are checked.

`EVERYONE` is the one other `Matcher`: it lets every author through, so `sijl identities` can
count each address with the report's own rules (collect.py, normalize.py) before anyone is
"you". It only ever lists; the report is always given an `IdentitySet`.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Protocol

from sijl.models import RawCommit


class Matcher(Protocol):
    """Whose commits collect.py keeps: yours (`IdentitySet`), or every author's (`EVERYONE`)."""

    def matches(self, commit: RawCommit) -> bool: ...


@dataclass(frozen=True)
class IdentitySet:
    emails: frozenset[str]

    @classmethod
    def from_emails(cls, emails: Iterable[str]) -> IdentitySet:
        cleaned = frozenset(e.strip().casefold() for e in emails if e.strip())
        if not cleaned:
            raise ValueError("at least one author email is needed")
        return cls(cleaned)

    def matches(self, commit: RawCommit) -> bool:
        return self.matches_email(commit.author_email_raw, commit.author_email)

    def matches_email(self, *emails: str) -> bool:
        """True when any of `emails` (a commit's raw and mailmapped author email) is yours."""
        return any(email.casefold() in self.emails for email in emails)


@dataclass(frozen=True)
class Everyone:
    """Every author's commits: what `sijl identities` reads, to count each address the way the
    report would. Never a way to decide who you are."""

    def matches(self, commit: RawCommit) -> bool:
        return True


EVERYONE = Everyone()
