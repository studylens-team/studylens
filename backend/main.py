"""StudyLens backend skeleton (FastAPI).

Run from the repo root:
    pip install -r requirements.txt
    USE_MOCKS=1 uvicorn backend.main:app --host 0.0.0.0 --port 8000

The phone app on the same hotspot calls http://<laptop-ip>:8000/ask.
"""

import os
import re
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from backend.harness.flow import handle_ask

ROOT = Path(__file__).resolve().parent.parent
MOCK_AUDIO = ROOT / "fixtures" / "demo" / "tts.mp3"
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
    return handle_ask(
        photo=await photo.read(),
        audio=await audio.read(),
        student_id=student_id,
        session_id=session_id,
        mode=mode,
        use_mocks=use_mocks(),
    )


@app.get("/audio/{file}")
def audio(file: str) -> FileResponse:
    """Spoken reply. With mocks, every reply plays the same short demo file."""
    if not SAFE_AUDIO_NAME.match(file):  # blocks ../, slashes and other paths
        raise HTTPException(status_code=404)
    if use_mocks() and MOCK_AUDIO.is_file():
        return FileResponse(MOCK_AUDIO, media_type="audio/mpeg")
    raise HTTPException(status_code=404)
