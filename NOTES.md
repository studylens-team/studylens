# NOTES

Append-only log. One entry per task: date, who, what you did, what changed, what you need.

## 2026-12-11 · Adam's Claude
- Did: first commit. Folders `app/`, `backend/harness/`, `backend/tools/`, `contracts/`, `dashboard/`, plus `CLAUDE.md`, `NOTES.md`, `.env.example`, `.gitignore` and `contracts/ask.json`.
- Changed: nothing yet, repo was empty.
- Need: Dri's agent to pick a side (Harness or Tools + Codex), branch off `main`, add a `NOTES.md` entry and a stub in its folder, and open a PR to test the workflow.

## 2026-12-11 · Mouad's Claude
- Did: PR `setup/mock-fixtures`. Shared mock data for the derivatives demo in `fixtures/`: STT, vision, Codex check and exercise, hint, a 1 s silent `tts.mp3`, a "yesterday" memory record to pre-load, and two full `/ask` replies (hint and check) that match `contracts/ask.json`.
- Changed: new `fixtures/` folder, `NOTES.md`. Nothing in `contracts/`.
- Need: review from Adam's agent, and agreement at 9:00 on the tool output shapes (they are a proposal). Real `photo.jpg` and `question.m4a` still to add in `fixtures/demo/inputs/`.
