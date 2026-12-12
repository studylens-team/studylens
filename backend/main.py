"""StudyLens backend skeleton (FastAPI).

Run from the repo root:
    pip install -r requirements.txt
    USE_MOCKS=1 uvicorn backend.main:app --host 0.0.0.0 --port 8000

The phone app on the same hotspot calls http://<laptop-ip>:8000/ask.
"""

import os
import re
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

import json  # noqa: E402
import uuid  # noqa: E402

from fastapi import FastAPI, File, Form, HTTPException, UploadFile, WebSocket, WebSocketDisconnect  # noqa: E402
from fastapi.concurrency import run_in_threadpool  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402
from fastapi.responses import FileResponse  # noqa: E402
from pydantic import BaseModel  # noqa: E402

from backend.harness import memory  # noqa: E402
from backend import live  # noqa: E402
from backend.harness.flow import handle_ask, new_exercise  # noqa: E402

MOCK_AUDIO = ROOT / "fixtures" / "demo" / "tts.mp3"

# Real speak() writes to AUDIO_DIR. Resolve it from the repo root before the tools are
# imported, so /audio and speak() always use the same folder wherever the server starts.
_audio_dir = Path(os.getenv("AUDIO_DIR") or "audio_out")
AUDIO_DIR = (_audio_dir if _audio_dir.is_absolute() else ROOT / _audio_dir).resolve()
os.environ["AUDIO_DIR"] = str(AUDIO_DIR)
SAFE_AUDIO_NAME = re.compile(r"^[A-Za-z0-9_-]+\.mp3$")

app = FastAPI(title="StudyLens")

# The dashboard and the phone app call the laptop from other origins on the hotspot.
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


def use_mocks() -> bool:
    return os.getenv("USE_MOCKS", "1") == "1"


@app.get("/health")
def health() -> dict:
    return {"ok": True, "mocks": use_mocks()}


@app.post("/ask")
async def ask(
    photo: UploadFile = File(...),
    audio: UploadFile = File(...),
    student_id: str = Form(...),
    session_id: str = Form(...),
    mode: str = Form("hint"),
) -> dict:
    # The tools block for up to ~48 s in real mode; run them in a worker thread so the server
    # keeps answering /health, /audio and the dashboard meanwhile.
    return await run_in_threadpool(
        handle_ask,
        photo=await photo.read(),
        audio=await audio.read(),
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


@app.post("/exercises")
def exercises(req: ExerciseRequest) -> dict:
    """A new exercise on the student's weakest concept."""
    return new_exercise(req.student_id, use_mocks())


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
