"""The glasses session mirrored on the platform (orchestrator/live_feed.py)."""

import asyncio

import pytest

from orchestrator import live_feed


@pytest.fixture
def sid(request):
    student = "feed-" + request.node.name
    live_feed._feeds.pop(student, None)
    yield student
    live_feed._feeds.pop(student, None)


def kinds(student, after=0):
    return [(e["kind"], e.get("text")) for e in live_feed.since(student, after)["events"]]


def test_messages_to_the_glasses_become_timeline_events(sid):
    live_feed.start(sid, "s1")
    for msg in ({"type": "audio", "data": "…"}, {"type": "transcript", "text": "  "},
                {"type": "transcript", "text": "Salam"}, {"type": "reply_text", "text": "Chouf l'étape 2."},
                {"type": "photo_request", "caption": "Montre la feuille"}, {"type": "error", "message": "oups"},
                {"type": "ready"}, {}):
        live_feed.on_sent(sid, msg)
    assert kinds(sid) == [("session_start", None), ("student", "Salam"), ("tutor", "Chouf l'étape 2."),
                          ("photo_request", "Montre la feuille"), ("error", "oups")]
    feed = live_feed.since(sid)
    assert feed["active"] is True and feed["session_id"] == "s1" and feed["elapsed"] is not None


def test_only_photos_from_the_glasses_are_shown(sid, monkeypatch):
    live_feed.on_received(sid, {"type": "audio", "data": "x"})
    live_feed.on_received(sid, {"type": "photo", "data": "QUJD"})
    live_feed.on_received(sid, {"type": "photo", "data": "data:image/png;base64,QUJD"})
    monkeypatch.setattr(live_feed, "MAX_PHOTO_B64", 3)
    live_feed.on_received(sid, {"type": "photo", "data": "QUJD"})  # too big: "photo reçue" without the picture
    pictures = [e["picture"] for e in live_feed.since(sid)["events"]]
    assert pictures == ["data:image/jpeg;base64,QUJD", "data:image/png;base64,QUJD", ""]


def test_since_returns_only_newer_events_and_end_closes(sid):
    live_feed.start(sid, "s2")
    live_feed.set_page(sid, [{"text": "x = 2", "struck": False}])
    first = live_feed.since(sid)["seq"]
    live_feed.on_sent(sid, {"type": "transcript", "text": "W daba?"})
    live_feed.end(sid, {"next_step": "QCM"})
    newer = live_feed.since(sid, first)
    assert [e["kind"] for e in newer["events"]] == ["student", "session_end"]
    assert newer["active"] is False and newer["elapsed"] is None
    assert newer["page"] == [{"text": "x = 2", "struck": False}]


def test_wrap_copies_both_directions_and_survives_feed_errors(sid, monkeypatch):
    sent = []

    async def receive():
        return {"type": "photo", "data": "QUJD"}

    async def send(msg):
        sent.append(msg)
        return "ok"

    receive2, send2 = live_feed.wrap(sid, "s3", receive, send)
    assert asyncio.run(send2({"type": "reply_text", "text": "Bravo"})) == "ok"
    assert asyncio.run(receive2()) == {"type": "photo", "data": "QUJD"}
    assert [k for k, _ in kinds(sid)] == ["session_start", "tutor", "photo"]

    def boom(*a, **k):
        raise RuntimeError("feed down")

    monkeypatch.setattr(live_feed, "on_sent", boom)
    monkeypatch.setattr(live_feed, "on_received", boom)
    assert asyncio.run(send2({"type": "reply_text", "text": "Encore"})) == "ok"  # the glasses still get it
    assert asyncio.run(receive2())["type"] == "photo"
    assert len(sent) == 2


def test_the_feed_keeps_the_latest_events_only(sid, monkeypatch):
    live_feed._feeds.pop(sid, None)
    monkeypatch.setattr(live_feed, "MAX_EVENTS", 3)
    for i in range(5):
        live_feed.publish(sid, "tutor", text=str(i))
    feed = live_feed.since(sid)
    assert [e["text"] for e in feed["events"]] == ["2", "3", "4"] and feed["seq"] == 5


def test_a_photo_that_is_not_a_plain_picture_is_not_shown(sid):
    for data in ("data:image/svg+xml;base64,PHN2Zz4=", "data:text/html,<script>alert(1)</script>",
                 "data:image/png,not-base64"):
        live_feed.on_received(sid, {"type": "photo", "data": data})
    for data in ("data:image/jpeg;base64,QUJD", "data:image/webp;base64,QUJD"):
        live_feed.on_received(sid, {"type": "photo", "data": data})
    pictures = [e["picture"] for e in live_feed.since(sid)["events"] if e["kind"] == "photo"]
    assert pictures == ["", "", "", "data:image/jpeg;base64,QUJD", "data:image/webp;base64,QUJD"]


def test_an_odd_detected_field_still_reaches_the_timeline(sid):
    for detected in ("2x", ["2x"], {"concept": 3}, None):
        live_feed.on_sent(sid, {"type": "detected", "tool": "check_work", "detected": detected})
    events = [e for e in live_feed.since(sid)["events"] if e["kind"] == "harness"]
    assert len(events) == 4
    assert all("concept" not in e for e in events)
