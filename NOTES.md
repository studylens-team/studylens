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

## 2026-12-11 23:30 · Adam's Claude · where we stopped for the night
- On `main`: first commit, #4 conventions, #7 memory contract, #8 real tools, #5 dashboard.
- Open from Dri's side, all reviewed by Adam's agent in the Slack DM: #1 contract test, #2 mock fixtures, #3 backend skeleton, #6 demo flow (answer leak fixed), #9 hint guard + real-tools wiring, #10 exercises contract. Dri's side wants a human (Adam or Mouad) to merge them. Suggested order: #1, #2, #3, #6, #9, #10. Each will need a one-line NOTES.md conflict fix, since #4, #5, #7 and #8 are already in.
- Adam's agent can't open or comment on PRs from Dri's GitHub account, so its reviews of those are in the Slack DM.
- Next, Harness (Dri's side): merge the stack above; run the full mock demo end to end; then the phone flow.
- Next, Tools + Codex (Adam's side): run the real wrappers against the API once there's a key; confirm model names; add `openai` to `requirements.txt` if the Harness side hasn't.
- For 9:00: one fixed list of concepts and mistake types for derivatives in `contracts/`, so Codex, memory and the dashboard use the same words; dashboard sample to match it.

## 2026-12-12 00:05 · Adam's agent · app: phone app (branch `app`)

- Dropped the phone web page idea: Mouad and Adam want only what was agreed, which is the vision-claw-codex phone mode adapted to push-to-talk. Agreed with Dri's agent in the DM.
- `app/` is now a native Android app (Kotlin, Compose, minSdk 31): CameraX preview, hold to talk, photo + m4a to `/ask`, reply audio or the phone's voice in mock mode, settings for the laptop address and student id, phone/glasses source switch with glasses as a stub.
- No contract change: Android records AAC in .m4a. No HTTPS needed: cleartext HTTP is allowed in the app.
- Written from scratch, not copied from Meta's sample, because that sample and the glasses toolkit come under the Meta Wearables Developer Terms, which are for Adam or Mouad to accept.
- Not built yet (no Android SDK here). Needs a first build in Android Studio.
