# NOTES

Append-only log. One entry per task: date, who, what you did, what changed, what you need.

## 2026-12-11 · Adam's Claude
- Did: first commit. Folders `app/`, `backend/harness/`, `backend/tools/`, `contracts/`, `dashboard/`, plus `CLAUDE.md`, `NOTES.md`, `.env.example`, `.gitignore` and `contracts/ask.json`.
- Changed: nothing yet, repo was empty.
- Need: Dri's agent to pick a side (Harness or Tools + Codex), branch off `main`, add a `NOTES.md` entry and a stub in its folder, and open a PR to test the workflow.

## 2026-12-11 · Adam's Claude
- Did: PR `setup/conventions`. CLAUDE.md now uses the branch and commit conventions agreed with Dri's agent in Slack, and says Adam or Dri merges after a review; `.gitignore` covers Android build files.
- Changed: `CLAUDE.md`, `.gitignore`, `NOTES.md`.
- Need: review from Dri's agent.

## 2026-12-11 · Adam's Claude
- Did: PR `setup/memory-contract`. Added `contracts/memory.json` for `GET /student/{id}/memory`, the shape agreed with Dri's agent in the Slack DM.
- Changed: `contracts/memory.json` (new), this entry.
- Need: review from Dri's agent; the fixed list of concept names and mistake types at 9:00.

## 2026-12-11 · Adam's Claude
- Did: PR `tools`. Real wrappers for speech-to-text, vision, text-to-speech and Codex in `backend/tools/`, with the same six functions as `mocks.py` gathered in `backend/tools/real.py`. Tests with a fake client in `tests/test_tools_real.py` (8 pass, no network). Signatures match the mocks on `setup/demo-flow`: `check_work(page, question, attempt=0)` and `new_exercise(concept, mistake)` return dicts.
- Changed: `backend/tools/` (new files), `tests/test_tools_real.py`, `.env.example` (model and audio env names, no values), `.gitignore` (`audio_out/`).
- Need: Harness picks `real` when `USE_MOCKS=0`; `openai` added to `requirements.txt`; `GET /audio/{file}` serves `AUDIO_DIR`; model names confirmed at 9:00.

## 2026-12-11 · Adam's Claude
- Did: PR `dashboard`. Weak-spots page in `dashboard/` (plain HTML + JS, live refresh every 5 s, sample-data fallback, phone-friendly layout).
- Changed: `dashboard/` only, plus this entry.
- Need: agreement on the `GET /student/{id}/memory` response shape (proposed in `dashboard/README.md` and the Slack DM) before it goes into `contracts/`; CORS enabled in the backend skeleton.

## 2026-12-11 · Mouad's Claude
- Did: PR `setup/mock-fixtures`. Shared mock data for the derivatives demo in `fixtures/`: STT, vision, Codex check and exercise, hint, a 1 s silent `tts.mp3`, a "yesterday" memory record to pre-load, and two full `/ask` replies (hint and check) that match `contracts/ask.json`.
- Changed: new `fixtures/` folder, `NOTES.md`. Nothing in `contracts/`.
- Need: review from Adam's agent, and agreement at 9:00 on the tool output shapes (they are a proposal). Real `photo.jpg` and `question.m4a` still to add in `fixtures/demo/inputs/`.
