"""`ai.Session`'s `keep` (issue #3, `sijl ask --preview-file`): every request, short or long, is
handed over whole (`render_exact()`) before its preview is shown and before the question is
asked, so it is kept even when the answer is no. The screen says where it was kept, with the
request's lines, bytes and sha256; a long request's summary names the kept file, and no
temporary copy is made."""

import hashlib

from sijl import ai
from tests.test_ai_conversation import FIRST
from tests.test_ai_long_preview import LONG, Fake
from tests.test_ai_preview import DESTINATION, payload

KEPT = "~/ai/request.txt, request 1"


def kept_line(exact: str) -> str:
    data = exact.encode("utf-8")
    return (
        f"Kept in {KEPT}: {exact.count(chr(10)):,} lines, {len(data):,} bytes, "
        f"sha256 {hashlib.sha256(data).hexdigest()}\n"
    )


def keeping(network, kept: list[str], shown: list[str], confirm=None, save=None) -> ai.Session:
    def keep(text: str) -> str:
        kept.append(text)
        return KEPT

    return ai.Session(sender=Fake(network), show=shown.append, confirm=confirm, save=save,
                      keep=keep)  # fmt: skip


def test_a_short_request_is_kept_before_its_preview_and_the_screen_says_where(network) -> None:
    kept, shown = [], []

    def confirm(question: str) -> bool:
        assert kept == [ai.render_exact(payload(), destination=DESTINATION)]
        network.consent()
        return True

    def show(text: str) -> None:
        assert kept, "kept before anything is shown"
        shown.append(text)

    def keep(text: str) -> str:
        kept.append(text)
        return KEPT

    session = ai.Session(sender=Fake(network), show=show, confirm=confirm, keep=keep)
    session.send(payload())
    exact = ai.render_exact(payload(), destination=DESTINATION)
    assert shown[0] == ai.render_preview(payload(), destination=DESTINATION) + kept_line(exact)


def test_a_request_answered_no_is_still_kept(network) -> None:
    kept, shown = [], []
    fake_no = keeping(network, kept, shown, confirm=lambda question: False)
    assert fake_no.send(payload()) is None
    assert kept == [ai.render_exact(payload(), destination=DESTINATION)]
    assert network.used == []


def test_a_long_request_is_summarised_with_the_kept_file_and_no_temporary_copy(network) -> None:
    network.consent()
    kept, shown, saved = [], [], []

    def save(text: str) -> str:
        saved.append(text)
        return "/tmp/sijl-ask-x/request-1.txt  (deleted when this command ends)"

    sent = payload(digest=LONG, question=FIRST)
    keeping(network, kept, shown, save=save).send(sent)
    exact = ai.render_exact(sent, destination=DESTINATION)
    assert saved == [] and kept == [exact]
    assert shown[0] == ai.render_summary(sent, destination=DESTINATION, full=exact, saved_to=KEPT)


def test_every_request_of_a_session_is_kept(network) -> None:
    network.consent()
    kept, shown = [], []
    session = keeping(network, kept, shown)
    session.send(payload())
    session.send(payload(question=FIRST))
    assert kept == [
        ai.render_exact(payload(), destination=DESTINATION),
        ai.render_exact(payload(question=FIRST), destination=DESTINATION),
    ]


def test_without_keep_nothing_changes(network) -> None:
    network.consent()
    shown: list[str] = []
    ai.Session(sender=Fake(network), show=shown.append, confirm=None).send(payload())
    assert shown[0] == ai.render_preview(payload(), destination=DESTINATION)
