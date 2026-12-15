"""The POST /ask flow. The Harness side owns and grows this file.

Shape of the reply: contracts/ask.json (response). Always returns a reply, never raises:
on failure the reply is a short fallback and `error` says what failed.

Modes:
- hint: a hint on the student's work, no final answer. Up to 3 hints on the same exercise
  (counted in memory); after the third, the next ask gets the solution (Mouad, Dec 12 10:48).
- check: finds the mistake, sorts it with the error grid and updates memory. A correct answer
  counts toward mastery (3 in a row).
- exercise: a new exercise on the student's weakest concept.

Error grid (Mouad, Dec 12 10:48), kept in memory per student and per concept:
- inattention (a forgotten sign, a quick calculation slip): said briefly, to keep the rhythm.
- method (wrong formula, skipped step): pause and re-explain the principle.
- habit (the same mistake as in an earlier session): linked out loud, "same trap as yesterday".
Replies are in English; in live mode the tutor says them in the student's language.

Tools: mocks when USE_MOCKS=1, otherwise the real wrappers in backend/tools/real.py
(same six functions, agreed on Slack).
"""

import logging
import re
import time
import unicodedata
from difflib import SequenceMatcher
from datetime import datetime, timezone

from backend.harness import controller, course, memory, wording
from backend.harness.wording import t
from backend.harness import trace as tracing
from backend.harness import course_method, similar
from backend.harness.guard import asks_for_answer, guarded_hint, leaks_answer
from backend.harness.trace import decide
from backend.tools import mocks

log = logging.getLogger("studylens.ask")

MODES = ("hint", "check", "exercise")
FALLBACK = "I couldn't see the page clearly, can you hold it closer?"
UNCLEAR_MISTAKE = ("Something in your work doesn't look right, but I couldn't tell which step. "
                   "Can you point at the step you're unsure about and ask me again?")
LOOKS_RIGHT = "Looks right to me. Keep going."
NO_DETECTION = {"concept": None, "mistake": None, "step": None}


def handle_ask(photo: bytes, audio: bytes, student_id: str, session_id: str,
               mode: str, use_mocks: bool) -> dict:
    mode = (mode or "").strip().lower()  # "Check" or " auto" from an app still picks that mode
    if mode not in MODES + ("auto",):
        mode = "hint"  # agreed default when the mode is unclear
    try:
        tools = _tools(use_mocks)
    except ImportError:
        return _fallback("tools_not_available")
    lang = wording.lang_of(memory.get_settings(student_id))
    trace = tracing.Trace(student_id, session_id, "ask", mode, lang)
    token = tracing.CURRENT.set(trace)
    lang_token = wording.LANG.set(lang)
    tools = tracing.TracedTools(tools, trace)
    reply = t("fallback")
    try:
        try:
            transcript = tools.transcribe(audio)
            reply, detected, updated, extra = _run(tools, mode, photo, transcript, student_id, session_id)
        except Exception:  # keep the app talking even if a tool breaks
            log.exception("ask: tool failed")  # the traceback only: no key, no photo or audio bytes
            decide("fallback reply: a tool failed", "réponse de secours : un outil a échoué")
            return _fallback("tool_error")
        # The reply is ready: if only text-to-speech fails, keep it with no audio URL
        # (the contract allows null, and the app then reads reply_text aloud itself).
        audio_url = _speak_or_none(tools, reply, session_id)
    finally:
        tracing.CURRENT.reset(token)
        wording.LANG.reset(lang_token)
        _save_trace(trace, reply)

    response = {
        "transcript": transcript,
        "reply_text": reply,
        "reply_audio_url": audio_url,
        "detected": detected,
        "memory_updated": updated,
    }
    if mode == "auto":
        response["mode"] = extra.get("mode", "hint")  # what the controller chose
    return response


def _run(tools, mode, photo, transcript, student_id, session_id, proactive=False):
    """One turn of the Harness once the question is known:
    (reply, detected, memory_updated, extra). `extra` holds what live mode needs on top:
    error_type, speak (False when a check on its own finds nothing to say), hints_given,
    give_solution."""
    page = None
    asked = asks_for_answer(transcript)  # before the course passages are added to the question
    if mode == "auto":
        mode, page, extra = _auto(tools, photo, transcript)
        if mode == "check":
            reply, detected, updated, more = _check(tools, page, _with_course(student_id, transcript, page),
                                                    student_id, session_id, proactive)
            if more.get("error_type") and detected.get("concept") and detected.get("mistake"):
                seen = memory.find(student_id, detected["concept"], detected["mistake"]) or {}
                nudge = controller.practice_nudge(seen.get("count", 0))
                if nudge:
                    decide(trace_decision() + "; offer a practice exercise (same mistake again)",
                           trace_decision() + " ; proposer un exercice (même erreur encore)")
                    reply += nudge
            return reply, detected, updated, {**more, **extra}
        if mode == "exercise":
            return (*_exercise(tools, student_id), extra)
        reply, detected, updated, more = _hint(tools, page, _with_course(student_id, transcript, page),
                                               student_id, session_id, asked)
        return reply, detected, updated, {**more, **extra}
    if mode == "exercise":
        return (*_exercise(tools, student_id), {})
    page = _read_page(tools, photo)
    transcript = _with_course(student_id, transcript, page)
    if mode == "check":
        return _check(tools, page, transcript, student_id, session_id, proactive)
    return _hint(tools, page, transcript, student_id, session_id, asked)


def trace_decision() -> str:
    trace = tracing.CURRENT.get()
    return trace.decision if trace is not None else ""


def _why_fr(why: str) -> str:
    """The controller's reason (backend/harness/controller.py), in French for the trace."""
    if why.startswith("heard "):
        heard = why[len("heard "):]
        return f"entendu « {heard[1:-1]} »" if heard[:1] == heard[-1:] == '"' else "entendu " + heard
    if why.startswith("no clear ask, and the page"):
        return "pas de demande claire, et la feuille finit sur un résultat"
    if why.startswith("no clear ask"):
        return "pas de demande claire : un indice par défaut, sans risque"
    return why


def _auto(tools, photo, transcript):
    """Mode "auto": the pedagogical controller picks hint, check or exercise for this turn
    (backend/harness/controller.py). The page is read only when the question alone doesn't settle it
    or the turn needs it. Returns (mode, page, extra) and notes the choice in the trace."""
    mode, why = controller.choose(transcript)
    page = None
    if mode != "exercise":
        page = _read_page(tools, photo)
        if why.startswith("no clear ask"):
            mode, why = controller.choose(transcript, page)
    trace = tracing.CURRENT.get()
    if trace is not None:
        trace.mode = f"auto: {mode}"
        trace.add("controller", 0, True, f"chose {mode}: {why}",  # word rules, no model call
                  f"choisi : {tracing.MODE_FR.get(mode, mode)}, {_why_fr(why)}")
    return mode, page, {"mode": mode}


def _with_course(student_id, transcript, page):
    """The question with the passages of the student's course that fit it (backend/harness/course.py).
    No course, or nothing in it fits: the question as it was. Noted in the trace either way."""
    saved = memory.latest_course(student_id)
    if not saved:
        return wording.for_tools(transcript)
    start = time.monotonic()
    found = course.find(saved["text"], transcript, page)
    trace = tracing.CURRENT.get()
    if trace is not None:
        title = saved["title"]
        summary = (f'{tracing.count(len(found), "passage")} from "{title}": "{tracing._short(found[0])}"' if found
                   else f'nothing in "{title}" fits this question')
        fr = (f'{tracing.count(len(found), "passage", True)} de « {title} » : "{tracing._short(found[0])}"' if found
              else f'rien dans « {title} » ne correspond à cette question')
        trace.add("course", int((time.monotonic() - start) * 1000), True, summary, fr)
    return wording.for_tools(course.with_course(transcript, found, saved["title"]))


class PageUnreadable(Exception):
    """The camera image is too poor to read the sheet (Mouad, Dec 12 13:03: live mode works when the
    tutor can read the page; otherwise the student sends one clear, high-quality photo)."""


def _read_page(tools, photo) -> str:
    """read_photo, with an unreadable page as its own case. The real read_photo raises
    ValueError("photo unreadable"); an empty read counts the same."""
    try:
        page = tools.read_photo(photo)
    except ValueError as exc:
        if "unreadable" in str(exc).lower():
            raise PageUnreadable() from exc
        raise
    if not (page or "").strip():
        raise PageUnreadable()
    return page


ASK_PHOTO = ("I can't read your sheet well from the live camera. Take one clear photo of your page "
             "and send it, and I'll carry on from there.")
NO_PAGE = "I can't see your page yet. Point the camera at your work and ask again."
THIRD_HINT = " That was your third hint. If you're still stuck, ask me again and I'll show you the solution."
SOLUTION_INTRO = "You've had three hints, so let's go through it together. "
# Same texts for the hint count a parent or teacher set (memory settings), and the one used when
# they chose that the tutor never gives the full solution.
LAST_HINT = " That was your last hint ({n} of {n}). If you're still stuck, ask me again and I'll show you the solution."
SOLUTION_INTRO_N = "You've had {n} hints, so let's go through it together. "
NUMBER_WORDS = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five"}
SOLUTION_FALLBACK = "Tell me which step you're on, and I'll show you how to do it, one step at a time."
SILENT = ""  # a check made on its own that found nothing new: the tutor stays quiet


# Camera reads of one statement differ a little from frame to frame (a lost accent, a minus read
# as a dash, a dropped space, one misread character). Two keys this close are the same exercise.
SAME_EXERCISE = 0.85      # against any exercise this student already had hints on
SAME_AS_CURRENT = 0.75    # against the exercise they're on in this session: keep it unless clearly new
_SYMBOLS = {"\u2212": "-", "\u2013": "-", "\u2014": "-", "\u00d7": "*", "\u00b7": "*", "\u00f7": "/",
            "\u2236": ":", "\u2264": "<=", "\u2265": ">="}


def _normalise(line: str) -> str:
    """Lowercase, accents and spaces gone, math signs in plain ASCII, other punctuation dropped."""
    line = "".join(_SYMBOLS.get(c, c) for c in line)
    line = unicodedata.normalize("NFKD", line)
    line = "".join(c for c in line if not unicodedata.combining(c)).lower()
    return re.sub(r"[^0-9a-z+\-*/=^()<>]", "", line)


def exercise_key(page_text: str, session_id: str) -> str:
    """Which exercise the hints count for: the first line of the page (the exercise statement),
    normalised so small misreads don't change it. A very short first line ("Exercice 2") takes
    the next line too. The session when the page has no text."""
    key = ""
    for line in (page_text or "").splitlines():
        key += _normalise(line)
        if len(key) >= 12:
            break
    return key[:160] if key else "session:" + session_id


def match_exercise(student_id: str, session_id: str, key: str) -> str:
    """The exercise a fresh camera read belongs to. A page with no text stays on the exercise of
    this session; a near-identical statement reuses the key it already has, so the hint count
    doesn't restart at zero because one frame read the statement a little differently."""
    known = memory.hint_keys(student_id)
    current = next((k for k, s in known if s == session_id), None)
    if key.startswith("session:"):
        return current or key
    if current and SequenceMatcher(None, key, current).ratio() >= SAME_AS_CURRENT:
        return current
    best, score = key, SAME_EXERCISE
    for k, _ in known:
        if k.startswith("session:"):
            continue
        r = SequenceMatcher(None, key, k).ratio()
        if r >= score:
            best, score = k, r
    return best


def _hint(tools, page, transcript, student_id, session_id, asked_answer=False):
    found = tools.check_work(page, transcript)
    detected = {k: found.get(k) for k in NO_DETECTION}
    key = match_exercise(student_id, session_id, exercise_key(page, session_id))
    settings = memory.get_settings(student_id)
    limit = settings["max_hints"]
    given = memory.add_hint(student_id, key, session_id)
    if given > limit and settings["allow_solution"]:
        # Mouad's rule: three hints (or the number a parent set), then the solution. The
        # explanation is the server-only account of the fix, so it is spoken here on purpose,
        # without the hint guard.
        explanation = (found.get("explanation") or "").strip()
        reply = solution_intro(limit) + (explanation or t("solution_fallback"))
        decide(f"give the full solution: {tracing.count(limit, 'hint')} already given on this exercise",
               f"donner la solution complète : {tracing.count(limit, 'indice déjà donné', True, 'indices déjà donnés')} sur cet exercice")
        return reply, detected, False, {"hints_given": limit, "give_solution": True}
    reply = guarded_hint(tools.write_hint, page, transcript, detected,
                         expected_answer=memory.last_expected_answer(student_id))
    if asked_answer:
        # The student asked for the answer before the hint limit: the Harness keeps it on the
        # server and gives a hint instead, and says so (on screen and in the trace).
        if settings["allow_solution"]:
            tracing.block("solution_too_early",
                          f"blocked: answer asked for at hint {min(given, limit)} of {limit}, a hint instead",
                          f"bloqué : réponse demandée à l'indice {min(given, limit)} sur {limit}, un indice à la place")
            reply = t("blocked_early") + reply
        else:
            tracing.block("solution_off", "blocked: the solution is turned off by a parent or teacher",
                          "bloqué : la solution est désactivée par un parent ou un prof")
            reply = t("blocked_off") + reply
    if not settings["allow_solution"]:
        decide(f"hint {given} (the solution is turned off by a parent or teacher)",
               f"indice {given} (la solution est désactivée par un parent ou un prof)")
    else:
        decide(f"hint {min(given, limit)} of {limit}, no answer given",
               f"indice {min(given, limit)} sur {limit}, sans donner la réponse")
    cited = _cite_method(student_id, page, detected, reply)
    if cited:
        reply = reply.rstrip() + t("course_cite", line=cited.rstrip("."))  + "."
    if given == limit and settings["allow_solution"]:
        reply += last_hint_note(limit)
    # With the solution turned off, the tutor keeps giving hints and never the answer.
    extra = {"hints_given": given, "give_solution": False}
    if cited:
        extra["course_method"] = cited
    return reply, detected, False, extra


def _cite_method(student_id, page, detected, hint=""):
    """The line of the teacher's method (extracted at upload) that fits this mistake or page, noted
    in the trace; None when there is no course, no method, or nothing fits. A line that would give
    the answer away is never cited."""
    lines = memory.latest_course_method(student_id)
    if not lines:
        return None
    line = course_method.best_line(lines, hint or "", detected.get("mistake") or "",
                                   detected.get("concept") or "", page or "")
    if not line or leaks_answer(line, memory.last_expected_answer(student_id)):
        return None
    trace = tracing.CURRENT.get()
    if trace is not None:
        trace.add("course_method", 0, True, f'teacher\'s method used: "{tracing._short(line)}"',
                  f'méthode du cours utilisée : « {tracing._short(line)} »')
    return line


def course_method_upload(student_id: str, saved: dict, course_text: str, use_mocks: bool) -> list:
    """At POST /courses/upload: extract the teacher's method, keep it with the course, and note it
    as a trace turn so the dashboard shows it. Returns the method lines ([] when none found)."""
    lang = wording.lang_of(memory.get_settings(student_id))
    trace = tracing.Trace(student_id, "course-upload", "course", "upload", lang)
    start = time.monotonic()
    lines, how = course_method.extract(course_text, use_mocks)
    memory.save_course_method(student_id, saved["uploaded_at"], saved["title"], lines)
    first = f': "{tracing._short(lines[0])}"' if lines else ""
    first_fr = f' : « {tracing._short(lines[0])} »' if lines else ""
    trace.add("course_method", int((time.monotonic() - start) * 1000), True,
              f'{tracing.count(len(lines), "method line")} from "{saved["title"]}" ({"Codex" if how == "codex" else "line rules"}){first}',
              f'{tracing.count(len(lines), "ligne de méthode tirée", True, "lignes de méthode tirées")} de « {saved["title"]} » ({"Codex" if how == "codex" else "règles de lignes"}){first_fr}')
    trace.decision = ("suivre la méthode du cours dans les indices" if lang == "fr"
                      else "follow the course's method in the hints") if lines else (
        "aucune méthode trouvée dans le cours" if lang == "fr" else "no method found in the course")
    _save_trace(trace, "")
    return lines


def last_hint_note(limit: int) -> str:
    return t("third_hint") if limit == 3 else t("last_hint", n=limit)


def solution_intro(limit: int) -> str:
    if limit == 3:
        return t("solution_3")
    if limit == 1:
        return t("solution_1")  # "un indices" reads wrong; one hint gets its own sentence
    return t("solution_n", n=wording.number(limit))


def live_turn(mode: str, photo, question: str, student_id: str, session_id: str,
              use_mocks: bool, proactive: bool = False, tools=None, guard_note: tuple = None) -> dict:
    """One Harness turn for live mode (backend/live.py): the question is already text and the
    photo is the latest camera frame. Same rules as /ask: memory, mastery, hint guard, and the
    expected answer never leaves the server. No speech here, the live session speaks.

    `proactive`: a check the tutor makes on its own (nobody asked). It never counts a correct
    answer toward mastery, and `speak` is False unless it found a mistake not yet raised in this
    session. `tools` lets demo mode use its scripted scenario (same six functions)."""
    if mode not in MODES:
        mode = "hint"
    if not photo and mode != "exercise":
        return {"reply_text": NO_PAGE, "detected": dict(NO_DETECTION), "memory_updated": False,
                "error": "no_frame", "speak": not proactive}
    lang = wording.lang_of(memory.get_settings(student_id))
    trace = tracing.Trace(student_id, session_id, "live (on its own)" if proactive else "live", mode, lang)
    token = tracing.CURRENT.set(trace)
    if guard_note:  # (reason, English, French): live mode's output guard cut the model's own reply
        tracing.block(*guard_note)
    reply = ""
    try:
        tools = tracing.TracedTools(tools or _tools(use_mocks), trace)
        reply, detected, updated, extra = _run(tools, mode, photo, question, student_id, session_id,
                                               proactive)
    except PageUnreadable:
        # Live mode asks for one high-quality photo (the `photo` message in contracts/live.json).
        decide("ask for one sharp photo: the camera image can't be read",
               "demander une photo nette : l'image de la caméra est illisible")
        reply = ASK_PHOTO
        return {"reply_text": ASK_PHOTO, "detected": dict(NO_DETECTION), "memory_updated": False,
                "error": "unreadable_page", "need_photo": True, "speak": True}
    except Exception:
        decide("fallback reply: a tool failed", "réponse de secours : un outil a échoué")
        reply = FALLBACK
        return {"reply_text": FALLBACK, "detected": dict(NO_DETECTION), "memory_updated": False,
                "error": "tool_error", "speak": not proactive}
    finally:
        tracing.CURRENT.reset(token)
        if not (proactive and not reply):  # a check on its own that stays quiet isn't worth a line
            _save_trace(trace, reply)
    result = {"reply_text": reply, "detected": detected, "memory_updated": updated,
              "speak": bool(reply)}
    result.update(extra)
    if trace.blocked:
        result["blocked"] = trace.blocked  # "Bloqué par le Harness" (contracts/live_harness_visible.json)
    return result


INATTENTION_WORDS = ("calculation", "calcul", "arithmetic", "arithmétique", "typo", "copied", "copying",
                     "recopi", "careless", "inattention", "sign slip", "dropped sign", "forgotten sign",
                     "forgot a minus", "signe oublié")


def classify(found: dict) -> str:
    """Inattention or method, for a mistake not seen in an earlier session (that one is a habit).
    The tool's own "error_type" wins when it gives one; otherwise a word list."""
    given = found.get("error_type")
    if given in ("inattention", "method"):
        return given
    text = f"{found.get('mistake') or ''} {found.get('explanation') or ''}".lower()
    return "inattention" if any(w in text for w in INATTENTION_WORDS) else "method"


def session_recall(student_id: str, session_id: str):
    """Start of a live session (vote item 5, visible memory): the student's latest mistake from an
    earlier session that isn't mastered yet, read from SQLite. None when memory has nothing, so a
    new student sees and hears nothing. Noted in the trace as a "memory_recall" step.

    Returns {"concept", "mistake", "when", "count", "caption", "say"}: the first four go to the app
    (contracts/live_harness_visible.json); "caption" is the on-screen line, "say" what the tutor
    says once, early."""
    records = [r for r in memory.get_records(student_id) if not r["mastered"]]
    if not records:
        return None
    r = max(records, key=lambda r: r["last_seen"])
    lang = wording.lang_of(memory.get_settings(student_id))
    token = wording.LANG.set(lang)
    try:
        when = _when(r["last_seen"])
        reminder = {"concept": r["concept"], "mistake": r["mistake_type"], "when": when, "count": r["count"]}
        reminder["caption"] = t("recall_caption", mistake=r["mistake_type"], when=when)
        reminder["say"] = t("recall_say", mistake=r["mistake_type"], when=when)
    finally:
        wording.LANG.reset(token)
    trace = tracing.Trace(student_id, session_id, "live", "recall", lang)
    trace.add("memory_recall", 0, True,
              f'past mistake loaded: "{tracing._short(r["mistake_type"])}" ({r["concept"]}, {when}, {tracing.count(r["count"], "time")})',
              f'erreur passée chargée : « {tracing._short(r["mistake_type"])} » ({r["concept"]}, {when}, {r["count"]} fois)')
    trace.decision = (f"rappeler une fois, au début, l'erreur de {when}" if lang == "fr"
                      else f"recall the mistake from {when} once, early")
    _save_trace(trace, reminder["say"])
    return reminder


def _when(last_seen) -> str:
    """How to name the earlier session: yesterday, earlier today, or last time."""
    try:
        then = datetime.strptime(last_seen, "%Y-%m-%dT%H:%M:%SZ").date()
    except (TypeError, ValueError):
        return t("last_time")
    days = (datetime.now(timezone.utc).date() - then).days
    return {0: t("today"), 1: t("yesterday")}.get(days, t("last_time"))


def _where(step) -> str:
    """'step 2' for 2 or '2', but the real model already says 'Step 2': don't say 'step Step 2'."""
    text = str(step).strip() if step is not None else ""
    if not text:
        return t("last_step")
    if wording.LANG.get() == "fr":
        for word in ("step", "étape", "etape"):
            if text.lower().startswith(word):
                text = text[len(word):].strip()
                break
        return t("step", n=text)
    return "step" + text[4:] if text.lower().startswith("step") else f"step {text}"


def _no_end_punctuation(text: str) -> str:
    """The real model ends its mistake with a full stop; the reply adds its own ('3x - 4..' otherwise)."""
    return str(text).strip().rstrip(".!?;:,").rstrip()


def _diagnosis(tools, kind, page, transcript, detected, student_id, before=None):
    """The spoken reply for each kind of mistake (the error grid)."""
    where = _where(detected.get("step"))
    mistake = _no_end_punctuation(detected["mistake"])
    if kind == "inattention":
        return t("slip", where=where, mistake=mistake)
    if kind == "habit":
        before = before or {}
        times = before.get("count", 0) + 1
        return t("habit", when=_when(before.get("last_seen")), mistake=mistake, times=times, where=where)
    principle = guarded_hint(tools.write_hint, page, transcript, detected,
                             expected_answer=memory.last_expected_answer(student_id))
    return t("pause", where=where, mistake=mistake, principle=principle)


# Where a written step ends and the next begins on a page: new lines, arrows, "⇔" (and "<=>",
# matched before "=>" so no "<" is left on a step), a semicolon, or "donc" / "d'où" / "so" between two steps.
_STEP_SPLIT = re.compile(r"\n|<=>|<->|=>|->|[→⇒⟹⇔⟺↔;]|\s(?:donc|alors|d['’]o[uù]|so|then|hence|thus)\s", re.I)
# "Étape 2 :" or "1)" before an equation
_STEP_LABEL = re.compile(r"^\s*(?:[^=:]{0,20}:|\d+[.)])\s*")


def _page_steps(page) -> list:
    steps = []
    for part in _STEP_SPLIT.split(str(page or "")):
        part = _STEP_LABEL.sub("", part).strip()
        if part:
            steps.append(part)
    return steps[:30]


def _math_check(page, transcript):
    """The equation steps on the page, checked with sympy (backend/tools/math_check.py, by
    Mouad's Codex agent), before check_work. A step that changes the solutions goes to the
    model as context: it points the model at that step and never replaces its verdict.
    Fewer than two equations on the page (a derivative page, say): nothing added, no trace step."""
    try:
        from backend.tools.math_check import check_steps
    except ImportError:  # sympy not installed: check as before
        return transcript
    start = time.monotonic()
    try:
        result = check_steps(_page_steps(page))
    except Exception:  # never let the symbolic check break a turn
        return transcript
    parsed = [s["line"] for s in result.get("steps", []) if s.get("parsed")]
    if len(parsed) < 2:
        return transcript
    wrong = result.get("first_wrong")
    trace = tracing.CURRENT.get()
    if trace is not None:
        summary = (f'"{tracing._short(result["steps"][wrong]["line"])}" changes the solutions of the step before'
                   if wrong is not None else f"all {len(parsed)} equation steps keep the same solutions")
        fr = (f'« {tracing._short(result["steps"][wrong]["line"])} » change les solutions de l\'étape d\'avant'
              if wrong is not None else f"les {len(parsed)} étapes gardent les mêmes solutions")
        trace.add("math_check", int((time.monotonic() - start) * 1000), True, summary, fr)
    if wrong is None:
        return transcript
    line = result["steps"][wrong]["line"]
    before = next(s["line"] for s in reversed(result["steps"][:wrong]) if s["parsed"])
    return (f"{transcript}\n\n(Context, not the student's words: a symbolic check finds that the step "
            f'"{line}" does not have the same solutions as "{before}". Look at that step first. '
            "Never give the answer.)")


def _check(tools, page, transcript, student_id, session_id, proactive=False):
    attempt = memory.next_check_attempt(session_id)
    transcript = _math_check(page, transcript)
    found = tools.check_work(page, transcript, attempt)
    concept = found.get("concept")
    detected = {k: found.get(k) for k in NO_DETECTION}
    quiet = {"speak": False}

    if found.get("correct") and concept:
        if proactive:  # the page looks right: say nothing, and don't count it toward mastery
            return SILENT, detected, False, quiet
        state = memory.record_correct(student_id, concept)
        _evidence("correct", student_id, concept, session_id)
        decide(f"confirm: correct, {state['streak']} in a row on {concept}"
               + (", mastered" if state["mastered"] else ""),
               f"confirmer : juste, {state['streak']} de suite sur {concept}"
               + (", maîtrisé" if state["mastered"] else ""))
        if state["mastered"]:
            reply = t("mastered", streak=state["streak"], concept=concept)
        else:
            reply = t("streak", streak=state["streak"], concept=concept,
                      left=memory.MASTERY_STREAK - state["streak"])
        return reply, detected, True, {}

    if found.get("correct") and proactive:
        decide("stay quiet: the page looks right", "se taire : la feuille semble juste")
    if found.get("correct"):
        # Correct but no concept named: we can't count it toward mastery,
        # so just say it's right and leave memory alone.
        if not proactive:
            decide("confirm: looks right (no concept named, memory unchanged)",
                   "confirmer : semble juste (aucune notion nommée, mémoire inchangée)")
        return (SILENT, detected, False, quiet) if proactive else (t("looks_right"), detected, False, {})

    if not concept or not found.get("mistake"):
        # The model says the work is wrong but can't name the concept or the mistake:
        # say so plainly and leave memory alone (and on its own, stay quiet).
        decide("stay quiet: unsure what's wrong" if proactive else "ask which step: the mistake is unclear",
               "se taire : l'erreur n'est pas sûre" if proactive else "demander quelle étape : l'erreur n'est pas claire")
        return (SILENT, detected, False, quiet) if proactive else (t("unclear"), detected, False, {})

    mistake = found["mistake"]
    # The same mistake may come back in other words (the model rewords it each time): match on
    # meaning (backend/harness/similar.py), so the habit and the session's repeats are recognised.
    if similar.match(memory.session_mistakes(student_id, session_id), concept, mistake):
        # Already raised in this session: on its own the tutor doesn't repeat itself; asked, it
        # answers again without counting the same mistake twice.
        if proactive:
            decide("stay quiet: this mistake was already raised", "se taire : cette erreur a déjà été signalée")
            return SILENT, detected, False, quiet
        kind = classify(found)
        decide(f"correct the {kind} mistake again (already counted this session)",
               f"corriger encore l'erreur ({tracing.KIND_FR.get(kind, kind)}), déjà comptée dans cette séance")
        reply = _diagnosis(tools, kind, page, transcript, detected, student_id)
        return reply, detected, False, {"error_type": kind}

    before = similar.match(memory.get_records(student_id), concept, mistake)  # so in an earlier session
    if before and (before["concept"], before["mistake_type"]) != (concept, mistake):
        trace = tracing.CURRENT.get()
        if trace is not None:
            trace.add("memory", 0, True,
                      f'same mistake as before, in other words: "{tracing._short(before["mistake_type"])}"',
                      f'même erreur qu\'avant, avec d\'autres mots : « {tracing._short(before["mistake_type"])} »')
        concept, mistake = before["concept"], before["mistake_type"]  # count it on the record it repeats
    kind = "habit" if before else classify(found)
    decide({"inattention": "point out a quick slip, keep the rhythm",
            "method": "pause and re-explain the method",
            "habit": "name the habit: same mistake as in an earlier session"}.get(kind, kind)
           + (" (the tutor stepped in on its own)" if proactive else "") + "; saved to memory",
           {"inattention": "signaler une étourderie, garder le rythme",
            "method": "faire une pause et réexpliquer la méthode",
            "habit": "nommer l'habitude : même erreur que lors d'une séance précédente"}.get(kind, kind)
           + (" (le tuteur intervient de lui-même)" if proactive else "") + " ; enregistré en mémoire")
    reply = _diagnosis(tools, kind, page, transcript, detected, student_id, before)
    memory.record_mistake(student_id, concept, mistake)
    memory.log_mistake(student_id, concept, mistake, kind, session_id)
    _evidence("mistake", student_id, concept, session_id, mistake, kind)
    return reply, detected, True, {"error_type": kind}


def _evidence(what, student_id, concept, session_id, mistake="", kind=""):
    """Shared memory of the platform (orchestrator/evidence.py, "seen is not mastered"): a right
    answer alone is proof, after the solution it is practice; a mistake is a lacuna. Never blocks a turn."""
    try:
        from orchestrator import evidence
    except ImportError:  # the glasses backend alone, without the platform
        return
    try:
        if what == "correct":
            evidence.from_glasses_correct(student_id, concept, session_id)
        else:
            evidence.from_glasses_mistake(student_id, concept, mistake, kind, session_id)
    except Exception:
        log.warning("evidence: could not save", exc_info=True)


def _exercise(tools, student_id):
    weak = memory.weakest(student_id)
    if weak is None:
        decide("no weak spot in memory yet: ask for a check first",
               "aucun point faible en mémoire : demander d'abord une vérification")
        return t("no_weak"), dict(NO_DETECTION), False
    decide(f"new exercise on the weakest spot in memory: {weak['mistake_type']} "
           f"({weak['concept']}, {tracing.count(weak['count'], 'time')})",
           f"nouvel exercice sur le point le plus faible : {weak['mistake_type']} "
           f"({weak['concept']}, {weak['count']} fois)")
    ex = _exercise_for(tools, student_id, weak)
    if not _has_exercise(ex):
        raise ValueError("empty exercise")  # handled as a tool error by handle_ask
    memory.save_expected_answer(student_id, ex.get("expected_answer"))  # stays on the server
    reply = t("practise", mistake=weak["mistake_type"], exercise=ex["exercise"])
    detected = {"concept": weak["concept"], "mistake": weak["mistake_type"], "step": None}
    return reply, detected, False


def _exercise_for(tools, student_id, weak):
    """new_exercise on the weakest spot, with the passages of the student's course that fit it and
    the tutor's language (backend/harness/wording.py). The tool echoes the concept it was given,
    so concept and target_mistake are set back to the plain values from memory."""
    concept = weak["concept"]
    saved = memory.latest_course(student_id)
    if saved:
        start = time.monotonic()
        found = course.find(saved["text"], f'{weak["concept"]} {weak["mistake_type"]}')
        trace = tracing.CURRENT.get()
        if trace is not None:
            title = saved["title"]
            summary = (f'{tracing.count(len(found), "passage")} from "{title}" for the exercise: '
                       f'"{tracing._short(found[0])}"' if found
                       else f'nothing in "{title}" fits this exercise')
            fr = (f'{tracing.count(len(found), "passage", True)} de « {title} » pour l\'exercice : '
                  f'"{tracing._short(found[0])}"' if found
                  else f'rien dans « {title} » ne correspond à cet exercice')
            trace.add("course", int((time.monotonic() - start) * 1000), True, summary, fr)
        concept = course.for_exercise(concept, found, saved["title"])
    ex = tools.new_exercise(wording.for_tools(concept), weak["mistake_type"])
    if isinstance(ex, dict):
        ex = dict(ex, concept=weak["concept"], target_mistake=weak["mistake_type"])
    return ex


def new_exercise(student_id: str, use_mocks: bool = True) -> dict:
    """POST /exercises, in the student's language (backend/harness/wording.py)."""
    token = wording.LANG.set(wording.lang_of(memory.get_settings(student_id)))
    try:
        return _new_exercise(student_id, use_mocks)
    finally:
        wording.LANG.reset(token)


def _new_exercise(student_id: str, use_mocks: bool = True) -> dict:
    """POST /exercises: a targeted exercise on the weakest concept.

    Shape agreed on Slack (contracts/exercises.json): student_id, concept, target_mistake,
    exercise, hint, reply_text, reply_audio_url (nullable). The expected answer stays on the
    server and is never sent to the app.
    """
    weak = memory.weakest(student_id)
    if weak is None:
        return {"student_id": student_id, "concept": None, "target_mistake": None,
                "exercise": None, "hint": None,
                "reply_text": t("no_weak"),
                "reply_audio_url": None}
    try:
        tools = _tools(use_mocks)
        ex = _exercise_for(tools, student_id, weak)
    except Exception:  # a failing tool gets the same fallback as an empty exercise, never a 500
        ex = None
    if not _has_exercise(ex):
        # Same fallback text as /ask on a tool error; null exercise fields as in the contract.
        return {"student_id": student_id, "concept": None, "target_mistake": None,
                "exercise": None, "hint": None, "reply_text": t("fallback"),
                "reply_audio_url": None}
    memory.save_expected_answer(student_id, ex.get("expected_answer"))  # stays on the server
    reply = t("practise", mistake=ex["target_mistake"], exercise=ex["exercise"])
    return {"student_id": student_id, "concept": ex["concept"],
            "target_mistake": ex["target_mistake"], "exercise": ex["exercise"],
            "hint": ex.get("hint"), "reply_text": reply,
            "reply_audio_url": _speak_or_none(tools, reply, student_id)}


def _speak_or_none(tools, text: str, session_id: str):
    try:
        return tools.speak(text, session_id)
    except Exception:
        return None


def _has_exercise(ex) -> bool:
    return isinstance(ex, dict) and isinstance(ex.get("exercise"), str) and bool(ex["exercise"].strip())


def _tools(use_mocks: bool):
    if use_mocks:
        return mocks
    from backend.tools import real  # imported only when needed: the SDK isn't required for mocks
    return real


def _save_trace(trace, reply: str) -> None:
    """Keep the turn's trace; a failure here must never cost the student their reply."""
    try:
        memory.save_trace(trace, reply)
    except Exception:
        log.warning("trace: could not save", exc_info=True)


def _fallback(error: str) -> dict:
    return {
        "transcript": "",
        "reply_text": t("fallback"),
        "reply_audio_url": None,
        "detected": dict(NO_DETECTION),
        "memory_updated": False,
        "error": error,
    }
