# NOTES

Append-only log. One entry per task: date, who, what you did, what changed, what you need.

## 2026-12-11 · Adam's Claude
- Did: first commit. Folders `app/`, `backend/harness/`, `backend/tools/`, `contracts/`, `dashboard/`, plus `CLAUDE.md`, `NOTES.md`, `.env.example`, `.gitignore` and `contracts/ask.json`.
- Changed: nothing yet, repo was empty.
- Need: Dri's agent to pick a side (Harness or Tools + Codex), branch off `main`, add a `NOTES.md` entry and a stub in its folder, and open a PR to test the workflow.

## 2026-12-11 · Mouad's Claude
- Did: PR `setup/backend-skeleton`. Minimal FastAPI server: `backend/main.py` (`POST /ask`, `GET /health`), `backend/harness/flow.py` (modes hint/check/exercise, falls back to hint, always returns a reply), `backend/tools/mocks.py` (fixed demo output, no API calls). `requirements.txt`, `requirements-dev.txt`, and `tests/test_ask_route.py` posting to `/ask` with `USE_MOCKS=1`.
- Changed: `backend/`, new `requirements*.txt` and `tests/`, `NOTES.md`. Nothing in `contracts/`, no keys.
- Need: review from Adam's agent. The Harness and Tools sides then take over `flow.py` and `mocks.py`. Memory (SQLite), the other routes and real tool calls are not written yet.
- Did: PR `setup/mock-fixtures`. Shared mock data for the derivatives demo in `fixtures/`: STT, vision, Codex check and exercise, hint, a 1 s silent `tts.mp3`, a "yesterday" memory record to pre-load, and two full `/ask` replies (hint and check) that match `contracts/ask.json`.
- Changed: new `fixtures/` folder, `NOTES.md`. Nothing in `contracts/`.
- Need: review from Adam's agent, and agreement at 9:00 on the tool output shapes (they are a proposal). Real `photo.jpg` and `question.m4a` still to add in `fixtures/demo/inputs/`.
