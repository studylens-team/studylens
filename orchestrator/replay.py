"""Replay of the glasses demo (3(x − 1) + 2 = 3 + 5x, x = −2) (the stage script), on the platform screen, with the REAL Harness.

POST /api/live/{student_id}/replay starts it. It plays the same session as the Ray-Ban Meta video,
at the same times (greeting, a sign slip while expanding, the habit, x = −2 confirmed on a photo, 1 of 3), so the
screen recording lines up with the glasses footage.

What the student says and the tutor's darija lines are scripted (the glasses' voice model speaks
them in the real session). Everything else is the real server: each check, hint and exercise goes
through flow.live_turn (memory, error grid inattention / method / habit, hint ladder, mastery
streak, traces, evidence), and the messages are the ones the glasses socket sends.
"""

import threading
import time
from datetime import datetime, timezone

from orchestrator import live_feed

CONCEPT = "équations du premier degré"
HABIT = "signe pas changé en passant un terme de l'autre côté"  # the seeded "yesterday" mistake

CHECKS = {
    "inattention": {"concept": CONCEPT, "mistake": "développement faux : 3 × (−1) donne −3, pas +3", "step": "2",
                    "correct": False, "error_type": "inattention",
                    "explanation": "3(x − 1) = 3x − 3, donc 3x − 3 + 2 = 3 + 5x."},
    "habit": {"concept": CONCEPT, "mistake": HABIT, "step": "4", "correct": False,
              "explanation": "En passant de l'autre côté, −1 devient +1 : 3x − 5x = 3 + 1."},
    "method": {"concept": CONCEPT, "mistake": "a ajouté 2 au lieu de diviser les deux côtés par le coefficient de x",
               "step": "6", "correct": False, "error_type": "method",
               "explanation": "Pour isoler x dans −2x = 4, on divise les deux côtés par −2."},
    "correct": {"concept": CONCEPT, "mistake": None, "step": None, "correct": True,
                "explanation": "x = −2 : 3(−2 − 1) + 2 = −7 et 3 + 5(−2) = −7."},
}
# The same checks for an English tutor: what is saved and shown (dashboard, summary) is in the
# tutor's language. The habit is the seeded "yesterday" mistake in English (fixtures/demo/recall_seed.json).
HABIT_EN = "sign not changed when moving a term to the other side"
CHECKS_EN = {
    "inattention": dict(CHECKS["inattention"], mistake="wrong expansion: 3 × (−1) gives −3, not +3",
                        explanation="3(x − 1) = 3x − 3, so 3x − 3 + 2 = 3 + 5x."),
    "habit": dict(CHECKS["habit"], mistake=HABIT_EN,
                  explanation="Moving to the other side, −1 becomes +1: 3x − 5x = 3 + 1."),
    "method": dict(CHECKS["method"], mistake="added 2 instead of dividing both sides by the coefficient of x",
                   explanation="To get x alone in −2x = 4, divide both sides by −2."),
    "correct": dict(CHECKS["correct"], explanation="x = −2: 3(−2 − 1) + 2 = −7 and 3 + 5(−2) = −7."),
}
EXERCISE_EN = {"exercise": "Solve 2(x + 3) − 7 = 5x + 2", "expected_answer": "-1",
               "hint": "Expand, then move the x terms to one side (watch the sign)."}

TUTOR = ["Wkha, bda tnchr l a9was awaln, mn b3d lmajahil f jiha ou l a3daad f jiha.",
         "Red l bal, rak ghlti f signe mnin nchrti.",
         "Ouah, b7ala haka kml. Had l'erreur dima kat3wdlha a Mouad : b9a trd l bal, mnin tbdl jiha l chi 7aja "
         "f zaid ou na9iss katbdl signe dyalhoum. Lijaba s7i7a, walakin mzal madbtich mzyan hadchi."]
HINTS = ["Dir nfs l'opération f jouj jwanb bach tbqa x bohdha.",
         "Chouf chno kayn m3a x : qsem jouj jwanb 3la dak l'coefficient."]
EXERCISE = {"exercise": "Résous 2(x + 3) − 7 = 5x + 2", "expected_answer": "-1",
            "hint": "Développe, puis fais passer les termes en x d'un seul côté (attention au signe)."}


class ReplayTools:
    """The glasses' six tools for the replay: the page is the sheet of the script, the checks follow it."""

    def __init__(self, lang: str = "fr"):
        self.lang = lang  # the concept is named in the tutor's language, as the model would name it
        self.checks = CHECKS_EN if lang == "en" else CHECKS
        self.page = []
        self.next_check = self.checks["inattention"]
        self.next_hint = HINTS[0]

    def read_photo(self, photo):
        return "\n".join(line["text"] for line in self.page if not line.get("struck"))

    def check_work(self, page_text, question, attempt=0):
        from orchestrator import evidence
        check = dict(self.next_check)
        check["concept"] = evidence.label(check["concept"], self.lang)
        return check

    def write_hint(self, page_text, question, detected):
        return self.next_hint

    def new_exercise(self, concept, mistake):
        return dict(EXERCISE_EN if self.lang == "en" else EXERCISE, concept=concept, target_mistake=mistake)

    def transcribe(self, audio):
        return ""

    def speak(self, text, session_id):
        return None


_running = threading.Event()


def running() -> bool:
    return _running.is_set()


def start(student_id: str = "s1", speed: float = 1.0) -> dict:
    if _running.is_set():
        return {"started": False, "reason": "already_running"}
    session_id = "lunettes-demo-" + datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    _running.set()
    threading.Thread(target=_play, args=(student_id, session_id, max(0.05, float(speed))), daemon=True).start()
    return {"started": True, "session_id": session_id}


def _play(student_id: str, session_id: str, speed: float) -> None:
    try:
        _script(student_id, session_id, speed)
    finally:
        _running.clear()


def _script(sid: str, session: str, speed: float) -> None:
    from backend import live
    from backend.harness import flow, memory, wording

    tools = ReplayTools(wording.lang_of(memory.get_settings(sid)))
    t0 = time.monotonic()

    def at(sec: float):
        delay = t0 + sec / speed - time.monotonic()
        if delay > 0:
            time.sleep(delay)

    def sent(msg):
        live_feed.on_sent(sid, msg)

    def page(*lines, strike=None):
        if strike is not None:
            for line in tools.page:
                if line["text"] == strike:
                    line["struck"] = True
        for text in lines:
            tools.page.append({"text": text, "struck": False})
        live_feed.set_page(sid, tools.page)

    def turn(tool, check=None, hint=None, proactive=False, question=""):
        if check:
            tools.next_check = tools.checks[check]
        if hint is not None:
            tools.next_hint = HINTS[hint]
        token = wording.LANG.set(wording.lang_of(memory.get_settings(sid)))
        try:
            result = flow.live_turn(live.TOOL_MODES[tool], b"photo", question, sid, session, True,
                                    proactive=proactive, tools=tools)
        finally:
            wording.LANG.reset(token)
        if not proactive or result.get("speak"):
            sent(live.detected_message(tool, result, proactive, memory.get_settings(sid)))
        return result

    live_feed.start(sid, session, source="lunettes")
    reminder = flow.session_recall(sid, session)
    if reminder:
        settings = memory.get_settings(sid)
        sent({"type": "detected", "tool": "memory_recall",
              "detected": {"concept": reminder["concept"], "mistake": reminder["mistake"], "step": None},
              "memory_updated": False, "proactive": False, "max_hints": settings.get("max_hints", memory.MAX_HINTS),
              "caption": reminder["caption"],
              "reminder": {k: reminder[k] for k in ("concept", "mistake", "when", "count")}})
    page("3(x − 1) + 2 = 3 + 5x")

    # The tutor's three lines are the ones the glasses said in the filmed session.
    at(2); sent({"type": "transcript", "text": "Salam, bghit n7el had l'équation."})
    at(4.5); sent({"type": "reply_text", "text": TUTOR[0]})

    # A sign slip while expanding: the tutor sees it on its own
    at(9); page("3x + 3 + 2 = 3 + 5x")
    at(13); turn("check_work", "inattention", proactive=True)
    sent({"type": "reply_text", "text": TUTOR[1]})
    at(18); page("3x − 3 + 2 = 3 + 5x", strike="3x + 3 + 2 = 3 + 5x")
    at(21); page("3x − 1 = 3 + 5x")

    # The habit: the sign of a term that changes side (yesterday's mistake, from memory)
    at(25); page("3x − 5x = 3 − 1")
    at(29); turn("check_work", "habit", proactive=True)
    at(33); page("3x − 5x = 3 + 1", strike="3x − 5x = 3 − 1")
    at(36); page("−2x = 4")
    at(39); page("x = −2")

    # The right answer, checked on a clear photo: right, but not mastered yet (1 of 3)
    at(41); sent({"type": "transcript", "text": "W daba, hadi s7i7a ?"})
    at(42.5); sent({"type": "photo_request", "reason": "unreadable_page", "text": live.ASK_PHOTO,
                    "caption": live.PHOTO_CAPTION})
    at(44); live_feed.publish(sid, "photo", picture="", lines=[dict(line) for line in tools.page])
    at(46); turn("check_work", "correct", question="W daba, hadi s7i7a ?")
    sent({"type": "reply_text", "text": TUTOR[2]})

    at(52)
    from orchestrator import summary
    try:
        data = summary.end_session(sid, session, "glasses")
    except Exception:
        data = {}
    live_feed.end(sid, data)
