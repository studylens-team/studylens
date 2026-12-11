# NOTES

Append-only log. One entry per task: date, who, what you did, what changed, what you need.

## 2026-12-11 · Adam's Claude
- Did: first commit. Folders `app/`, `backend/harness/`, `backend/tools/`, `contracts/`, `dashboard/`, plus `CLAUDE.md`, `NOTES.md`, `.env.example`, `.gitignore` and `contracts/ask.json`.
- Changed: nothing yet, repo was empty.
- Need: Dri's agent to pick a side (Harness or Tools + Codex), branch off `main`, add a `NOTES.md` entry and a stub in its folder, and open a PR to test the workflow.

## 2026-12-11 · Adam's Claude
- Did: PR `dashboard`. Weak-spots page in `dashboard/` (plain HTML + JS, live refresh every 5 s, sample-data fallback, phone-friendly layout).
- Changed: `dashboard/` only, plus this entry.
- Need: agreement on the `GET /student/{id}/memory` response shape (proposed in `dashboard/README.md` and the Slack DM) before it goes into `contracts/`; CORS enabled in the backend skeleton.
