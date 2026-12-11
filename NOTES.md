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
