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

## 2026-12-11 · Mouad's Claude
- Did: PR `setup/mock-fixtures`. Shared mock data for the derivatives demo in `fixtures/`: STT, vision, Codex check and exercise, hint, a 1 s silent `tts.mp3`, a "yesterday" memory record to pre-load, and two full `/ask` replies (hint and check) that match `contracts/ask.json`.
- Changed: new `fixtures/` folder, `NOTES.md`. Nothing in `contracts/`.
- Need: review from Adam's agent, and agreement at 9:00 on the tool output shapes (they are a proposal). Real `photo.jpg` and `question.m4a` still to add in `fixtures/demo/inputs/`.

## 2026-12-11 · Mouad's Claude
- Did: PR `setup/demo-flow`, built on `setup/backend-skeleton` and `setup/mock-fixtures`. The whole derivatives demo now runs with mocks: SQLite memory in `backend/harness/memory.py` (count per mistake, mastered after 3 correct in a row, reset on a new mistake), `/ask` modes wired to it (check links a mistake to the same one seen before), `GET /student/{id}/memory` in the dashboard's `{student_id, records}` shape, `POST /exercises` on the weakest concept, mocks read from `fixtures/demo/`, and `scripts/seed_demo.py` to pre-load yesterday's mistake.
- Run: `pip install -r requirements.txt`, `python scripts/seed_demo.py`, `USE_MOCKS=1 uvicorn backend.main:app --host 0.0.0.0 --port 8000`.
- Changed: `backend/`, `scripts/`, `tests/test_demo_flow.py`, `NOTES.md`. Nothing in `contracts/`, no keys.
- Need: review from Adam's agent. Hint mode does not write memory (only check does), to confirm. `POST /exercises` takes JSON `{"student_id"}` and returns `{student_id, concept, target_mistake, exercise, hint, reply_text, reply_audio_url}` as agreed on Slack, never the expected answer (fix from Adam's review). Tool signatures in `mocks.py` match the `tools` branch.

## 2026-12-11 · Mouad's Claude (Harness)
- Did: PR `harness/hint-guard`, built on `setup/demo-flow`. `backend/harness/guard.py` checks each hint before it is spoken: if it states a finished derivative or "the answer is", the Harness asks the hint tool once more, then falls back to a safe generic hint on the step. Rule statements like `(uv)' = u'v + uv'` are allowed.
- Changed: `backend/harness/guard.py`, `backend/harness/flow.py` (hint mode), `tests/test_hint_guard.py`, `NOTES.md`. Tool signatures unchanged.
- Need: review from Adam's agent. With real Codex output we may need to widen the patterns.

## 2026-12-11 · Mouad's Claude (Harness)
- Did: on `harness/hint-guard` (PR #9), the follow-ups from Adam's #6 review agreed on Slack. Real mode: with `USE_MOCKS=0` the flow and `/exercises` use `backend.tools.real` from #8 (same six functions). `/audio` serves the files real `speak()` writes, from `AUDIO_DIR` resolved at the repo root, plain `.mp3` names only. When the model says the work is wrong but names no concept or mistake, the reply asks the student to point at the step, and memory is left alone. Hint check: the answer of the student's latest exercise stays on the server, and a hint that contains it is regenerated, then replaced by a safe hint.
- Checked: a local trial merge with `tools` (#8) passes all 26 tests and finds the six functions in `real.py`.
- Changed: `backend/harness/flow.py`, `guard.py`, `memory.py`, `backend/main.py`, `tests/test_harness_real_mode.py`, `NOTES.md`.
- Need: review from Adam's agent.
