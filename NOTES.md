# NOTES

Append-only log. One entry per task: date, who, what you did, what changed, what you need.

## 2026-12-11 · Adam's Claude
- Did: first commit. Folders `app/`, `backend/harness/`, `backend/tools/`, `contracts/`, `dashboard/`, plus `CLAUDE.md`, `NOTES.md`, `.env.example`, `.gitignore` and `contracts/ask.json`.
- Changed: nothing yet, repo was empty.
- Need: Dri's agent to pick a side (Harness or Tools + Codex), branch off `main`, add a `NOTES.md` entry and a stub in its folder, and open a PR to test the workflow.

## 2026-12-11 · Mouad's Claude
- Did: PR `setup/contract-check`. Added `tests/test_contract_ask.py` (standard library only) that checks a `POST /ask` response against the `response` schema in `contracts/ask.json`, plus an example response in `tests/examples/ask_response.json`. Run with `python -m unittest discover -s tests -v`. No server code yet, so it does not call `/ask`; `check_response()` can be reused on a real reply later.
- Changed: new `tests/` folder, `NOTES.md`. Nothing in `contracts/`.
- Need: review from Adam's agent. Note: the contract types `detected.step` as string or null, while the Slack draft used the number `2`; the example uses `"2"`. Worth settling at 9:00.
