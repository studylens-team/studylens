"""Platform routes (/api/talk...): the conversational orchestrator, the overview the screen draws
by itself, course upload (the only thing the student drops), and end of session."""

import io

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel

from orchestrator import evidence, summary, talk
from orchestrator.agents import registry

router = APIRouter(prefix="/api", tags=["platform"])


def _lang(student_id: str) -> str:
    """The tutor's language for this student ("fr" or "en"), as the chat uses it."""
    from backend.harness import memory, wording
    return wording.lang_of(memory.get_settings(student_id))


class TalkIn(BaseModel):
    student_id: str = "s1"
    text: str


@router.post("/talk")
async def talk_route(body: TalkIn) -> dict:
    if not body.text.strip():
        french = _lang(body.student_id) == "fr"
        raise HTTPException(status_code=400, detail="Dis-moi quelque chose d'abord." if french else "Say something first.")
    return await run_in_threadpool(talk.handle, body.student_id, body.text[:2000])


@router.get("/overview/{student_id}")
def overview_route(student_id: str) -> dict:
    return talk.overview(student_id)


@router.get("/research")
def research_route() -> dict:
    return {"research": registry.RESEARCH, "connectors": registry.CONNECTORS,
            "agents": [{"id": k, "name": v["name"], "status": v["status"]} for k, v in registry.AGENTS.items()],
            "maths_spec": registry.spec("maths")}


@router.post("/sessions/{student_id}/{session_id}/end")
def end_session_route(student_id: str, session_id: str) -> dict:
    return {"summary": summary.end_session(student_id, session_id, "glasses")}


@router.post("/talk/upload")
async def upload_course(student_id: str = Form("s1"), module_id: int = Form(0),
                        file: UploadFile = File(...)) -> dict:
    """The teacher's course, dropped once: it feeds BOTH sides. A PDF goes into the module
    (summaries, QCM, DS Blanc); its text also becomes the course the glasses tutor follows, with the
    teacher's method extracted. Coverage is recorded (seen, not mastered)."""
    from backend.harness import wording

    lang = _lang(student_id)
    token = wording.LANG.set(lang)  # replies and refusals in the tutor's language
    try:
        return await _upload_course(student_id, module_id, file, lang)
    finally:
        wording.LANG.reset(token)


async def _upload_course(student_id: str, module_id: int, file: UploadFile, lang: str) -> dict:
    from backend.main import COURSE_MAX_CHARS, _pdf_text, _read_course_file
    from backend.harness import memory
    from backend.harness.flow import _tools, course_method_upload

    t = talk._t
    data = await _read_course_file(file, t("Ce fichier est trop lourd (20 Mo maximum).",
                                           "That file is too large (20 MB max)."))
    name = (file.filename or "cours").strip()
    kind = (file.content_type or "").lower()
    # Read the course first: an empty or unreadable file is refused before anything is created.
    is_pdf = kind == "application/pdf" or name.lower().endswith(".pdf")
    if is_pdf:
        text = _pdf_text(data, lang)
    elif kind.startswith("image/"):
        text = await run_in_threadpool(_tools(talk.use_mocks()).read_photo, data)
    else:
        text = data.decode("utf-8", errors="replace")
    text = (text or "").strip()
    if not text:
        raise HTTPException(status_code=422, detail=t("Ce cours est vide.", "This course is empty."))

    mod = talk._module(student_id)
    if module_id:
        mod = next((m for m in talk._modules(student_id) if m.id == module_id), mod)
    if mod is None:
        from app.schemas import ModuleCreate
        from app.services.module_service import create_module
        with talk._db() as db:
            mod = create_module(db, ModuleCreate(title=t("Mathématiques", "Maths")), student_id)
    evidence.set_state(student_id, "current_module", mod.id)

    pages = None
    if is_pdf:
        from app.services.document_service import save_and_process_document
        up = UploadFile(file=io.BytesIO(data), filename=name, headers={"content-type": "application/pdf"})
        with talk._db() as db:
            doc = await run_in_threadpool(save_and_process_document, db, mod.id, student_id, up)
            pages = getattr(doc, "status", None)
    else:
        _store_text_course(student_id, mod.id, name, text)
    saved = memory.save_course(student_id, name[:120], text[:COURSE_MAX_CHARS])
    method = await run_in_threadpool(course_method_upload, student_id, saved, text[:COURSE_MAX_CHARS], talk.use_mocks())
    evidence.from_document(student_id, mod.id, mod.title, name)
    first = ((method or [None])[0] or "").rstrip(" .") or None
    reply = t(f"J'ai lu « {name} » pour le module {mod.title}. "
              + (f"Méthode du prof retenue : {first}. " if first else "")
              + ("Les lunettes la suivront" if first else "Les lunettes suivront ce cours")
              + ", et je peux te faire un QCM dessus.",
              f"I read “{name}” for the {mod.title} module. "
              + (f"The teacher's method I kept: {first}. " if first else "")
              + ("The glasses will follow it" if first else "The glasses will follow this course")
              + ", and I can give you a QCM on it.")
    evidence.set_state(student_id, "pending", {"action": "quiz", "concept": None, "module_id": mod.id,
                                                "label": t("QCM sur le cours", "QCM on the course")})
    return {"reply": reply, "card": {"type": "course", "data": {"title": name, "module": mod.title,
                                                                 "method": method or [], "chars": len(text),
                                                                 "status": pages}},
            "suggestions": t(["Oui, fais-moi un QCM", "Pas maintenant", "Où j'en suis ?"],
                             ["Yes, give me a QCM", "Not now", "How am I doing?"]),
            "overview": talk.overview(student_id)}


def _store_text_course(student_id: str, module_id: int, name: str, text: str) -> None:
    """A course given as text or photo goes into the module too (chunks), so QCM and DS Blanc can use it."""
    from app.models import Chunk, Document
    size = 1800
    with talk._db() as db:
        doc = Document(module_id=module_id, user_id=student_id, filename=name[:200], storage_path="",
                       file_size=len(text.encode("utf-8")), status="processed")
        db.add(doc)
        db.flush()
        db.add_all([Chunk(document_id=doc.id, content=text[i:i + size],
                          metadata_json={"source": name, "page": i // size + 1})
                    for i in range(0, len(text), size)])
        db.commit()


# --- the glasses session, live on the platform ---------------------------------------------------

@router.get("/live/{student_id}/feed")
def live_feed_route(student_id: str, after: int = 0) -> dict:
    from orchestrator import live_feed, replay
    out = live_feed.since(student_id, after)
    out["replaying"] = replay.running()
    return out


@router.post("/live/{student_id}/replay")
def live_replay_route(student_id: str, speed: float = 1.0) -> dict:
    """Plays the glasses stage script on the platform, with the real Harness (orchestrator/replay.py)."""
    from orchestrator import replay
    return replay.start(student_id, speed)


@router.get("/errors/{student_id}")
def errors_route(student_id: str, limit: int = 60) -> dict:
    """Every mistake the glasses saw, sorted by kind: inattention, habit, method (for parent and teacher)."""
    from backend.harness import memory
    with memory._db() as con:
        rows = [dict(r) for r in con.execute(
            """SELECT concept, mistake_type, error_type, session_id, at FROM mistake_log
               WHERE student_id = ? ORDER BY at DESC LIMIT ?""", (student_id, limit)).fetchall()]
    by_type = {"inattention": [], "habit": [], "method": []}
    lang = _lang(student_id)
    for r in rows:
        concept = evidence.canonical(r["concept"])
        # The key stays as stored; `label` is the name in the tutor's language, as in the overview.
        by_type.setdefault(r["error_type"], []).append(
            {"concept": concept, "label": evidence.label(concept, lang), "mistake": r["mistake_type"],
             "session_id": r["session_id"], "at": r["at"]})
    return {"by_type": by_type, "counts": {k: len(v) for k, v in by_type.items()}}
