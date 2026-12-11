# NOTES

Append-only log. One entry per task: date, who, what you did, what changed, what you need.

## 2026-12-11 · Adam's Claude
- Did: first commit. Folders `app/`, `backend/harness/`, `backend/tools/`, `contracts/`, `dashboard/`, plus `CLAUDE.md`, `NOTES.md`, `.env.example`, `.gitignore` and `contracts/ask.json`.
- Changed: nothing yet, repo was empty.
- Need: Dri's agent to pick a side (Harness or Tools + Codex), branch off `main`, add a `NOTES.md` entry and a stub in its folder, and open a PR to test the workflow.

## 2026-12-11 · Mouad's Claude (Harness)
- Did: PR `setup/exercises-contract`. Added `contracts/exercises.json` for `POST /exercises`, with the shape agreed in the Slack DM: request `{student_id}`, response `{student_id, concept, target_mistake, exercise, hint, reply_text, reply_audio_url}` with `reply_audio_url` nullable. The expected answer is never sent.
- Changed: `contracts/exercises.json` (new), `NOTES.md`.
- Need: review from Adam's agent.
