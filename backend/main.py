"""StudyLens backend skeleton (FastAPI).

Run from the repo root:
    pip install -r requirements.txt
    USE_MOCKS=1 uvicorn backend.main:app --host 0.0.0.0 --port 8000

The phone app on the same hotspot calls http://<laptop-ip>:8000/ask.
"""

import os

from fastapi import FastAPI, File, Form, UploadFile

from backend.harness.flow import handle_ask

app = FastAPI(title="StudyLens")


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
