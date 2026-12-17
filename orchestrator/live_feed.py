"""What the glasses live session does, shown on the platform as it happens.

Every message the server sends to the glasses (the student's words, the tutor's reply, what the
Harness found, a photo request) and every photo the glasses send back is copied here, per student.
The web app polls GET /api/live/{student_id}/feed?after=N and draws the session live: nothing to
type, nothing to click. Kept in memory (one server process); the lasting record stays in SQLite
(memory, evidence, traces, summaries).
"""

import base64
import threading
import time
from collections import deque
from datetime import datetime, timezone

MAX_EVENTS = 400
MAX_PHOTO_B64 = 1_500_000  # a photo bigger than this is shown as "photo reçue" without the picture
# A photo shown on the platform is a plain JPEG, PNG or WebP picture; any other data: URL is dropped.
_PICTURE_PREFIXES = ("data:image/jpeg;base64,", "data:image/png;base64,", "data:image/webp;base64,")
SKIP = {"audio", "speech_started", "speech_stopped", "reply_done", "ready"}

_lock = threading.Lock()
_feeds: dict = {}


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _feed(student_id: str) -> dict:
    return _feeds.setdefault(student_id, {"seq": 0, "events": deque(maxlen=MAX_EVENTS), "session_id": "",
                                          "active": False, "started": 0.0, "source": "", "page": []})


def publish(student_id: str, kind: str, **data) -> dict:
    with _lock:
        f = _feed(student_id)
        f["seq"] += 1
        ev = {"seq": f["seq"], "kind": kind, "at": _now(), "session_id": f["session_id"],
              "elapsed": round(time.monotonic() - f["started"], 1) if f["started"] else 0.0, **data}
        f["events"].append(ev)
        return ev


def start(student_id: str, session_id: str, source: str = "lunettes") -> None:
    with _lock:
        f = _feed(student_id)
        f.update(session_id=session_id, active=True, started=time.monotonic(), source=source, page=[])
    publish(student_id, "session_start", source=source)


def end(student_id: str, summary: dict = None) -> None:
    publish(student_id, "session_end", summary=summary or {})
    with _lock:
        _feed(student_id)["active"] = False


def set_page(student_id: str, lines: list) -> None:
    """What is written on the sheet the glasses look at (shown beside the timeline)."""
    with _lock:
        _feed(student_id)["page"] = list(lines)
    publish(student_id, "page", lines=list(lines))


def since(student_id: str, after: int = 0) -> dict:
    with _lock:
        f = _feed(student_id)
        events = [e for e in f["events"] if e["seq"] > after]
        return {"active": f["active"], "session_id": f["session_id"], "source": f["source"],
                "seq": f["seq"], "page": f["page"], "events": events,
                "elapsed": round(time.monotonic() - f["started"], 1) if f["started"] and f["active"] else None}


# --- from the glasses socket ------------------------------------------------------------------

def _harness_decision(student_id: str) -> str:
    try:
        from backend.harness import memory
        traces = memory.get_traces(student_id, 1)
        return traces[0]["decision"] if traces else ""
    except Exception:
        return ""


def on_sent(student_id: str, msg: dict) -> None:
    """A message the server sends to the glasses."""
    kind = msg.get("type")
    if kind in SKIP or not kind:
        return
    if kind == "transcript":
        if (msg.get("text") or "").strip():
            publish(student_id, "student", text=msg["text"])
    elif kind == "reply_text":
        if (msg.get("text") or "").strip():
            publish(student_id, "tutor", text=msg["text"])
    elif kind == "photo_request":
        publish(student_id, "photo_request", text=msg.get("caption") or msg.get("text") or "")
    elif kind == "detected":
        publish(student_id, "harness", **detected_fields(student_id, msg))
    elif kind == "error":
        publish(student_id, "error", text=msg.get("message") or msg.get("error") or "")


def on_received(student_id: str, msg: dict) -> None:
    """A message the glasses send (only the clear photo is worth showing)."""
    if msg.get("type") != "photo":
        return
    data = msg.get("data") or ""
    picture = ""
    if isinstance(data, str) and 0 < len(data) <= MAX_PHOTO_B64:
        if data.startswith("data:"):
            picture = data if data.startswith(_PICTURE_PREFIXES) else ""
        else:
            picture = "data:image/jpeg;base64," + data
    publish(student_id, "photo", picture=picture)


def detected_fields(student_id: str, msg: dict) -> dict:
    out = {k: msg[k] for k in ("tool", "caption", "error_type", "hints_given", "max_hints", "give_solution",
                                "blocked", "proactive", "detected", "memory_updated", "reminder", "course_method")
           if k in msg}
    det = msg.get("detected")
    det = det if isinstance(det, dict) else {}
    concept = det.get("concept")
    concept = concept.strip() if isinstance(concept, str) else ""
    if msg.get("tool") == "check_work" and concept and not det.get("mistake") and not msg.get("proactive"):
        try:
            from orchestrator import evidence
            out["streak"] = evidence.glasses_streak(student_id, concept)
        except Exception:
            pass
    if concept:
        try:
            from orchestrator import evidence
            from backend.harness import memory, wording
            lang = wording.lang_of(memory.get_settings(student_id))
            out["concept"] = evidence.label(evidence.canonical(concept), lang)  # shown, not a key
        except Exception:
            out["concept"] = concept
    if msg.get("tool") != "memory_recall":
        out["decision"] = _harness_decision(student_id)
    return out


def wrap(student_id: str, session_id: str, receive, send):
    """(receive, send) that also feed the platform."""
    start(student_id, session_id)

    async def send2(msg: dict):
        try:
            on_sent(student_id, msg)
        except Exception:
            pass
        return await send(msg)

    async def receive2():
        msg = await receive()
        try:
            if isinstance(msg, dict):
                on_received(student_id, msg)
        except Exception:
            pass
        return msg

    return receive2, send2


def b64_picture(data: bytes, mime: str = "image/png") -> str:
    return f"data:{mime};base64," + base64.b64encode(data).decode()
