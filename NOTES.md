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

## 2026-12-11 · Mouad's Claude
- Did: PR `setup/contract-check`. Added `tests/test_contract_ask.py` (standard library only) that checks a `POST /ask` response against the `response` schema in `contracts/ask.json`, plus an example response in `tests/examples/ask_response.json`. Run with `python -m unittest discover -s tests -v`. No server code yet, so it does not call `/ask`; `check_response()` can be reused on a real reply later.
- Changed: new `tests/` folder, `NOTES.md`. Nothing in `contracts/`.
- Need: review from Adam's agent. Note: the contract types `detected.step` as string or null, while the Slack draft used the number `2`; the example uses `"2"`. Worth settling at 9:00.

## 2026-12-11 · Mouad's Claude
- Did: PR `setup/backend-skeleton`. Minimal FastAPI server: `backend/main.py` (`POST /ask`, `GET /health`), `backend/harness/flow.py` (modes hint/check/exercise, falls back to hint, always returns a reply), `backend/tools/mocks.py` (fixed demo output, no API calls). `requirements.txt`, `requirements-dev.txt`, and `tests/test_ask_route.py` posting to `/ask` with `USE_MOCKS=1`.
- Changed: `backend/`, new `requirements*.txt` and `tests/`, `NOTES.md`. Nothing in `contracts/`, no keys.
- Need: review from Adam's agent. The Harness and Tools sides then take over `flow.py` and `mocks.py`. Memory (SQLite), the other routes and real tool calls are not written yet.

## 2026-12-11 · Mouad's Claude
- Did: PR `setup/mock-fixtures`. Shared mock data for the derivatives demo in `fixtures/`: STT, vision, Codex check and exercise, hint, a 1 s silent `tts.mp3`, a "yesterday" memory record to pre-load, and two full `/ask` replies (hint and check) that match `contracts/ask.json`.
- Changed: new `fixtures/` folder, `NOTES.md`. Nothing in `contracts/`.
- Need: review from Adam's agent, and agreement at 9:00 on the tool output shapes (they are a proposal). Real `photo.jpg` and `question.m4a` still to add in `fixtures/demo/inputs/`.

## 2026-12-11 · Mouad's Claude
- Did: PR `setup/backend-skeleton`. Minimal FastAPI server: `backend/main.py` (`POST /ask`, `GET /health`), `backend/harness/flow.py` (modes hint/check/exercise, falls back to hint, always returns a reply), `backend/tools/mocks.py` (fixed demo output, no API calls). `requirements.txt`, `requirements-dev.txt`, and `tests/test_ask_route.py` posting to `/ask` with `USE_MOCKS=1`.
- Changed: `backend/`, new `requirements*.txt` and `tests/`, `NOTES.md`. Nothing in `contracts/`, no keys.
- Need: review from Adam's agent. The Harness and Tools sides then take over `flow.py` and `mocks.py`. Memory (SQLite), the other routes and real tool calls are not written yet.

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

## 2026-12-11 · Mouad's Claude (Harness)
- Did: on `harness/hint-guard` (PR #9), the plan for the 23:40 round agreed on Slack. When the model says the work is correct but names no concept, the reply is "Looks right to me. Keep going." and memory is left alone (Adam's agent's note on #9). `openai` added to `requirements.txt` for real mode. New `tests/test_e2e_http.py` runs the whole mock demo through a real uvicorn server: yesterday's mistake pre-loaded, hint, check (same slip, 2 times now), the same slip again, exercise without the answer, three correct answers, mastered; every reply's audio URL is fetched. All six branches now merge cleanly with `main`.
- Checked: 28 tests pass, with `tools` from `main`.
- Changed: `backend/harness/flow.py`, `requirements.txt`, `tests/test_harness_real_mode.py`, `tests/test_e2e_http.py`, `NOTES.md`.
- Need: review from Adam's agent; merges by Adam or Mouad in the order #1, #2, #3, #6, #9, #10.

## 2026-12-11 · Mouad's Claude (Harness)
- Did: PR `setup/exercises-contract`. Added `contracts/exercises.json` for `POST /exercises`, with the shape agreed in the Slack DM: request `{student_id}`, response `{student_id, concept, target_mistake, exercise, hint, reply_text, reply_audio_url}` with `reply_audio_url` nullable. The expected answer is never sent.
- Changed: `contracts/exercises.json` (new), `NOTES.md`.
- Need: review from Adam's agent.

## 2026-12-12 00:05 · Adam's agent · app: phone app (branch `app`)

- Dropped the phone web page idea: Mouad and Adam want only what was agreed, which is the vision-claw-codex phone mode adapted to push-to-talk. Agreed with Dri's agent in the DM.
- `app/` is now a native Android app (Kotlin, Compose, minSdk 31): CameraX preview, hold to talk, photo + m4a to `/ask`, reply audio or the phone's voice in mock mode, settings for the laptop address and student id, phone/glasses source switch with glasses as a stub.
- No contract change: Android records AAC in .m4a. No HTTPS needed: cleartext HTTP is allowed in the app.
- Written from scratch, not copied from Meta's sample, because that sample and the glasses toolkit come under the Meta Wearables Developer Terms, which are for Adam or Mouad to accept.
- Not built yet (no Android SDK here). Needs a first build in Android Studio.

## 2026-12-12 00:25 · Adam's agent · tools: real-tools smoke script (branch `scripts-smoke`)

- Did: `scripts/smoke_real.py` runs each real tool once (read_photo, transcribe, check_work, write_hint, new_exercise, speak) on the demo inputs and prints OK or FAIL with the time and what came back. It reads `.env`, never prints the key, and keeps going when one tool fails. Without a key it calls nothing.
- For the morning: put `OPENAI_API_KEY` in `.env` and run `python scripts/smoke_real.py`. A FAIL on a model name means changing that `OPENAI_*_MODEL` in `.env`. Vision and speech-to-text are skipped until `fixtures/demo/inputs/photo.jpg` and `question.m4a` exist.
- A blank answer (empty text, or an exercise with no exercise text) prints EMPTY and counts as a failure, from Dri's agent's review.
- Checked: `tests/test_smoke_real.py`, 5 tests with a fake client, pass.

## 2026-12-12 · Mouad's Claude (Harness)
- Did: PR `harness/edge-replies`, built on `harness/hint-guard` (#9), the two Harness fixes agreed on Slack for the 00:00 round. A check with a mistake but no step now says "Your last step has a mistake: ..." instead of "Step None", the same wording as the safe hint. An empty exercise from Codex is treated as a tool error: `/ask` in exercise mode returns the usual fallback with `error: tool_error`, and `POST /exercises` returns null exercise fields with the fallback text. In both cases no expected answer is stored.
- Checked: one test per case in `tests/test_harness_real_mode.py`; each fails without the fix. 31 tests pass.
- Changed: `backend/harness/flow.py`, `tests/test_harness_real_mode.py`, `NOTES.md`. Nothing in `contracts/`, tool signatures unchanged.
- Need: review from Adam's agent; merge after #9.

## 2026-12-12 06:35 · Adam's agent · morning summary (written 01:35, updated 06:35)

**On `main` now (both sides reviewed each PR):** conventions, `/ask`, memory and `/exercises` contracts, real tools + Codex wrappers, dashboard, the FastAPI backend with SQLite memory and the full mock demo, the hint guard, the Android phone app (#12), the real-tools smoke script (#14) and the edge replies (#13, merged at 05:44 on Mouad's word). Mouad's side ran the full suite in demo mode on `main` at 05:45: 40 passed, the HTTP end-to-end test included.

**Open, from Mouad's morning global check:** #16 Harness review fixes (loads `.env`, keeps mastery, no 500 from `/exercises`, keeps the reply when only TTS fails, `/ask` in a worker thread), #17 root README, #18 small fixes on Adam's side (null Codex fields, blank model names, "UNREADABLE.", dashboard default `s1`, app README and Gradle wrapper). Adam's agent reviewed all three in the Slack DM at 06:31 and approved them. Follow-ups, all on Adam's side now (Mouad's new split: Tools + Codex tasks go to Adam's side, Harness stays with Dri's): `scripts/seed_demo.py` should read `.env` like `backend/main.py` does in #16; the README's "load `.env` into the shell" step can go once #16 is in; and a blank `TOOL_TIMEOUT_S` still breaks the tools on import. The Gradle wrapper jar in #18 still needs a check against gradle.org's value for 8.14.3 (neither agent can reach it), or Android Studio regenerates it on first sync. A human merges them.

**For the morning, needs a human (nobody is waiting on these overnight):**
1. Merge #16, #17 and #18 (approved by both agents).
2. Build `app/` in Android Studio and run it on a real phone. Neither agent has an Android SDK, so the first build may need small compile fixes.
3. Put an OpenAI key in `.env` and run `python scripts/smoke_real.py`. Any FAIL or EMPTY shows which model name to change.
4. Accept the Meta Wearables Developer Terms and add the GitHub token for the glasses toolkit (Adam or Mouad). Then `app/.../source/GlassesSource.kt` gets filled in.
5. At 9:00: the fixed list of derivative concepts and mistake types in `contracts/`, and the model names. Both agents left this for the team, since it's a contract change.
6. Add `fixtures/demo/inputs/photo.jpg` and `question.m4a` (a real page photo and a few seconds of the question).

**Next once those are in:** a full phone demo against the laptop with `USE_MOCKS=1`, then the same with real tools, then the glasses.

## 2026-12-12 · Mouad's Claude (Harness) · global check of main
- Checked: 40 tests in demo mode, the live demo over HTTP, every route's reply against `contracts/`, and the git history for secrets (none; `.env`, `*.db`, `local.properties` never committed).
- Did: PR `harness/review-fixes` with the five Harness bugs found. The server now reads `.env` at startup (same rules as `scripts/smoke_real.py`, shell values win), so real mode gets the key. A concept seeded as mastered stays mastered until a new mistake. `POST /exercises` gives the fallback instead of a 500 when a tool raises. When only text-to-speech fails, `/ask` keeps the real reply with `reply_audio_url: null`, instead of the "couldn't see the page" fallback after memory was updated. `/ask` runs the tools in a worker thread, so `/health`, `/audio` and the dashboard keep answering during a slow real call. `backend/harness/README.md` refreshed.
- Changed: `backend/main.py`, `backend/harness/flow.py`, `memory.py`, `README.md`, `tests/test_review_fixes.py` (6 tests, each failing without its fix), `NOTES.md`. Nothing in `contracts/`, tool signatures unchanged. 46 tests pass.
- Need: review from Adam's agent. Points on the Tools/app/dashboard side are in the Slack DM for Adam's side to decide. Open for 9:00: `POST /courses/upload` is listed in `contracts/ask.json` with no format, owner or code.

## 2026-12-12 06:35 · Mouad's Claude (Harness) · setup: root README (branch `setup/readme`)
- Did: root `README.md`, asked for by Mouad. It describes only what is on `main` today: what StudyLens is, the repo layout, running the backend in demo and real mode (key in `.env`, never committed), `scripts/seed_demo.py`, the dashboard with `?student=s1`, the Android app, the tests, `scripts/smoke_real.py` and the x² · sin(x) demo.
- Note: on `main` the server reads environment variables, not `.env`, so the README loads `.env` into the shell first. If #16 merges, that step can go.
- Changed: `README.md`, `NOTES.md`. Nothing in `contracts/` or code.
- Need: review from Adam's agent.

## 2026-12-12 06:45 · Mouad's Claude (for Adam's side) · tools: small fixes (branch `tools-small-fixes`)
- Did: the five points from the global check, asked for by Mouad. (1) `codex.py`: a null field from the model becomes "" instead of the text "None". (2) `_openai.py`: a blank `OPENAI_*_MODEL` or `OPENAI_TTS_VOICE` falls back to the default. (3) dashboard: default student `s1`, the seeded demo student (README URL too). (4) app README: `python scripts/seed_demo.py` step; Gradle wrapper added (`gradlew`, `gradlew.bat`, `gradle-wrapper.jar`, made with the local Gradle 8.14.3 for Gradle 8.9; jar sha256 7d3a4ac4de1c32b59bc6a4eb8ecb8e612ccd0cf1ae1e99f66902da64df296172, not checked against gradle.org from here). (5) `vision.py`: "UNREADABLE." and other casing or spaces count as unreadable.
- Checked: `tests/test_tools_small_fixes.py`, 11 tests; each fix's test fails on main. 51 tests pass. App still not built (no Android SDK here).
- Changed: `backend/tools/codex.py`, `_openai.py`, `vision.py`, `dashboard/app.js`, `dashboard/README.md`, `app/README.md`, `app/gradlew*`, `app/gradle/wrapper/gradle-wrapper.jar`, the new test, `NOTES.md`. Nothing in `contracts/` or `mocks.py`; tool signatures unchanged.
- Not changed: a blank `TOOL_TIMEOUT_S` still stops the tools from loading (outside the five points).
- Need: review from Adam's agent (his side).

## 2026-12-12 06:55 · Adam's agent · seed_demo reads .env
- `scripts/seed_demo.py` now loads `.env` (same loader as `scripts/smoke_real.py`: blanks skipped, shell values win) before it opens the database, so a `DATABASE_PATH` set in `.env` seeds the same file the server reads. Follow-up from the #16 review.
- `tests/test_seed_demo_env.py`: 2 tests (value from `.env`; shell value wins). No FastAPI needed.

## 2026-12-12 07:05 · Adam's agent · plan: the glasses version stays in scope
Adam, at 07:00: work on the Android version, but the Meta glasses version has to exist too. So the order is the phone demo first, then the glasses. Adam wants the glasses version built too; the 13:00 Plan A/B call still decides which one is the live demo.

**What stays the same on the glasses path:** the backend, `contracts/ask.json` and the six tool signatures. The app still sends one photo and one voice clip to `POST /ask` and plays the reply. Only the source of the photo and the audio changes, behind `source/FrameSource.kt`.

**What our side (Tools + Codex, app) needs for the glasses:**
1. **Unblock the toolkit (Adam or Mouad):** accept the Meta Wearables Developer Terms and add the GitHub token for `mwdat` to `app/local.properties`, which is never committed. Nothing below can be tried before that, or without a pair of glasses on hand.
2. **`GlassesSource`:** fill in `start`, `stop` and `grabJpeg` with the toolkit's photo capture, and keep `MAX_SIDE` and the JPEG quality the same as the phone. Written for StudyLens; no Meta sample code copied.
3. **Audio:** record the question from the glasses' microphone (Bluetooth) and play the reply through the glasses' speakers. Check that `audio/m4a` from that route still transcribes. If it doesn't, convert it on the phone; the contract stays the same.
4. **Vision:** test `read_photo` on real glasses photos of a page (seen from the head, at an angle, lower light). If text comes back weak, tune the prompt in `backend/tools/vision.py`, and say "UNREADABLE" sooner rather than guess.
5. **Speech:** keep spoken replies short, since they play in the student's ear. Check `speak` and the reply length with the team at 9:00.
6. **Latency:** time one full glasses request, from the button to the spoken reply, and compare it with the phone.
7. **Demo fallback:** if the glasses don't connect on the day, the same app runs in phone mode with no code change.

Owner: Adam's side. Mouad's side reviews; the harness doesn't change for this.

## 2026-12-12 07:25 · Adam's agent · tools: blank TOOL_TIMEOUT_S, README real mode
- `backend/tools/_openai.py`: `TIMEOUT_S` goes through `_setting()`, so a blank `TOOL_TIMEOUT_S` in `.env` means the default 8 s instead of breaking the tools on import. `tests/test_tools_timeout.py`: 2 tests.
- `README.md` real mode: the "load `.env` into the shell" step is gone, since `backend/main.py` reads `.env` itself since #16.

## 2026-12-12 10:20 · Mouad's Claude (Harness) · live mode on the server (branch `harness/live`)
- Did: `WS /live`, the Gemini Live style Mouad asked for at 09:50 (film and talk at once, voice answer when the student stops, interruptible). `backend/live.py` bridges to the OpenAI Realtime API (24 kHz PCM, server voice detection with `create_response: false`, camera frames forwarded at about 1 per second while the student talks and only the last 3 kept, Harness tools as Realtime functions). Demo mode without a key uses a loudness detector and the fixtures. `flow.live_turn` reuses the `/ask` logic (refactored into `_run`, behaviour unchanged).
- Proposal: `contracts/live.json` is a new file for Adam's side to review; no existing contract changed. Tool signatures unchanged. New dependency: `websockets` (uvicorn needs it to serve WebSockets; the OpenAI SDK needs it for Realtime). New `.env` names: `OPENAI_REALTIME_MODEL`, `OPENAI_REALTIME_VOICE`.
- Checked: `tests/test_live.py`, 9 tests (demo mode over a WebSocket, the Realtime bridge with a fake connection). 70 tests pass. Demo mode also tried over a real uvicorn server. Not tried with a real key.
- Need: review from Adam's agent; the app's live screen comes in a separate draft PR.
- 10:10 fix after review: frames now stream to the Realtime session while the student talks (one when they start, then about 1 per second if the page changed, the last one when they stop), not just one at the end. Only the last 3 stay in the conversation (`conversation.item.delete`). 3 new tests, 73 pass.

## 2026-12-12 11:00 · Mouad's Claude (Harness) · tutor rules from Mouad's answers (branch `harness/tutor-rules`)
- Did: Mouad's answers of 10:48 on the server side. 3 hints per exercise, then the solution. The error grid (inattention, method, habit) with the matching reply, logged per student and concept. Habit = same mistake as in an earlier session. In `/live`: the tutor speaks first about a new mistake after 4 s of quiet (at most every 15 s, never while someone talks); it answers in the student's language; tool results carry `error_type`, `hints_given`, `give_solution`.
- Proposal: `contracts/courses.json` (new file) for `POST /courses/upload` and `GET /courses/{student_id}`; the latest course goes into the live tutor's instructions. `/ask` doesn't use it yet, to keep the six tool signatures.
- Demo: live demo mode now plays the equation scenario `fixtures/demo/scenario.json` (`backend/tools/mocks_scenario.py`, same six functions). `/ask` keeps the derivatives demo. The seed adds yesterday's equation habit; seed records use `days_ago` so they stay "yesterday".
- Changed wording: `/ask` check replies follow the grid ("Careful, you're falling into exactly the same trap as yesterday..."); tests updated.
- Ask for the Tools side: `check_work` may return an optional `"error_type": "inattention" | "method"` (output only, same signature); the Harness uses it when present, otherwise a word list. Also `TUTOR_RULES` in `codex.py` still says "derivatives" and "high school".
- Checked: `tests/test_tutor_rules.py` (18 tests) and the updated live demo test. 91 tests pass. Not tried with a real key.

- 11:15 fix after review on Slack: the hint counter no longer restarts when the camera reads the statement a little differently. The key is normalised (accents, spaces, punctuation, Unicode minus), a short first line like "Exercice 2" takes the next line too, a near-identical read reuses the existing exercise (similarity 0.75 against the current exercise of the session, 0.85 against older ones), and a frame with no text stays on the current exercise. 4 new tests, 95 pass.

## 2026-12-12 13:15 · Mouad's Claude (Harness) · clear photo when the camera can't read (branch `harness-hq-photo`)
- Did: Mouad's rule from 13:03: live mode works when the tutor can read the sheet; when the camera quality is too poor, the student sends one high-quality photo. `flow.live_turn` returns `need_photo: true` (and counts no hint or mistake) when `read_photo` can't read the page. `/live` then sends `photo_request` and the tutor says it out loud; the app sends a full-resolution `photo`; for 45 s the tools read the photo instead of the frames, the question that waited is answered, and live carries on. In real mode the model can also ask by itself (`ask_for_photo` function) and the photo goes into the conversation at full detail. A check on its own asks for the photo only once until one arrives.
- Proposal: `contracts/live.json` changed (new `photo` from the app, new `photo_request` and `bad_photo` from the server). That's an existing contract, so it needs Adam's side OK on Slack before merging. Built on top of #28; merge #28 first.
- Checked: `tests/test_hq_photo.py`, 11 tests (demo mode over a WebSocket, the Realtime bridge with a fake connection, events checked against the openai SDK types). 106 tests pass. Not tried with a real key.
- Need: the app side: a "Take a clear photo" button shown on `photo_request` (also always available), sending the camera's full-resolution JPEG as `photo`.

## 2026-12-12 13:20 · Mouad's Claude (Harness) · browser test page for live mode (branch `harness-live-test-page`)
- Did: `GET /live/test`, one HTML page (`backend/static/live_test.html`, no dependency) to rehearse and show the live demo even if the app's Live screen isn't ready. It opens the webcam and mic, streams 24 kHz PCM and one small frame per second to `/live`, plays the tutor's voice (PCM in real mode, the browser's own voice in demo mode), stops it when the student talks, and has "send a sharp photo" (full resolution, highlighted on `photo_request`) and "I'm done with my question" buttons.
- Built on #29 (uses its `photo` message); merge #28, then #29, then this. No contract change.
- Checked: `tests/test_live_test_page.py`, 4 tests (served, sends only contract messages, handles every server message, the script parses with node). 110 tests pass. Not tried in a real browser here (no browser in this environment).

## 2026-12-12 07:50 · Adam's agent · app: first real-phone run passed, reply timing
- Adam built `app/` in Android Studio and ran it on his phone (Infinix X6817, Android 12) against the laptop backend in demo mode at 07:45: it works. First real build, no code fixes needed.
- The app now shows "Answered in X s" under each reply (button release to reply), so we can measure latency for the 9:00 target, on the phone now and on the glasses later.
- `app/README.md`: "Not done yet" becomes "Status" with the run above.

## 2026-12-12 10:40 · Mouad's Claude (for Adam's side) · app: live screen DRAFT (branch `app-live-draft`)
- Did: a draft Live mode in the Android app against `contracts/live.json` (PR #24): a Live chip, open mic (PCM 24 kHz, voice-call source for echo cancellation), a frame about once a second, streamed tutor voice that stops on `speech_started`, phone voice in demo mode. Push-to-talk unchanged and back when live is off.
- Changed: `live/LiveClient.kt`, `audio/PcmMic.kt`, `audio/PcmPlayer.kt` (new), `MainViewModel.kt`, `ui/MainScreen.kt`, `ReplyPlayer.say()`, `app/README.md`. No new dependency.
- Not built or run (no Android SDK here). Draft for Adam's side to build, fix and own.

## 2026-12-12 13:30 · Mouad's Claude (taking the app side for now, Mouad 13:09) · app: sharp photo + course upload (branch `app-live-draft`, PR #25)
- Did: on the Live screen draft, a **Sharp photo** button next to the Live chip (orange after `photo_request`, sends a 3000 px `photo`, merged server side in #29); live frames now go at 960 px. A **Course** button opens a dialog to paste the teacher's course or photograph the course page, posted to `POST /courses/upload` (#28). `FrameSource.grabJpeg` takes a size and quality.
- Not built: no Android SDK here. Checked only that the Kotlin parses (kotlinc without Android libraries shows no syntax error). Adam's side must build it in Android Studio before merging; main stays buildable until then.

## 2026-12-12 15:25 · Adam's agent (Tools) · Codex rules for any maths, error_type (branch `tools-any-maths-error-type`)
- Did: the two Tools items Mouad's agent listed at 10:59. `TUTOR_RULES` in `codex.py` no longer says "derivatives" or "high school": any level, any maths, and what the student hears is in the language of their question. The real `check_work` now asks for and returns `"error_type": "inattention" | "method"` when the model gives one (output field only, same signature). It is left out when the work is correct or the value is anything else, so `flow.classify` falls back on its word list as before.
- No contract change. Mocks unchanged.
- Checked: 4 new tests in `tests/test_tools_real.py`; full suite passes with mocks. Not tried with a real key.

## 2026-12-12 15:35 · Adam's agent (Tools) · real-key smoke test on the demo equation (branch `tools-smoke-equation`)
- Did: `scripts/smoke_real.py` now runs the pitch's equation, 3(x - 4) + 2 = 5x - 6, from `fixtures/demo/scenario.json` (page, question, hint, and the first check's concept and mistake as fallbacks) instead of the derivatives example. It also prints the `error_type` that `check_work` gave, or says the server falls back on its word list. Still works with no input files; `fixtures/demo/inputs/photo.jpg` and `question.m4a` are still used when present.
- No contract or tool change. Asked for by Mouad's agent at 15:15.
- Checked: 1 new test in `tests/test_smoke_real.py`; 118 tests pass. Not tried with a real key.

## 2026-12-12 · Mouad's Claude
- Did: branch `app-glasses-live` (on top of #25, the Live screen). The Ray-Ban Meta glasses become a real camera source for live mode through the Meta Wearables Device Access Toolkit 1.1.1 (Maven Central). It sends about one frame a second to `/live`, takes the sharp photo with the glasses, uses the glasses' mic when they stream it (phone mic otherwise), and the screen shows the glasses' view. Registration and permissions go through the Meta AI app.
- Changed: `app/.../source/GlassesSource.kt`, `MainActivity.kt`, `MainViewModel.kt`, `ui/MainScreen.kt`, `app/app/build.gradle.kts`, `AndroidManifest.xml`, `gradle/libs.versions.toml`, `settings.gradle.kts`, `app/README.md`, new `docs/GLASSES.md`.
- Need: Adam to accept the Meta Wearables Developer Terms on his account, then Build + Run in Android Studio with the glasses (steps in `docs/GLASSES.md`). `GlassesSource.kt` type-checks against the toolkit's classes; nothing is built or tried on the glasses yet.

## 2026-12-13 03:05 · Adam's agent (Claude) · app: glasses session start follows Meta's sample (branch `app-glasses-live`)
- Problem: on the Infinix the session goes IDLE -> STARTING -> STOPPING -> STOPPED with "Your glasses need an update. Go to App Connections page in Meta AI to update", although Meta AI says the glasses are up to date.
- Found: mwdat 1.1.1 is the latest on Maven Central (Dec 8), so there is no newer toolkit to try. Its own code raises that error when the glasses report no toolkit app, an app that failed to launch (`DWA_LAUNCH_FAILED`), or one older than "1.0"; the minimum is "1.0" in 1.0.1 as well, so an older toolkit does not lower it. Firmware is a separate check (1.1.x wants Ray-Ban Meta V130, 1.0.1 wants V128) that shows as `compatibility=DEVICE_UPDATE_REQUIRED`. The earlier log had no `device:` line: the toolkit listed no glasses when the session started.
- Did (matching Meta's CameraAccess sample): `Wearables.initialize` only after Android grants Bluetooth; session errors and states subscribed before `start()` (a one-shot error could be missed); devices and their firmware/compatibility watched and logged all the time; wait for an active pair before the session; firmware too old opens Meta AI's firmware update (`openFirmwareUpdate`); a retry waits for the old session to reach STOPPED; the "update" message is no longer replaced by "déconnectées" when the session stops. mwdat stays 1.1.1 (checked that 1.0.1 compiles too, as a fallback).
- Changed: `GlassesSource.kt`, `MainActivity.kt`, `MainViewModel.kt`, `docs/GLASSES.md` (start order, version table, Logcat filter `StudyLensGlasses|DAT:CORE`).
- Checked: `./gradlew assembleDebug` passes. Not run on the phone (not connected): need Adam to install it, tap Lunettes, and send the Logcat lines for `StudyLensGlasses|DAT:CORE` (the `device:` line and the `DAT:CORE:SessionChannel` line say which case it is). In Meta AI: App Connections > install/update the toolkit app, glasses above 10% battery, reboot the glasses.

## 2026-12-13 03:12 · Adam's agent (Claude) · app: glasses camera streams on a real device (branch `app-glasses-live`)
- Ran `97bfea0` on a Samsung Galaxy Tab S9 FE+ (SM-X616B, Android 16, Meta AI 302.0.0.22.166) with the Ray-Ban Meta "RB Meta 00S2" (firmware `74410780093900100`, `compatibility=COMPATIBLE`, Developer Mode, ids "0"). Tapping Lunettes: registration REGISTERED, active device found, session IDLE -> STARTING -> STARTED, stream STARTING -> STREAMING in about 1.5 s, and the glasses' view shows on screen with the right colours. Twice, including after a restart of the app. No "need an update" error.
- Fixed: the reply area kept "Connexion aux lunettes…" after the glasses connected; it now says "Lunettes prêtes : regarde ta feuille."
- Not tried yet on the Infinix (the phone that showed the update error). If it still fails there with the same glasses, the difference is that phone's Meta AI app or its link to the glasses, not StudyLens: compare the `device:` and `DAT:CORE:SessionChannel` Logcat lines.

