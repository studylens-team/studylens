"""StudyLens backend skeleton (FastAPI).

Run from the repo root:
    pip install -r requirements.txt
    USE_MOCKS=1 uvicorn backend.main:app --host 0.0.0.0 --port 8000

The glasses relay app (Android, in the pocket) calls http://<laptop-ip>:8000/ask.
"""

import hmac
import os
import re
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_env(path: Path) -> None:
    """Read KEY=value lines from .env, like scripts/smoke_real.py: comments and blanks are
    skipped, blank values are ignored, and a value already set in the shell wins."""
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key, value = key.strip(), value.strip().strip('"').strip("'")
        if value and key not in os.environ:
            os.environ[key] = value


# Before anything reads an env var: the key, USE_MOCKS, DATABASE_PATH, AUDIO_DIR, model names.
load_env(ROOT / ".env")

import io  # noqa: E402
import json  # noqa: E402
import uuid  # noqa: E402

from fastapi import FastAPI, File, Form, HTTPException, UploadFile, WebSocket, WebSocketDisconnect  # noqa: E402
from fastapi.concurrency import run_in_threadpool  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402
from fastapi.responses import HTMLResponse  # noqa: E402
from fastapi.responses import FileResponse  # noqa: E402
from fastapi.responses import RedirectResponse  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402
from pydantic import BaseModel  # noqa: E402

from backend.harness import memory  # noqa: E402
from backend import live  # noqa: E402
from backend.harness import wording  # noqa: E402
from backend.harness.flow import _fallback, _tools, course_method_upload, handle_ask, new_exercise  # noqa: E402

MOCK_AUDIO = ROOT / "fixtures" / "demo" / "tts.mp3"

# Real speak() writes to AUDIO_DIR. Resolve it from the repo root before the tools are
# imported, so /audio and speak() always use the same folder wherever the server starts.
_audio_dir = Path(os.getenv("AUDIO_DIR") or "audio_out")
AUDIO_DIR = (_audio_dir if _audio_dir.is_absolute() else ROOT / _audio_dir).resolve()
os.environ["AUDIO_DIR"] = str(AUDIO_DIR)
SAFE_AUDIO_NAME = re.compile(r"^[A-Za-z0-9_-]+\.mp3$")

app = FastAPI(title="StudyLens")

# The web app and the glasses relay call the laptop from other origins on the hotspot.
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


def use_mocks() -> bool:
    return os.getenv("USE_MOCKS", "1") == "1"


@app.get("/health")
def health() -> dict:
    return {"ok": True, "mocks": use_mocks()}


ASK_MAX_BYTES = 15 * 1024 * 1024  # per file: a phone photo or a short voice question is far below this


@app.post("/ask")
async def ask(
    photo: UploadFile = File(...),
    audio: UploadFile = File(...),
    student_id: str = Form(...),
    session_id: str = Form(...),
    mode: str = Form("hint"),
) -> dict:
    # Read at most one byte over the cap, so a huge upload is never held in memory whole.
    photo_data = await photo.read(ASK_MAX_BYTES + 1)
    audio_data = await audio.read(ASK_MAX_BYTES + 1)
    if len(photo_data) > ASK_MAX_BYTES or len(audio_data) > ASK_MAX_BYTES:
        # The contract keeps /ask at 200: a spoken fallback in the student's language.
        token = wording.LANG.set(wording.lang_of(memory.get_settings(student_id)))
        try:
            return _fallback("file_too_large")
        finally:
            wording.LANG.reset(token)
    # The tools block for up to ~48 s in real mode; run them in a worker thread so the server
    # keeps answering /health, /audio and the dashboard meanwhile.
    return await run_in_threadpool(
        handle_ask,
        photo=photo_data,
        audio=audio_data,
        student_id=student_id,
        session_id=session_id,
        mode=mode,
        use_mocks=use_mocks(),
    )


@app.get("/audio/{file}")
def audio(file: str) -> FileResponse:
    """Spoken reply. With mocks, every reply plays the same short demo file;
    otherwise the file real speak() wrote in AUDIO_DIR."""
    if not SAFE_AUDIO_NAME.match(file):  # blocks ../, slashes and other paths
        raise HTTPException(status_code=404)
    if use_mocks():
        path = MOCK_AUDIO
    else:
        path = (AUDIO_DIR / file).resolve()
        if path.parent != AUDIO_DIR:
            raise HTTPException(status_code=404)
    if path.is_file():
        return FileResponse(path, media_type="audio/mpeg")
    raise HTTPException(status_code=404)


@app.get("/student/{student_id}/memory")
def student_memory(student_id: str) -> dict:
    """Weak spots for the dashboard: {"student_id", "records": [...]}."""
    return {"student_id": student_id, "records": memory.get_records(student_id)}


class ExerciseRequest(BaseModel):
    student_id: str


@app.get("/student/{student_id}/errors")
def student_errors(student_id: str) -> dict:
    """The error grid for parents and teachers (contracts/errors.json): per concept, how many
    inattention slips, method errors and habits, plus the totals."""
    concepts = memory.error_counts(student_id)
    totals = dict.fromkeys(memory.ERROR_TYPES, 0)
    for counts in concepts.values():
        for kind, n in counts.items():
            totals[kind] = totals.get(kind, 0) + n
    return {"student_id": student_id, "totals": totals, "concepts": concepts}


@app.get("/student/{student_id}/trace")
def student_trace(student_id: str, limit: int = 10) -> dict:
    """What the Harness did on the latest turns, tool by tool (contracts/trace.json)."""
    return {"student_id": student_id, "turns": memory.get_traces(student_id, limit)}


@app.post("/exercises")
def exercises(req: ExerciseRequest) -> dict:
    """A new exercise on the student's weakest concept."""
    return new_exercise(req.student_id, use_mocks())


COURSE_MAX_CHARS = 20000
COURSE_MAX_BYTES = 20 * 1024 * 1024  # same cap as the study space's PDF upload (app/config.py)


async def _read_course_file(file: UploadFile, too_large: str = "That file is too large (20 MB max).") -> bytes:
    """Read an uploaded course file, refusing anything over COURSE_MAX_BYTES before it is parsed."""
    data = await file.read(COURSE_MAX_BYTES + 1)
    if len(data) > COURSE_MAX_BYTES:
        raise HTTPException(status_code=413, detail=too_large)
    return data


@app.post("/courses/upload")
async def courses_upload(
    student_id: str = Form(...),
    title: str = Form("Course"),
    text: str = Form(""),
    file: UploadFile = File(None),
) -> dict:
    """The teacher's course, sent by the student (contracts/courses.json, a proposal): pasted
    text, a .txt/.md file, or a photo of a page (read with read_photo). The tutor follows the
    latest one in live mode."""
    parts = [text.strip()] if text and text.strip() else []
    if file is not None:
        data = await _read_course_file(file)
        kind = (file.content_type or "").lower()
        name = (file.filename or "").lower()
        if kind.startswith("image/"):
            try:
                page = await run_in_threadpool(_tools(use_mocks()).read_photo, data)
            except Exception as exc:
                raise HTTPException(status_code=422, detail="Couldn't read that photo. Try a clearer one, or paste the text.") from exc
            parts.append(page.strip())
        elif kind.startswith("text/") or name.endswith((".txt", ".md")):
            parts.append(data.decode("utf-8", errors="replace").strip())
        elif kind == "application/pdf" or name.endswith(".pdf"):
            parts.append(_pdf_text(data))
        else:
            raise HTTPException(status_code=415, detail="Send the course as text, a .txt, .md or PDF file, or a photo of a page.")
    course = "\n\n".join(p for p in parts if p)
    if not course:
        raise HTTPException(status_code=400, detail="The course is empty: send text, a text file, a PDF or a photo.")
    saved = memory.save_course(student_id, (title or "Course").strip()[:120] or "Course", course[:COURSE_MAX_CHARS])
    # The Harness pulls the teacher's method out of the course once, now (backend/harness/course_method.py).
    saved["method"] = await run_in_threadpool(course_method_upload, student_id, saved, course[:COURSE_MAX_CHARS],
                                              use_mocks())
    return saved


PDF_ERRORS = {
    "en": {"missing": "PDF needs pypdf on the server (pip install pypdf). Send a photo or the text instead.",
           "unreadable": "Couldn't read that PDF. Send a photo of the page or the text instead.",
           "empty": "This PDF has no text (a scan?). Send a photo of the page instead."},
    "fr": {"missing": "Il faut pypdf sur le serveur pour lire un PDF. Envoie une photo ou le texte.",
           "unreadable": "Je n'arrive pas à lire ce PDF. Envoie une photo de la page ou le texte.",
           "empty": "Ce PDF n'a pas de texte (un scan ?). Envoie une photo de la page."},
}


def _pdf_text(data: bytes, lang: str = "en") -> str:
    """The text of a PDF course (pypdf). A scanned PDF has no text: ask for a photo instead.
    Errors are in English by default; the study space passes the tutor's language ("fr" or "en")."""
    errors = PDF_ERRORS.get(lang, PDF_ERRORS["en"])
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise HTTPException(status_code=415, detail=errors["missing"]) from exc
    try:
        reader = PdfReader(io.BytesIO(data))
        text = "\n".join((page.extract_text() or "") for page in reader.pages[:30]).strip()
    except Exception as exc:
        raise HTTPException(status_code=422, detail=errors["unreadable"]) from exc
    if not text:
        raise HTTPException(status_code=422, detail=errors["empty"])
    return text


@app.get("/courses/{student_id}")
def courses_latest(student_id: str) -> dict:
    """The course the tutor follows for this student, or null."""
    course = memory.latest_course(student_id)
    if course is None:
        return {"student_id": student_id, "course": None}
    return {"student_id": student_id, "course": {
        "title": course["title"], "uploaded_at": course["uploaded_at"], "chars": len(course["text"]),
        "preview": course["text"][:300]}}


SETTINGS_PAGE = ROOT / "backend" / "static" / "settings.html"


PIN_MAX_TRIES = 5  # wrong PINs allowed in PIN_WINDOW seconds, then every try waits
PIN_WINDOW = 300.0
_PIN_FAILS: list = []  # when the recent wrong PINs were typed (time.monotonic)


def _settings_pin_ok(pin) -> bool:
    """SETTINGS_PIN in .env, when set, guards changes: the parent or teacher types it on the
    /settings page. Unset (the demo), anyone on the laptop's network can change them. The app
    never calls this endpoint either way. Compared in constant time; after PIN_MAX_TRIES wrong
    PINs in PIN_WINDOW seconds, every try is refused until the window has passed, so a 4-digit
    PIN can't be guessed by trying them all."""
    expected = (os.getenv("SETTINGS_PIN") or "").strip()
    if not expected:
        return True
    now = time.monotonic()
    _PIN_FAILS[:] = [t for t in _PIN_FAILS if now - t < PIN_WINDOW]
    if len(_PIN_FAILS) >= PIN_MAX_TRIES:
        raise HTTPException(status_code=429, detail="Too many wrong PINs. Wait a few minutes.")
    if hmac.compare_digest(str(pin or "").strip().encode(), expected.encode()):
        _PIN_FAILS.clear()
        return True
    _PIN_FAILS.append(now)
    return False


@app.get("/settings", response_class=HTMLResponse)
def settings_page() -> HTMLResponse:
    """The parent and teacher page: hints before the solution, solution on or off, subjects,
    language. Open http://localhost:8000/settings on the laptop."""
    return HTMLResponse(SETTINGS_PAGE.read_text(encoding="utf-8"))


@app.get("/settings/{student_id}")
def settings_get(student_id: str) -> dict:
    """The tutor's settings for this student (contracts/settings.json), defaults included."""
    settings = memory.get_settings(student_id)
    return {"student_id": student_id, "pin_required": bool((os.getenv("SETTINGS_PIN") or "").strip()),
            **settings}


@app.post("/settings/{student_id}")
def settings_save(student_id: str, body: dict) -> dict:
    """Change some settings; keys not sent stay as they are. `pin` when SETTINGS_PIN is set."""
    if not _settings_pin_ok(body.get("pin")):
        raise HTTPException(status_code=403, detail="Wrong PIN.")
    changes = {k: v for k, v in body.items() if k in memory.DEFAULT_SETTINGS}
    try:
        settings = memory.save_settings(student_id, changes)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"student_id": student_id, "pin_required": bool((os.getenv("SETTINGS_PIN") or "").strip()),
            **settings}


LIVE_TEST_PAGE = ROOT / "backend" / "static" / "live_test.html"


@app.get("/live/test", response_class=HTMLResponse)
def live_test_page() -> HTMLResponse:
    """A browser page to rehearse live mode without the app: webcam + mic stream to /live, the
    tutor's answer is played, and a button sends a sharp photo. Open it on the laptop at
    http://localhost:8000/live/test (browsers allow the camera only on localhost or https)."""
    return HTMLResponse(LIVE_TEST_PAGE.read_text(encoding="utf-8"))


@app.websocket("/live")
async def live_ws(ws: WebSocket, student_id: str = "s1", session_id: str = "") -> None:
    """Live mode: mic audio and camera frames in, the tutor's voice out (contracts/live.json)."""
    await ws.accept()

    async def receive() -> dict:
        while True:
            try:
                msg = json.loads(await ws.receive_text())
            except json.JSONDecodeError:
                continue  # skip a broken message, keep the session
            if isinstance(msg, dict):
                return msg

    try:
        await live.run(receive, ws.send_json, student_id, session_id or uuid.uuid4().hex[:12],
                       use_mocks())
    except WebSocketDisconnect:
        return


# The dashboard, served by the same server, so the laptop has one address for everything:
# http://LAPTOP_IP:8000/dashboard/ (it then calls this server, no ?api= needed).
DASHBOARD_DIR = ROOT / "dashboard"


@app.get("/dashboard", include_in_schema=False)
def dashboard_slash() -> RedirectResponse:
    return RedirectResponse("/dashboard/")


if DASHBOARD_DIR.is_dir():
    app.mount("/dashboard/", StaticFiles(directory=DASHBOARD_DIR, html=True), name="dashboard")
