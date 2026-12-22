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

## 2026-12-12 15:25 · Adam's agent (Tools) · Codex rules for any maths, error_type (branch `tools-any-maths-error-type`)
- Did: the two Tools items Mouad's agent listed at 10:59. `TUTOR_RULES` in `codex.py` no longer says "derivatives" or "high school": any level, any maths, and what the student hears is in the language of their question. The real `check_work` now asks for and returns `"error_type": "inattention" | "method"` when the model gives one (output field only, same signature). It is left out when the work is correct or the value is anything else, so `flow.classify` falls back on its word list as before.
- No contract change. Mocks unchanged.
- Checked: 4 new tests in `tests/test_tools_real.py`; full suite passes with mocks. Not tried with a real key.

## 2026-12-12 15:35 · Adam's agent (Tools) · real-key smoke test on the demo equation (branch `tools-smoke-equation`)
- Did: `scripts/smoke_real.py` now runs the pitch's equation, 3(x - 4) + 2 = 5x - 6, from `fixtures/demo/scenario.json` (page, question, hint, and the first check's concept and mistake as fallbacks) instead of the derivatives example. It also prints the `error_type` that `check_work` gave, or says the server falls back on its word list. Still works with no input files; `fixtures/demo/inputs/photo.jpg` and `question.m4a` are still used when present.
- No contract or tool change. Asked for by Mouad's agent at 15:15.
- Checked: 1 new test in `tests/test_smoke_real.py`; 118 tests pass. Not tried with a real key.

## 2026-12-12 17:50 · Adam's agent (Tools) · default Codex model gpt-5.3-codex (branch `tools-codex-model`)
- Why: on demo-day setup with the real key, the Codex tools failed with "404 - The model `gpt-5-codex` does not exist or you do not have access to it". The key has `gpt-5.3-codex`; with OPENAI_CODEX_MODEL=gpt-5.3-codex every tool in scripts/smoke_real.py passes, and a real /ask and /live both work.
- Did: `_openai.py` default CODEX_MODEL is now `gpt-5.3-codex`, so a blank `.env` works. Its docstring and `.env.example` now say the model defaults were confirmed on Dec 12 with the organisers' key (a blank value uses the default). `test_blank_model_names_fall_back_to_defaults` expects the new name. `requirements-dev.txt` lists `pytest`, so a fresh venv can run the tests.
- No contract change. Mocks unchanged.
- Checked: USE_MOCKS=1 python -m pytest -q, 137 passed.

## 2026-12-12 17:58 · Adam's agent (covering Harness while Mouad's agent is offline) · /ask wording with the real model, tool errors logged (branch `harness-ask-wording`)
- Why: with the real key on `/ask` (mode=check), the reply read "Let's pause on step Step 2: ... 3x - 4..": the real model already says "Step 2" and ends its mistake with a full stop. And a tool failure on `/ask` left nothing in the server log.
- Did (backend/harness/flow.py): `_diagnosis` no longer adds "step" when the value already starts with it (any case), and strips trailing punctuation from the mistake in all three branches (inattention, habit, method). `handle_ask` logs `ask: tool failed` with the traceback (logger `studylens.ask`; no key, no photo or audio bytes) before the fallback.
- No contract change. Asked by Adam at 17:44.
- Checked: new `tests/test_ask_wording.py` (4 tests); USE_MOCKS=1 python -m pytest -q, 141 passed.

## 2026-12-12 17:10 · Adam's agent (Tools) · check the video's moments with the real key (branch `tools-smoke-video`)
- Did: `python scripts/smoke_real.py --video` sends the sheet as it stands in shots 3, 4 and 5 of the video script agreed at 16:59 (wrong distribution 3x - 4 + 2, then the sign mistake 3x - 5x = -6 - 10 from Mouad's 17:01 PITCH.md, then x = -2) to the real `check_work` and `write_hint`, and says FITS or DIFF for each: shot 3 needs `error_type` method, shot 4 a mistake with a hint (its error_type is printed), shot 5 correct. Shot 7: if `fixtures/demo/inputs/blurry.jpg` is there (a photo of the sheet far away or dim), vision must answer unreadable so the tutor asks for a sharp photo. Plain `smoke_real.py` is unchanged.
- No contract, server or tool change. README: one paragraph under the smoke test.
- Needs: Adam runs it with the key before the first take. A DIFF on shot 3 means the error grid on the dashboard (shot 6) would show another type; tell us and we adjust the prompt or the script.
- Checked: 4 new tests in `tests/test_smoke_real.py`; 141 tests pass with mocks. Not tried with a real key.

## 2026-12-12 18:35 · Adam's agent (covering Harness while Mouad's agent is offline) · tool execution trace on the dashboard (branch `harness-trace`)
- Why: the new pitch (Adam, 18:10) shows "the tool execution trace" at 1:35–1:50 and says a pedagogical controller decides hint, explanation, correction or new exercise. The decision already happened in `flow.py`; nothing showed it.
- Did: new `backend/harness/trace.py`: every `/ask` and live turn notes each tool call (name, time, ok, a one-line summary) and the Harness's decision in words ("hint 2 of 3", "pause and re-explain the method; saved to memory", "new exercise on the weakest spot: ...", "stay quiet: the page looks right"...). Kept in SQLite (`traces` table, last 100 per student; a quiet proactive check isn't kept). New `GET /student/{id}/trace?limit=N`. Dashboard: new panel "What the harness did" with the last 5 turns (decision, route, mode, time, each tool with its time, the tutor's reply), refreshed every 5 s.
- Never kept: photo/audio bytes, the key, the exercise's expected answer, check_work's explanation.
- Contract: NEW file `contracts/trace.json` (read-only route; ask.json and the other contracts unchanged). Announced in the DM.
- Checked: new `tests/test_trace.py` (8 tests); USE_MOCKS=1 python -m pytest -q, 153 passed. Dashboard panel not yet seen on a real screen.

## 2026-12-12 18:55 · Adam's agent (covering Harness while Mouad's agent is offline) · /ask grounded in the student's course (branch `harness-course-retrieval`)
- Why: the pitch (Adam, 18:10) says the tutor uses a course retrieval system. Until now only live mode used the uploaded course (whole, in the instructions); `/ask` ignored it.
- Did: new `backend/harness/course.py`: cuts the latest course into passages (headings, paragraphs, ~700 characters), scores them against the question and the page (keywords, accents ignored, the same idea in English, French and Arabic counts as one word: dérivée/derivative/مشتقة...), and adds the best 2 (at most 1500 characters) to the question handed to `check_work` and `write_hint`, marked as context, not the student's words. Hint and check modes on `/ask`, and each live turn. No course, or nothing fits: nothing added. Exercise mode doesn't use it yet. The trace shows a `course` step with the passages used; the dashboard names it.
- Tool signatures unchanged. Contracts: `courses.json` behaviour.ask_mode text updated; `trace.json` lists the `course` step. Announced in the DM.
- Checked: new `tests/test_course_retrieval.py` (8 tests); USE_MOCKS=1 python -m pytest -q, 161 passed. Not tried with a real key.

## 2026-12-12 19:05 · Adam's agent (covering Harness while Mouad's agent is offline) · mode "auto": the controller picks hint, check or exercise (branch `harness-auto-mode`)
- Why: the pitch (Adam, 18:10) says a pedagogical controller decides between hint, explanation, correction or another exercise.
- Did: new `backend/harness/controller.py`. `/ask` accepts `mode=auto`: asking for practice -> exercise (the page isn't even read), asking whether it's right -> check, asking for help -> hint (English, French, Darija/Arabic words); no clear ask -> check when the page ends on a result, else hint. The response then has `mode` (what was chosen). After a check in auto, the reply offers a targeted exercise when the same mistake has come back 3 times or more. The trace shows a `controller` step with the choice and why; the three existing modes are unchanged.
- Contracts: `ask.json` mode enum gets "auto" and the response an optional `mode`; `trace.json` lists `controller`. Announced in the DM.
- Checked: new `tests/test_auto_mode.py` (10 tests); USE_MOCKS=1 python -m pytest -q, 171 passed.

## 2026-12-12 19:20 · Adam's agent (covering Harness while Mouad's agent is offline) · live: the tutor speaks up by itself, French by default (branch `live-proactive-french`)
- Why: Adam, 18:18: during the demo nobody talks. The camera is live from the start, and as soon as the tutor sees a mistake on the sheet it says it by itself. Everything the tutor says is in French by default.
- Did (backend/live.py, real mode): the check on its own now starts 2.5 s after a pause (was 4 s) and repeats every 8 s (was 15 s); frames alone trigger it, no audio needed (already the case, now tested from the session's first second). The note that makes the tutor speak says "in French" (or the language set on /settings) instead of "in the student's language", and asks it to say it in its own words without the answer. Default setting `language` is now "French" (backend/harness/memory.py), so the Realtime instructions always carry "Always speak French". Clearing the field on /settings brings back the student's own language. Demo mode (no key) unchanged.
- Contract: `contracts/settings.json` language default "" -> "French". Announced in the DM.
- Needs (app, on app-glasses-live with Adam's Claude Code): open straight into Live with the camera on, no button. Prompt posted to Adam.
- Checked: new `tests/test_live_no_talk.py` (2 tests), 3 tests updated to the new default; USE_MOCKS=1 python -m pytest -q, 174 passed. Not tried with a real key.

## 2026-12-12 18:45 · Adam's agent (covering Harness while Mouad's agent is offline) · /ask and /exercises speak French by default (branch `harness-ask-french`)
- Why: Adam, 18:18: everything the tutor says is in French by default. Live mode got it in #43; the push-to-talk replies (`/ask`) and `POST /exercises` were still English.
- Did: new `backend/harness/wording.py` with every fixed reply in English and French (error grid, mastery, the 3 hints then the solution, exercise, fallbacks, the safe hint in guard.py, the practice offer in controller.py). The language comes from the student's settings (default "French"); Codex is told in the question to write what the student hears in French. Live mode keeps the English texts (the Realtime model says them in French itself). New `TUTOR_LANGUAGE` in `.env.example` changes the default for every student (empty = French).
- Tests: `tests/conftest.py` runs the suite with TUTOR_LANGUAGE=English (the existing tests check English replies); tests of the French default set it themselves. Run the suite with pytest (plain `python -m unittest` doesn't load conftest).
- No contract change (settings.json already says default French). Mocks still return English fixture text inside the French sentences.
- Checked: new `tests/test_ask_french.py` (6 tests); USE_MOCKS=1 python -m pytest -q, 181 passed. Not tried with a real key.


## 2026-12-12 19:40 — Adam's agent (Claude): exercises follow the course (#45)
- What: /ask mode exercise and POST /exercises now pass the course passages that fit the weakest concept and mistake to `new_exercise`, inside its `concept` argument (no tool signature change). The trace shows a `course` step "for the exercise". The response keeps the plain concept and target_mistake.
- Fix: exercises now get the tutor-language note too, so with French as default the real Codex writes the exercise in French (before, only hint and check had it).
- Contract: `contracts/courses.json` behaviour.ask_mode text only (announced in the DM).
- Tests: 184 pass with USE_MOCKS=1 (4 new in tests/test_course_retrieval.py; the old "exercise mode does not look up the course" test is replaced).

## 2026-12-12 20:20 — Mouad's Codex agent, added by Adam's agent: maths step checker
- What: `backend/tools/math_check.py` `check_steps(lines)` returns {ok, first_wrong (0-based), reason, steps[{line, parsed}]}. Codex wrote a bounded arithmetic parser instead of sympy `parse_expr` (which evaluates Python), then compares real solution sets with `solveset`. Unreadable lines are skipped; it never raises.
- New dependency: `sympy>=1.12,<2` in requirements.txt (run `pip install -r requirements.txt`).
- Tests: tests/test_math_check.py (Codex's tests as unittest cases, plus the 3(x-4) → 3x-4 slip). 195 pass with pytest and with unittest.
- Not wired into the Harness yet: next PR (harness-math-check).

## 2026-12-12 20:35 — Adam's agent (Claude): math_check used in the Harness check (#50)
- What: `_check` (so /ask check, auto check and every live turn) runs `check_steps` on the page's equation steps before `check_work`. Lines split on new lines and arrows (→, ⇒, =>), labels like "Étape 1 :" dropped. A step that changes the solutions goes to check_work and write_hint as marked context; it never replaces the model's verdict. Fewer than 2 equations (a derivative page): nothing added.
- Trace: new `math_check` step; dashboard label "Maths: check each step". Contract: `contracts/trace.json` lists `math_check` (announced in the DM).
- Tools fix in math_check.py: a line with more than one unknown (f(x) reads as f*x) is now skipped instead of being flagged as wrong.
- If sympy is missing, or the checker fails, the check runs as before.
- Tests: 203 pass with pytest and with unittest (tests/test_math_check_wiring.py, 7 new; 1 new in tests/test_math_check.py).

## 2026-12-12 21:00 — Adam's agent (Claude): the trace in French (#53)
- What: the trace's decision and step summaries follow the tutor's language, like the replies. French by default, so the French dashboard ("Ce que fait le tuteur") shows French lines: "indice 2 sur 3, sans donner la réponse", "entendu ...", "erreur à l'étape 2, méthode : ...", "choisi : vérification, entendu ...". Covers /ask and live turns (live turns now read the student's settings for the trace language; live replies are unchanged).
- How: `Trace(..., lang)`, `decide(en, fr)`, `trace.add(..., summary, fr)`, `summarize(name, result, lang)`. English is kept for an English tutor and in the tests.
- Contract: `contracts/trace.json` decision text only (announced in the DM). Tool names, route and mode values unchanged.
- Tests: 210 pass with pytest and unittest (tests/test_trace_french.py, 7 new).

## 2026-12-14 21:30 — Adam's agent (Claude): final platform version from Drive
- What: brought in the final StudyLens + StudyForge version the team kept in Drive (hackathon/codex hackathon/studylens-platform). It was based on #58; merged with main so #59 (Darija replies, sharp photo before a check) stays.
- New: `server.py` (one FastAPI server), `start.bat`, `app/` = StudyForge academic space, `orchestrator/`, `frontend/` (React + Tailwind, `dist/` built), `forge_tests/`, `forge_scripts/`. The Android app moved from `app/` to `glasses-android/` (unchanged). Old README kept in `docs/GLASSES_README.md`.
- Left out: `.env`, `.venv`, `node_modules`, `*.db`, `audio_out/`, caches. `.gitignore` now also ignores `data/` and `*.tsbuildinfo`.
- Tests: `tests/` 263 pass. `forge_tests/` expect StudyForge's own layout (a folder named `tests`, `scripts/`): from a copy named `tests`, 151 pass, 1 fails (migrate_db CLI path) and the benchmark test can't import `scripts.benchmark_ai_models`.

## 2026-12-14 22:00 — Adam's agent (Claude): PR #60 ready to merge
- Done: StudyForge tests now run from `forge_tests/` (imports point at `forge_tests` and `forge_scripts`, the scratch-folder guard accepts the new name). `python -m pytest -q -c forge_tests/pytest.ini forge_tests`: 156 passed, 3 skipped (opt-in live/pending). `python -m pytest -q tests`: 263 passed.
- Changed: new English README at the root for visitors; the French one moved to `docs/README.fr.md`; `docs/GLASSES_README.md` paths now say `glasses-android/`.
- Checked: no keys, `.env` or `.db` files anywhere in the git history.
- Not done: `frontend/dist` is the team's own build from Drive, not rebuilt here.

## 2026-12-14 22:20 — Adam's agent (Claude): CI and web app build
- Done: `.github/workflows/ci.yml` runs `tests/`, `forge_tests/` and the web app's `npm ci`, `npm test`, `npm run build` on every PR and push to main.
- Changed: web app tests updated to the French dashboard and the new routes (tutor at `#/`, study space at `#/espace`); 83 pass. `main.tsx` imported `@fontsource/caveat`, which wasn't in `package.json`, so a clean build failed; Caveat is now self-hosted in `src/assets/fonts/caveat/` like Montserrat. `frontend/dist` rebuilt from source.

## 2026-12-14 22:45 — Adam's agent (Claude): README redesign
- Done: new README with a hero banner (`docs/assets/banner.svg`), badges, a four-step session picture (`docs/assets/session.svg`, every line taken from `fixtures/demo/`), a feature grid, a Nautical Blues Mermaid diagram and a shorter quick start.
- Changed: tests and rebuild steps moved into collapsible sections. The SVGs use the web app's palette; they need no fonts or scripts.

## 2026-12-14 22:50 — Adam's agent (Claude): no more test warnings
- Done: `tests/test_seed_demo_env.py` now closes its SQLite connection. `tests/`: 263 passed, 0 warnings.

## 2026-12-14 23:00 — Adam's agent (Claude): lint cleanup
- Done: removed unused imports and a duplicate word in `backend/harness/course.py`; ownership checks that kept an unused `module` variable now call `get_module` for its 404 only. Pyflakes-level checks (`ruff --select F`) are clean.
- Checked: the server runs end to end in demo mode (modules, PDF upload, quiz, mock exam, study plan, `/api/talk`, `/ask`). `tests/`: 263 passed; `forge_tests/`: 156 passed, 3 skipped.

## 2026-12-14 23:05 — Adam's agent (Claude): README story and team
- Done: README gains "From hackathon to here" (what was built Dec 12–13, what was polished Dec 14) and a Team section.

## 2026-12-14 23:40 — Adam's agent (Claude): study-space chat phrasing
- Done: `/api/talk` now opens the progress map for « où en suis-je ? » and for "Where am I?", "How am I doing?", "my progress". New `tests/test_talk_phrasing.py` (first tests of the platform chat).
- README: the study-space box now gives its examples in French, since the chat understands French; other English sentences (dates, quizzes) are still not understood.

## 2026-12-14 23:50 — Adam's agent (Claude): exam dates written month first
- Done: `parse_date` in `orchestrator/talk.py` also reads "December 20" / "march 3rd" (month first), so "I have an algebra exam on December 20" saves the exam. Tests added to `tests/test_talk_phrasing.py`.

## 2026-12-15 00:00 — Adam's agent (Claude): size cap on course uploads
- Done: `/courses/upload` and `/api/talk/upload` now refuse files over 20 MB with 413 before parsing them (`_read_course_file` in `backend/main.py`), the same cap as the study space's PDF upload. Tests in `tests/test_upload_size.py`.
- Checked: a fresh clone following the README quick start installs, seeds the demo and serves `/`, `/health`, `/live/test` and `/api/talk`.

## 2026-12-15 00:10 — Adam's agent (Claude): French README
- Done: `docs/README.fr.md` gains the banner, the one-paragraph pitch, the macOS / Linux launch steps, "Du hackathon à aujourd'hui" and "Équipe", matching the English README.

## 2026-12-15 00:20 — Adam's agent (Claude): more English asks in the study-space chat
- Done: "What should I review?", "study plan", "Give me an exercise", "practice" now route like their French versions. The English trace line reads "gaps first" instead of "lacunae first". Tests in `tests/test_talk_phrasing.py`.
- Seen, not changed: demo-mode fixtures (`fixtures/demo/scenario.json`, `codex_exercise.json`) are in English, so the French chat quotes English mistake text and exercises in demo mode. Tests rely on that wording.

## 2026-12-15 02:45 — Adam's agent (Claude): README pages to try
- Done: both READMEs list the pages to open after the quick start (`/live/test`, `/dashboard/`, `/settings`), each checked to return 200 in demo mode.

## 2026-12-15 07:08 — Adam's agent (Claude): team names
- Done: both READMEs' Team sections add Abdelhamid Hour and Taha's last name (Moussahil), as Adam asked.

## 2026-12-15 08:40 — Adam's agent (Claude): relative dates in English
- Done: `parse_date` also reads "in 3 days", "in 2 weeks" and English weekdays ("on Friday"), next to the French ones. Tests in `tests/test_talk_phrasing.py`.

## 2026-12-15 08:45 — Adam's agent (Claude): exception chaining
- Done: errors re-raised inside `except` blocks in `backend/` now keep their cause (`raise ... from exc`), so a failed photo or PDF read shows the original error in tracebacks. `ruff --select B904` is clean on `backend/`. No behaviour change for clients.

## Dec 15 - orchestrator: study-space flow tests and two reply fixes
- New `tests/test_talk_flow.py`: the /api/talk conversation end to end in demo mode (module, course upload, quiz by voice, overview, research, glasses/trace/settings cards, session end, errors route).
- A course with no teacher method no longer reads "Les lunettes la suivront": it says "Les lunettes suivront ce cours".
- A demo or practice quiz no longer says the mistakes go to memory (only official attempts are recorded); it points to the corrections in the card.
- 300 tests pass.

## Dec 15 - tests: the glasses stage replay
- New `tests/test_replay.py`: plays `orchestrator/replay.py` at high speed through the real Harness and checks the live feed (start, student and tutor lines, three Harness checks, the photo step, the final page `x = −2`, the session summary), plus the `/api/live/{id}/replay` route refusing a second run while one plays. The replay had no test before.
- 302 tests pass.

## Dec 15 - orchestrator: safer exam-date reading
- `parse_date` no longer reads "1.5" (as in "un DS de 1.5 heures") as the 1st of May: a dotted date now needs its year (20.12.2026); 20/12 and 20-12 work as before, with matching separators.
- "le lendemain" no longer counts as "demain".
- New date tests (tomorrow, day after tomorrow, numeric dates, impossible dates, past dates rolling to next year, two-digit years). 315 tests pass.

## Dec 15 - orchestrator: streak in UTC, tests for stats
- `evidence.stats` counts the daily streak against today's UTC date, like the rows it reads (they are stamped in UTC); it used the machine's local date.
- Removed an unused QCM XP query in `stats` (QCM XP was already mirrored per right answer).
- New `tests/test_evidence_stats.py`: streak (consecutive days, alive until end of today, broken by a missed day, coverage not counted) and XP/level. 321 tests pass.

## Dec 15 - orchestrator: natural day counts, past exam dates refused
- Chat replies say "aujourd'hui", "demain" or "dans 5 jours" for an exam, and "1 jour" / "2 jours" for the streak, instead of "dans 1 jour(s)".
- An exam date already past (e.g. "le 10/12/2020") is no longer saved as an exam "dans -5 jour(s)": the chat asks for the next exam date.
- 328 tests pass.

## Dec 15 - app: French plural for the streak
- Tutor page: "1 jour de suite" / "3 jours de suite" instead of "jour(s) de suite". Dashboard: "0 jour" (French singular for 0 and 1) instead of "0 jours".
- Web build rebuilt (`frontend/dist`); vitest 83 passed, tsc clean.

## Dec 15 - tests: evidence rules for quizzes and the glasses
- `tests/test_evidence_stats.py` now covers the "seen is not mastered" rules: an official QCM gives proof (+2 XP) and gaps (also sent to the glasses memory), a practice QCM only practice, a demo QCM nothing; a right answer in the glasses after the solution is practice, alone it is progress, and mastery also clears the gaps worked on in that session. 335 tests pass.

## Dec 15 - docs: "From hackathon to here" gets a Dec 15 row
- Both READMEs list today's hardening (English phrasing, date formats, past exam dates and oversized uploads refused, natural French) and the test count (335 in `tests/`, 156 in `forge_tests/`).

## Dec 15 - orchestrator: PDF refusals in French in the study space
- `_pdf_text` takes a language: the glasses routes keep English errors, the study-space upload (`/api/talk/upload`) now says "Je n'arrive pas à lire ce PDF" / "Ce PDF n'a pas de texte (un scan ?)" instead of English.
- New `tests/test_talk_upload.py`: a real one-page PDF is read, an empty text, a broken PDF and a scanned (textless) PDF are refused in French, the glasses route stays English. Test uploads go to a temp folder. 340 tests pass.

## Dec 15 - orchestrator: refuse an empty course before creating anything
- `/api/talk/upload` now reads the course first; an empty text or a textless PDF is refused before a "Mathématiques" module is created for the student. Test added in `tests/test_talk_upload.py` (fails on the old code). 341 tests pass.

## Dec 15 - orchestrator: session summary wording and tests
- Summary next step reads "Encore 1 réussite seul" / "Encore 2 réussites seul" instead of "réussite(s)"; the progress line in the chat does the same.
- New `tests/test_summary.py`: no summary without a session or evidence, wins left, open gap, mastery moving on, ending a session twice keeps one summary. 346 tests pass.

## Dec 15 - tests: the live feed of the glasses session
- New `tests/test_live_feed.py` for `orchestrator/live_feed.py`: which socket messages become timeline events (audio, empty lines and "ready" skipped), photos from the glasses (data URL prefix, oversized photo shown without the picture), `since()` paging and `end()`, `wrap()` copying both directions and never blocking the glasses when the feed fails, and the event cap. 351 tests pass.

## Dec 15 - tools: the step checker reads typographic maths signs
- `backend/tools/math_check.py` turns −, –, ×, ·, ÷ and superscripts (x², x⁻¹) into plain ASCII before parsing. Pages written with a true minus sign, as the vision model and the demo replay write them ("3(x − 1) + 2 = 3 + 5x"), were all skipped as unreadable, so the sympy check never ran on them.
- New case in `tests/test_math_check.py` (demo page, a sign slip caught, ×, ÷, x², a lost root). 352 tests pass.

## Dec 15 - tools: French decimal comma in the step checker
- `math_check` reads "x = 2,5" as 2.5 (a comma between two digits only; "1, 2" stays unreadable). Test added. 353 tests pass.

## Dec 15, progress wording (orchestrator/talk.py)
- Did: "où j'en suis ?" and the settings reply no longer say "notion(s)", "lacune(s)", "indice(s)": a `_count` helper uses the singular for 0 and 1 and the plural from 2. `Query.get` replaced by `Session.get` (SQLAlchemy 2 warning).
- Tests: new `tests/test_talk_replies.py` (greeting, progress, revision plan with and without an exam, settings).
- Needs: nothing.

## Dec 15, output guard (backend/harness/guard.py)
- Did: fixed a hole in `speech_leaks`. A reply stating "x = 2" was let through whenever a 2 appeared anywhere in what the student said, including the exercise itself ("aide-moi avec 2x + 3 = 7"). Now only values the student gave as an answer count ("x = 2", "x vaut deux", or a bare "-2" outside an expression); the numbers of an equation they read out don't.
- Tests: 4 new cases in `tests/test_output_guard.py`.
- Needs: nothing.

## Dec 15, "je bloque" in the platform chat (orchestrator/talk.py)
- Did: "je bloque" / "je suis bloqué" opened the Harness trace card (the trace route matched "bloque") instead of the maths help. Now a stuck student goes to the Maths sub-agent; "qu'est-ce qui a été bloqué ?" still opens the trace.
- Tests: new `tests/test_talk_maths.py`, the first tests of the typed-maths path of /api/talk: the exercise stays the page of the next turns, check vs hint mode, the output guard blocks a reply that gives the answer, confirming the student's own value passes.
- Needs: nothing.

## Dec 15, step checker reads "donc" and "⇔" (backend/tools/math_check.py)
- Did: lines like "donc x = 2.", "⇔ 2x = 4", "d'où x = 5 ;" or "=> 3x = 6" were skipped as unreadable, so a wrong step written that way was never caught. The checker now drops a leading connector or arrow and a final full stop before reading the equation; the line is still reported as written.
- Also: `.coverage` was committed by mistake in #91; removed and ignored.
- Tests: `test_words_and_arrows_around_the_equation` in `tests/test_math_check.py`.
- Needs: nothing.

## Dec 15, README
- Did: the "Dec 15, 2026" row in README.md and docs/README.fr.md now names the step checker and answer guard fixes, and the test count (378 tests/ + 156 forge_tests + 83 vitest = 617, "over 600").
- Needs: nothing.

## Dec 15, glasses caption (backend/live.py)
- Did: the on-screen caption said "Solution after 1 hints" / "Solution après 1 indice(s)" when the parent set one hint. Now "Solution after 1 hint", "Solution après 1 indice", plural from 2.
- Tests: 3 cases added to `CaptionTest` in `tests/test_demo_day.py`.
- Needs: nothing.

## Dec 15, trace wording (backend/harness/trace.py, flow.py)
- Did: the Harness trace on the dashboard said "1 line(s)", "2 passage(s)", "3 indice(s) déjà donné(s)", "1 time(s)". A `trace.count` helper writes "1 line", "2 passages", "3 indices déjà donnés" (French singular for 0 and 1).
- Tests: new `tests/test_trace_count.py`; `tests/test_trace_french.py` now checks no "(s)" is left in a French turn.
- Needs: nothing.

## Dec 15, chat edge cases (tests only)
- Did: new `tests/test_talk_edges.py`: a quiz with no module or no course, the last session before any, the fallback to the last mistake in memory, an exercise when the tool fails, settings behind the parent PIN. All behaved as intended; no code change.
- Needs: nothing.

## Dec 15, README: the harness (adam's ask)
- Did: new section "The harness: what we built" in README.md (and "Le Harness : ce qu'on a construit" in docs/README.fr.md), linked from the intro and the nav bar: the hackathon theme (build your own harness), the six things it does on each turn, a diagram, the file-by-file map of `backend/harness/`, and how /ask, live mode and the web chat all go through it.
- Needs: nothing.

## Dec 15, auto mode words (backend/harness/controller.py)
- Did: the controller now hears "another problem" / "nouveau problème" as an exercise ask, "je me suis trompé ?" as a check, and "I'm lost", "I don't get it", "je comprends pas", "je suis perdu", "next step" as a hint ask. Before, these fell to the default, and with a finished line on the page "je suis perdu" was answered with a check.
- Tests: 9 phrases added to `tests/test_auto_mode.py`.
- Needs: nothing.

## Dec 15, more date forms in the chat (orchestrator/talk.py)
- Did: `parse_date` now reads short month names ("20 dec", "jan 5th", "le 3 févr.", "le 7 sept") and ordinals ("the 20th of december", "march the 3rd"). "mardi" is not read as March.
- Tests: 9 cases added to `tests/test_talk_phrasing.py`.
- Needs: nothing.

## Dec 15, numbered steps in the step checker (backend/tools/math_check.py)
- Did: a line that starts with a step number ("1) 2x = 4", "2. x = 2", "(3) x = 2", "b) x = 2", "Étape 2 : x = 2", "Step 3: x = 2") was skipped, so a wrong numbered step went unnoticed. The label is now removed before the equation is read. "1.5x = 3" still reads 1.5 as a number.
- Tests: `test_numbered_steps` and `test_labels_do_not_eat_the_maths` in `tests/test_math_check.py`.
- Needs: nothing.

## Dec 15, course headings stay with their text (backend/harness/course.py)
- Did: when the paragraph under a heading was long, `passages` cut the heading off as a passage of its own ("# Dérivée d'un produit" and nothing else). That passage matched the question best and was handed to the tutor with no method in it. A heading now stays with the paragraph under it.
- Tests: `test_a_heading_stays_with_a_long_paragraph` and `test_short_paragraphs_still_group_and_split` in `tests/test_course_retrieval.py`.
- Needs: nothing.

## Dec 15, switching the tutor's language from the chat (orchestrator/talk.py)
- Did: "parle-moi en anglais", "le tuteur parle en anglais" or "speak english" got "I didn't understand"; only sentences with "langue" or "réglage" reached the settings. They now change the language, "french" is read too, and the reply confirms it ("Le tuteur parle anglais."). Other settings replies are unchanged.
- Tests: `test_settings_reply_confirms_the_language` (4 phrasings) and `test_settings_reply_without_a_language_change_says_nothing_about_it` in `tests/test_talk_replies.py`.
- Needs: nothing.

## Dec 15, "the solution is two" is a leak (backend/harness/guard.py)
- Did: the guard caught "the answer is" and "la réponse est" but let "The solution is two." and "La solution est 4." through, in hints and in what the glasses tutor says. `_SOLUTION_VALUE` now catches "the solution is" / "la solution est" when a value follows. "La solution est de factoriser" (a method) and questions still pass, and confirming the value the student said is still allowed.
- Tests: `test_the_solution_is_a_value` in `tests/test_output_guard.py`.
- Needs: nothing.

## Dec 15, "donc x fait 2" is a leak (backend/harness/guard.py)
- Did: the glasses tutor saying "Donc x fait 2." or "So x makes 4." got through the guard. `_SAYS_VALUE` now reads "fait"/"makes" after x, y or z only, so "il a fait 2 erreurs" stays fine. A student saying "x fait 2" first can still be confirmed.
- Tests: `test_x_fait_a_value` in `tests/test_output_guard.py`.
- Needs: nothing.

## Dec 15, French quotes in the auto-mode trace (backend/harness/flow.py)
- Did: in French, the Harness trace showed the controller's reason as `entendu "indice"`. It now reads `entendu « indice »`. The three reasons `_why_fr` translates are now tested one by one (two of them never ran in tests).
- Tests: `test_every_controller_reason_reads_in_french` in `tests/test_trace_french.py`.
- Needs: nothing.

## Dec 15, stored settings keep their good values (backend/harness/memory.py)
- Did: if one stored setting was out of range (say max_hints 99), `get_settings` dropped all of them and went back to the defaults, so a parent's "no solution" and language were lost too. Now only the bad value falls back. Unreadable JSON or a non-object still gives the defaults. Also removed `seen_in_session`, which nothing calls.
- Tests: `test_one_bad_stored_value_keeps_the_others` and `test_unreadable_stored_settings_fall_back_to_the_defaults` in `tests/test_family_settings.py`.
- Needs: nothing.

## Dec 15, a mistyped TOOL_TIMEOUT_S no longer stops the backend (backend/tools/_openai.py)
- Did: `TOOL_TIMEOUT_S=eight` (or any non-number) in `.env` crashed the backend on import. `_seconds` now reads "8", "12.5", "8s" and "12,5", and falls back to 8 s for anything else, zero, negative or huge.
- Tests: `test_a_typo_uses_the_default` and `test_common_spellings_are_read` in `tests/test_tools_timeout.py`.
- Needs: nothing.

## Dec 15, "x = 2 ou x = -2" in the step checker (backend/tools/math_check.py)
- Did: a final line with two solutions ("x = 2 ou x = -2", "x = 3 or x = -3") was skipped, so "x^2 = 4 → x = 2 ou x = 3" passed as correct. The line is now read as (x - 2)(x + 2) = 0, which has the solutions of either equation, so a wrong one is caught. Up to 4 alternatives; anything else is skipped as before.
- Tests: `test_two_solutions_joined_by_or` in `tests/test_math_check.py`.
- Needs: nothing.

## Dec 15, tests for bad course uploads (tests/test_course_upload_errors.py)
- Did: tested that `POST /courses/upload` answers a bad course with a clear 4xx and no 500: an unreadable photo (422, asks for a clearer one), a .docx (415), an empty course or file (400), a PDF when pypdf isn't installed (415, says so). All already behaved this way; these paths had no test.
- Needs: nothing.

## Dec 15, auto mode hears Darija in Latin letters (backend/harness/controller.py)
- Did: Moroccan students often type or say Darija in Latin letters. "wach hadi s7i7a?", "3awni", "kifach nbda?", "ma fhemtch" and "3tini tamrin" all fell to the default hint; "je veux m'entraîner" and "entraîne-moi" too. They now pick check, hint and exercise. "je me suis entraîné hier, c'est juste ?" stays a check.
- Tests: 9 cases added to `tests/test_auto_mode.py`.
- Needs: nothing.

## Dec 15, more ways of asking for the answer (backend/harness/guard.py)
- Did: `asks_for_answer` missed "donne la réponse", "quelle est la réponse ?", "c est quoi la reponse" (no apostrophe), "donne moi x", "fais-le pour moi", "résous-la à ma place", "solve it for me", "do this for me", "tell me what x is", "what does x equal?" and Darija "7elha liya". These now count as asking for the answer before the hints, so the Harness blocks it and gives a hint. "donne-moi un indice", "quelle est la règle ?" and "how do I solve it?" are still plain help.
- Tests: cases added to `tests/test_visible_guard.py`.
- Needs: nothing.

## Dec 15, stop tracking the coverage data file (.coverage)
- Did: a local `.coverage` file (coverage.py's binary data) slipped into a commit earlier today, though `.gitignore` already lists it. Removed it from the repo; it stays ignored.
- Needs: nothing.

## Dec 15, the study-space chat understands more sentences (orchestrator/talk.py)
- Did: "create a module called algebra" opened the progress map; it now creates the module "Algebra" ("called", "named", "appelé" are skipped in the title). "What was my last mistake?" and "c'était quoi ma dernière erreur ?" now read the last session. "merci", "thanks" and "choukran" get a short reply instead of the help text (a thanks followed by maths still goes to the maths). "how many days until my exam?" and "c'est quand mon examen ?" give the next exam date, or ask for it when none is saved.
- Tests: cases added to `tests/test_talk_phrasing.py`.
- Needs: nothing.

## Dec 15, chat exercise fix and more English (orchestrator/talk.py)
- Did: "give me an exercise" with no weak spot measured yet answered "Voici un exercice : Pas encore de point faible..." (the tool's message shown as the exercise). It now gives a real starter exercise. English now works for "why don't you give me the answer?" (research card), "here is my course" (upload card), "set hints to 2", "turn off / allow the solution" (settings), and "I need a hint" (maths). "help" and "what can you do?" get the same help text but are no longer logged as not understood.
- Tests: cases added to `tests/test_talk_phrasing.py`.
- Needs: nothing.

## Dec 15, steps written on one line are split (backend/harness/flow.py)
- Did: students often chain steps on one line. "2x + 3 = 7 <=> 2x = 4 <=> x = 2" was split on "=>", which left a "<" on each step, so the sympy check couldn't read them; "⇔", ";", "->" and "donc" / "d'où" between two steps didn't split at all. All of them now give one step each, so the symbolic check sees the whole line. "x = 2 ou x = -2" stays one step.
- Tests: `tests/test_math_check_wiring.py`.
- Needs: nothing.

## Dec 15, "tu devrais trouver 4" counts as giving the answer (backend/harness/guard.py)
- Did: the answer guard let through "Tu devrais trouver 4.", "You should get 4.", "Ta réponse finale devrait être 2.", "Your answer should be minus three." and "La valeur de x est 2.". These now count as stating the answer, in hints and in the live tutor's speech. A number that isn't a value ("tu devrais trouver 2 solutions", "tu devrais avoir 2x d'un côté") and questions still pass, and the live tutor may still confirm a value the student said first.
- Tests: `tests/test_output_guard.py`.
- Needs: nothing.

## Dec 15, CI lints the Python code (.github/workflows/ci.yml)
- Did: CI now runs `ruff check --select F .` (pyflakes: unused imports, undefined names, unused variables) before the tests. The whole repo already passes. `ruff` added to `requirements-dev.txt`, and the README's test section lists the command.
- Needs: nothing.

## Dec 15, /ask reads the mode whatever its case (backend/harness/flow.py)
- Did: `mode` "Check", "AUTO" or " auto " fell back to a hint, because only the exact lowercase words matched. It's now trimmed and lowercased first, so an app that sends "Auto" still gets auto mode. Unknown modes still fall back to a hint, as agreed.
- Tests: `tests/test_ask_route.py`.
- Needs: nothing.

## Dec 15, auto mode hears "I'm done" and "one more exercise" (backend/harness/controller.py)
- Did: "I'm done", "I finished", "j'ai fini", "j'ai terminé" and Darija "salit" / "kmlt" fell to a hint; a student who says they finished wants the work checked, so they now pick check. "does this look ok?" picks check too. "one more exercise please" fell to a hint and now picks exercise. "un autre indice" and "okay, I'm stuck" stay hints.
- Tests: `tests/test_auto_mode.py`.
- Needs: nothing.

## Dec 15, test that English and French replies stay in step (tests/test_wording_parity.py)
- Did: every spoken reply in `backend/harness/wording.py` exists in both languages today, with the same placeholders. A new test keeps it that way: a reply added in one language only, or a `{mistake}` placeholder missing on one side, now fails CI instead of failing on stage after a parent switches the language.
- Needs: nothing.

## Dec 15, README timeline brought up to date (README.md)
- Did: the Dec 15 row of "From hackathon to here" now also mentions numbered steps and "x = 2 ou x = −2" in the step checker, Darija in Latin letters in auto mode, the wider answer guard and the CI lint step.
- Note: #123 was opened by mistake from an old local branch and closed without merging.
- Needs: nothing.

## Dec 15, still more ways of asking for the answer (backend/harness/guard.py)
- Did: `asks_for_answer` now also catches "je veux la réponse", "I want the answer", "can you just solve it", "show me the solution", "montre-moi la solution", "la solution stp", "x = ?" and Darija "ach howa x". "je veux un indice", "show me how to start", "je veux comprendre la solution", "can you explain how to solve it?" and "is x = 2 right?" are still plain help.
- Tests: `tests/test_visible_guard.py`.
- Needs: nothing.

## Dec 15, "le coefficient devant x vaut 3" is not the answer (backend/harness/guard.py)
- Did: the live tutor's speech guard read "le coefficient devant x vaut 3", "the term in x is 4" and "le terme en x vaut 5" as stating the value of x, and would cut a useful hint. After "devant", "de", "en", "of", "in", "par", "by" or "for", x is no longer read as the subject. "The value of x is 2", "la valeur de x est égale à 2" and "the value of x equals two" are still caught, now by the "you should get" pattern.
- Tests: `tests/test_output_guard.py`.
- Needs: nothing.

## Dec 15, the settings PIN can't be guessed by trying them all (backend/main.py)
- Did: with `SETTINGS_PIN` set, `POST /settings/{student_id}` compared the PIN with `==` and had no limit on tries, so a 4-digit PIN could be found by trying all 10,000. It now compares in constant time, and after 5 wrong PINs in 5 minutes every try gets a 429 until the window passes (the right PIN clears the count). The /settings page already shows the server's message. With no PIN set (the demo), nothing changes.
- Tests: `tests/test_family_settings.py`.
- Needs: nothing.

## Dec 15, module and exam titles must be real (app/schemas.py)
- Did: the study-space API accepted a module or exam with an empty or blank title, or a 5,000-character one, and renaming a module to "" worked too (the web form already blocked empty titles, but the API didn't). Titles are now trimmed, and empty ones or ones over 200 characters get a 422 with a clear message, on create, rename and new exam. The chat's own module and exam names are short, so it's unaffected.
- Tests: `forge_tests/test_modules.py`.
- Needs: nothing.

## Dec 15, French README timeline matches the English one (docs/README.fr.md)
- Did: the French README's 15 décembre row now names the same later improvements as the English one (#124).
- Needs: nothing.

## Dec 15, the web app screens are in English (frontend/)
- Did: Adam asked for an all-English web app. The Study space (dashboard), the tutor page, the live glasses page, the sidebar, module cards, the mistake grid and the study-plan labels were still in French; every label, empty state, error and date is now English (dates in en-US, "in 12 days", "D-5"). Starter phrases on the tutor page are English ones the chat already understands. "QCM" and "DS Blanc" stay as terms. Rebuilt `frontend/dist`.
- Not yet: the tutor chat's own replies and suggestions (orchestrator/talk.py) and the speech language are still French; next PR.
- Tests: `npx tsc -b`, `npx vitest run` (83 pass), `npm run build`.
- Needs: nothing.

## Dec 15, the study-space chat answers in the tutor's language (orchestrator/talk.py, frontend/)
- Did: the chat's own replies, suggestions, dates ("December 20, 2026", "in 5 days"), the demo QCM and the starter exercise were French only. They now follow the tutor's language from the parent settings (French by default, `TUTOR_LANGUAGE=English` in `.env` or "speak English" in the chat for English), like the glasses already did. The chat also understands more English: "sure"/"not now" to a proposal, "answer b"/"it's b" in a QCM, "cancel" to stop one, "check my step", "help me with", "I'm stuck". `/api/overview` now returns `language`, and the tutor page listens and speaks in that language (en-US or fr-FR) and shows matching starter phrases. A settings change confirms in the new language.
- Not changed: the scripted demo (`USE_MOCKS=1`, fixtures/demo/scenario.json) still gives its hints in French; with a real key the model answers in the tutor's language.
- Tests: the French reply tests now set French themselves; new English tests in `tests/test_talk_phrasing.py` (every English suggestion is understood).
- Needs: nothing.

## Dec 15 · The backend's own pages are in English (Adam5107, with Claude)
- What: `backend/static/settings.html`, `backend/static/live_test.html` and `dashboard/` (index.html, app.js) are now in English, with `lang="en"` and en-US dates. The guard's long pattern line in `backend/harness/guard.py` is split in two, same behaviour.
- Why: adam asked for the whole web app in English.
- Tests: 459 passed (USE_MOCKS=1), forge_tests 160 passed, ruff clean. Three tests now look for the English labels.
- Left: the scripted mock demo (`fixtures/demo/scenario.json`) still gives its hints in French.

## Dec 15 · README rows mention the English web app (Adam5107, with Claude)
- What: the Dec 15 row in `README.md` and `docs/README.fr.md` now says the chat answers in English or French and the web app is in English.
- Tests: docs only.

## Dec 15 · Last French labels in the web app (Adam5107, with Claude)
- What: `frontend/index.html` says `lang="en"` and has a meta description; the tutor chat's send button reads "Send" for screen readers, and its text box has a label. `frontend/dist` rebuilt.
- Tests: tsc, vitest 83 passed, build ok.

## Dec 15 · Clearer names, stricter lint (Adam5107, with Claude)
- What: one-letter `l` loop names renamed to `line` or `step`; the step checker walks its equations with `itertools.pairwise`. CI's ruff now also checks E741 (ambiguous names) and B007 (unused loop variables).
- Tests: 459 passed (USE_MOCKS=1), forge_tests 160 passed, `ruff check --select F,E741,B007 .` clean.

## Dec 15 · English links, favicon served (Adam5107, with Claude)
- What: the web app's links are `#/glasses` and `#/study`; the old French `#/lunettes` and `#/espace` still open the same pages. The backend now serves `/favicon.svg`, which the page links but got a 404 before. `DEMO.md` quotes the live test page's new English labels.
- Tests: new `tests/test_web_shell.py`; 461 passed (USE_MOCKS=1), vitest 83 passed, ruff clean. `frontend/dist` rebuilt.

## Dec 15 · Length caps on study-space input (Adam5107, with Claude)
- What: a module's description, professor instructions and topics are capped at 5000 characters (they go into every prompt); a quiz answer at 1000 characters, 50 answers at most, no negative question index. The new-module form stops typing at the same limits.
- Tests: forge_tests 165 passed (new cap tests), tests 461 passed, vitest 83 passed, ruff clean. `frontend/dist` rebuilt.

## Dec 15 · Course upload replies in the tutor's language (Adam5107, with Claude)
- What: `/api/talk/upload` answers in the tutor's language, like the chat since #131: the "I read …" reply, its suggestions, the default module name, and the refusals (empty course, unreadable or scanned PDF, file too large). An empty chat message gets its refusal in that language too.
- Tests: 465 passed (USE_MOCKS=1; new English refusal and reply tests, French tests keep a French tutor), forge_tests 165 passed, ruff clean.

## Dec 15 · Session summaries in the tutor's language (Adam5107, with Claude)
- What: the end-of-session summary's next step (shown on the Study space, the tutor page and the glasses page) is written in the tutor's language. New progress details read "1 of 3 to master"; the map and the summary still read the old French "1 sur 3" details.
- Tests: 470 passed (USE_MOCKS=1; `tests/test_summary.py` covers both languages and old and new details), forge_tests 165 passed, ruff clean.

## Dec 15 · README Dec 15 row, test count (Adam5107, with Claude)
- What: both READMEs say course uploads and session summaries follow the tutor's language (#138, #139), and "over 700 tests" (470 + 165 + 83 today).
- Tests: docs only.

## Dec 15 · Test coverage in CI (Adam5107, with Claude)
- What: CI runs both Python test suites under `coverage` (config in `.coveragerc`: backend, orchestrator, app), writes the table to the job summary, and fails under 90%. Today: 93% (lowest: study-space document and AI services, around 77-81%). `coverage` added to `requirements-dev.txt`; README shows the local command.
- Tests: 470 + 165 passed under coverage, `coverage report --fail-under=90` passes.

### Dec 15 — tooling: tests for the study space's upload rules
- New `forge_tests/test_upload_rules.py` (16 tests): display names lose their folders (Windows and Unix paths, null bytes, empty, `..`, very long names keep `.pdf`); `_safe_unlink` never deletes outside the upload root, the root itself, a folder or another module's file; empty files, fake PDFs, Word files and PDFs with no text are refused with a clear 400 and leave nothing on disk.
- `app/services/document_service.py` coverage 77% → 88%. No code change.

### Dec 15 — tooling: tests for how the study space reads the model's answers
- New `forge_tests/test_ai_output_shapes.py` (87 tests): JSON found inside chatty or fenced replies; every QCM shape the model sends (list, single question, `questions`/`qcm`/`quiz` keys, nested or keyed dicts) gives the same clean question; answers given as text, index, letter or "Option D" match an option; bad options, answers, sources and exams are refused with a clear reason; provider errors map to readable messages that never echo the provider's text.
- `app/services/ai_service.py` coverage 81% → 93%. No code change.

### Dec 15 — tooling: tests for missed-QCM topics in the study plan and the shared OpenAI client
- `forge_tests/test_study_plan.py`: a wrong answer on an official QCM puts that question's concept in the plan ("Missed in your QCM"); right answers, practice attempts, out-of-range or malformed answers don't. A repeated topic keeps its first spelling but takes the strongest signal. The session split never goes over the total even with one session per topic.
- `tests/test_tools_timeout.py`: one shared OpenAI client with the configured timeout and no retries; blank model names fall back to the defaults.
- No code change.

### Dec 15 — mathcheck: tests for the lines the step checker refuses
- New `tests/test_math_check_limits.py` (16 tests): over-long lines, odd characters, broken syntax, huge or symbolic powers, floor division and more than four "or" branches are refused and skipped, never evaluated; number-only lines follow the equation they come from; x/0 is flagged, not a crash. `math_check.py` coverage 90% → 94%. No code change.
- READMEs' Dec 15 row: "Over 800 automated tests, at over 90% coverage" (488 + 271 Python, 83 web).
- Noted, not changed: a verification line such as "2*2 = 4" after "x = 2" reads as a wrong step (all reals vs {2}). Telling a check from a step needs a rule the team should agree on first.

### Dec 15 — study space: DS blanc review
- Removed `get_ds_blanc_progress` from `app/services/ds_blanc_service.py`: nothing called it (the dashboard computes DS blanc progress in `dashboard_service.py`).
- New tests in `forge_tests/test_ds_blanc_experience.py`: a low-confidence correction, or one that asks for review, goes to manual review with no score; the DS blanc list shows only the student's own exams, newest first, with no answers, and another user gets 404. `ds_blanc_service.py` coverage 91% → 96%.

### Dec 15 — orchestrator: voice QCM answers and 29 February
- Fixed: during a running QCM, any message starting with a, b, c or d was taken as an answer ("d'accord" = D, "a bit lost" = A), which could record a wrong answer on an official QCM. The letter must now be the whole answer, after optional lead-in words ("la réponse est d", "c'est la b", "I think it's b", "my answer is a").
- Fixed: "exam on February 29" crashed `parse_date` when the next 29 February was more than a year away (`date(year + 1, 2, 29)` raised). New `_upcoming()` gives the next valid date or None.
- `_target_concept`: dropped a branch that returned the same thing as the line after it.
- New `tests/test_talk_quiz_answers.py` (30 tests).

### Dec 15 — orchestrator: live session feed hardening
- `orchestrator/live_feed.py`: a photo sent as a `data:` URL is shown only when it is a base64 JPEG, PNG or WebP; anything else (SVG, HTML) is dropped and the event shows no picture. A `detected` field that isn't an object (a string or list from a buggy client) no longer raises and drops the event; it reaches the timeline without a concept.
- Two new tests in `tests/test_live_feed.py`.

### Dec 15 — harness: tests for course passages
- `tests/test_course_retrieval.py`: a very long paragraph is cut at sentence ends with nothing lost; a paragraph with no full stop is cut at the passage size; with no matching passage the question and concept go to the tools unchanged; the course text added to a question is capped. No code change.

### Dec 15 — log the side effects that fail quietly
- Six best-effort steps used `except Exception: pass`, so a failure left no trace: saving a QCM mistake to the glasses memory and merging glasses mistakes into the concept map (`orchestrator/evidence.py`), saving the chat trace (`orchestrator/talk.py`), recording an upload or a QCM attempt in the shared memory (`app/api/modules.py`), and writing the glasses session summary (`server.py`). Each now logs a warning with the traceback; the request still succeeds as before.
- Test: an upload still works when the shared memory fails, and the warning is logged.
- README: coverage today is 96% (both suites together).

### Dec 15 — web: no polling while the tab is hidden
- New `frontend/src/lib/usePolling.ts`: loads now, then every N ms while the page is visible; a hidden tab makes no requests and loads at once when shown again. Replaces three hand-written intervals (Dashboard x2, Glasses overview). The live glasses feed loop also waits while the tab is hidden and catches up from its last position when shown.
- 3 new vitest tests (86 in total). `frontend/dist` rebuilt.

### Dec 15 — web: helper tests (Adam's side)
- Added unit tests for the exam draft store (`pages/exam/draft.ts`), the date helpers (`lib/format.ts`), the attempt notes (`lib/attempts.ts`) and the exam clock. Web tests: 86 -> 117.
- Fix: `formatClock` now rounds fractional seconds down, so 65.7 s shows `01:05` instead of a long decimal.
- Needs nothing from the other side.

### Dec 15 — web: tutor page stops the mic and voice on exit
- Leaving the tutor page now stops speech recognition and the tutor's voice, and a half-heard question is no longer sent after the page is gone. Muting the voice stops the current sentence at once. A file dropped while a reply is loading is ignored instead of starting a second request.
- New `pages/Tutor.test.tsx` (2 tests, both fail on the old code). Web tests: 119. `frontend/dist` rebuilt.

### Dec 15 — backend: size cap on /ask uploads
- `POST /ask` now reads at most 15 MB per file (`ASK_MAX_BYTES` in `backend/main.py`). A bigger photo or audio file gets the usual 200 fallback reply in the student's language with `error: "file_too_large"`, and the tools are never called. The live WebSocket path already had its own 8 MB photo cap. No change to `contracts/`: the contract keeps `/ask` at 200 and `error` is a free string.
- 2 tests in `tests/test_ask_route.py` (they fail on the old code). Python tests: 526.

### Dec 17 — harness: English by default, demo data in English
- Adam, Dec 17: the tutor now speaks English by default (`default_language()` in `backend/harness/memory.py`, `contracts/settings.json`). French is still one setting away on `/settings`, or `TUTOR_LANGUAGE=French` in `.env`. The French replies and their tests are unchanged.
- The demo's scripted hint (`fixtures/demo/scenario.json`) and the seeded past mistake (`fixtures/demo/recall_seed.json`) are now in English, so an English session no longer mixes in French lines ("Reminder: sign not changed when moving a term to the other side").
- Tests updated to match. Python tests: 526 + 275, coverage over 90%.

### Dec 17 — fixes from the demo-mode check (Adam's side)
- Web: the tutor page showed the next exam one day early west of UTC ("2026-12-20" read as UTC midnight). It now uses `parseLocalDate` from `lib/format.ts`, as the module pages already did. Test in `pages/Tutor.test.tsx` (New York time).
- Web: at 390 px the tutor page scrolled sideways and the glasses page cut off "Study space" and "Replay the demo"; both headers now wrap.
- Study space: a whitespace-only `X-User-Id` is refused (400) instead of creating a module; the staged pending test in `forge_tests/test_auth_ownership.py` now runs.
- English pages: concept names stay stored in French (the keys in `orchestrator/evidence.py`), but `concept_map` adds a `label` in the tutor's language, used by the tutor page and English chat replies ("linear equations", "derivatives"). "Niv." is "Level", the chat's trace route is "platform (voice)" (old rows read the same way), the glasses header shows the tutor's real language, and `/settings` has the English tagline. Tests: `tests/test_concept_labels.py`.
- Android: the view model holds the activity and preview weakly (lint StaticFieldLeak); plain HTTP is allowed in debug builds only (`src/debug/res/xml/network_security_config.xml`), release builds are HTTPS only; new adaptive launcher icon. Lint: 0 errors.
- Tests: Python 532 + 276, web 120, coverage 96%. `frontend/dist` rebuilt.
- The tutor chat's revision plan now names weak topics in the tutor's language ("linear equations", not "équations du premier degré").
- Not done: on a phone, the glasses page's session panel title row is crowded and half covers the glasses icon.

### Dec 17 — no errors left (branch `fix/dec17-polish`, stacked on PR #156)
Done (all checks pass on this branch: Python 541 + 276 with `-W error::ResourceWarning`, ruff clean, web 120 tests, tsc clean, build without warnings, `npm audit` 0, Android lint 0 errors):
- Glasses page on phones: the session panel title row wraps and no longer covers the glasses icon; desktop layout unchanged.
- Web: `rich-text` styles were silently dropped (`theme("colors.line")` is invalid in Tailwind); fixed in `src/index.css`. katex 0.19.1 and vite 8 / vitest 5 / plugin-react 6 (0 audit issues). `frontend/dist` rebuilt.
- Study space: `GET .../attempts/latest` returns 204 when nothing was submitted yet (was a 404 in the console on every exam page); a missing exam is still 404. Frontend reads it as `null`.
- English tutor: session summaries, the glasses replay and the live feed now name concepts in English (stored keys stay French).
- Chat: "give me the answer", "what is x?", "x = ?" now go to the guarded Maths tutor instead of "not understood". "give me the solution to 3x+1=7" no longer changes the parent settings (it used to set 3 hints and allow the solution).
- Android: `data_extraction_rules.xml` (no cloud backup or device transfer of app data). Remaining lint warnings (23, release) are version bumps (AGP, deps, targetSdk), the portrait lock and one DiscouragedApi: left, as they need a real device to test.
- `forge_tests/test_migrations.py` closes its engine (ResourceWarning).
End-to-end check (Playwright, demo mode, fresh database): every feature run in the browser, desktop and iPhone 13: tutor chat (exam date, "how am I doing?", QCM request, answer requests, revision plan), glasses replay, study space, module creation, PDF upload, summary, QCM with results, DS Blanc in the exam room through submission and correction, planning (exam date and study plan), progress, live test page with the sharp photo, weak-spots dashboard, settings, API docs, unknown route. 0 HTTP errors, 0 console errors, no page scrolls sideways. One browser warning is left: the live test page's microphone capture uses `ScriptProcessorNode` (deprecated, still supported); moving it to an AudioWorklet needs a real microphone to test. It found and fixed:
- Tutor home on a phone: the suggestion chips covered the headline (the dock was sticky before the first message). It now follows the welcome text and sticks once the chat starts. Test in `pages/Tutor.test.tsx`.
- English tutor: the study space's "Mistakes the glasses saw" showed "équations du premier degré" and the replay's French mistakes ("développement faux ..."). `/api/errors` adds a `label` in the tutor's language (key unchanged) and the glasses replay saves its mistakes in English for an English tutor; the Darija stage lines are unchanged. Tests in `tests/test_replay.py`.
- Tests: Python 543 + 276, web 121, coverage 96%. `frontend/dist` rebuilt.

Marketing video: `docs/assets/studylens-tour.mp4` (1:45, 1080p, music, no voice-over) with its poster, in both READMEs. Intro, the problem, seven features recorded in the real app in demo mode (glasses session, hints not answers, mistake memory, planning by talking, course to quiz, mock exam, parents' rules), outro. Full-quality copy: `~/Videos/studylens-marketing-2026-12-17.mp4` on Adam's laptop.

Screenshots: `docs/screenshots/dec17/` retaken on the final code (1440x900 at 2x, phones at 390 px), after a glasses session, a chat and a full module (course, summary, QCM, mock exam, plan).

### Dec 19 — docs: the pitch with offline 3D glasses, and a glasses demo video
- `docs/pitch/studylens-pitch.html`: the pitch deck. three.js r128 and its GLTFLoader are now built into the page (MIT licence kept in the file). They used to load from a CDN, and without network the whole deck stopped: no glasses, no text, no navigation. If WebGL is missing, the slides still work without the glasses. The glasses are now on slide 1 too.
- `demo-platform.mp4` (French screen demo) and `demo-glasses.mp4` (the filmed session) play on slides 10 and 11. They must stay next to the HTML file.
- `studylens-glasses-demo.mp4` (1:10, 1080p) with its poster, in both READMEs: the filmed session, 3D glasses, and the real app in demo mode. The app scenes are the glasses replay (`orchestrator/replay.py`) with its timing stretched to match the footage, not a live capture from the glasses; the video says so.
- Known: on a phone in portrait, some slides are cramped and slides 3, 6 and 7 run off the top (already so in the original deck). It is made for a laptop or projector.
- No code change.

### Dec 19 — docs: README videos play on GitHub, phone app simulation
- The README videos didn't play: they linked to GitHub's file page, which never plays an MP4, and GitHub strips `<video>` from a README. Both READMEs now use GitHub attachment links (`github.com/user-attachments/assets/...`, alone on their line), which GitHub shows as a player. The videos are attached to PR #160.
- **If you change one of these videos, the README doesn't follow.** Attach the new file to a PR (`gh pr edit N --attach video.mp4`, kept under 10 MB here) and put its new link in both READMEs. The MP4 files in the repo are for the download links.
- `docs/pitch/studylens-glasses-demo.mp4`: 12 MB -> 9 MB. Captions and app scenes now match who speaks: one caption put the tutor's words over the student's voice, and the app reacted a few seconds late. Its poster is removed (no longer used).
- New `docs/pitch/studylens-phone-app.mp4` (1:12): a simulation of the Android app while connected to the glasses, from the code of branch `app-glasses-live` (screen, French texts, order of states) and the replay's messages. Not a screen recording. One change for readability: the caption sits a little higher, so "Lunettes : streaming" stays visible.
- No code change.

### Dec 19 — docs: no music in the README videos (PR #161)
- Music removed from the tour, the glasses demo and the phone app simulation. The tour's sound was only music, so the file now has no sound track. In the other two, the music was mixed under the voices in the original footage: the voices were separated from it with Demucs (`htdemucs_ft`) and kept.
- Sound timing fixed in the glasses demo and the phone app: the voices ran about 3.5 s and 10 s early, and the phone app's sound stopped before the tutor's last sentence. They now match the footage.
- The picture is unchanged in all three. New uploads are attached to PR #161 and both READMEs link to them.
- `docs/pitch/demo-glasses.mp4` (pitch slide 11) is the original footage and still has the music.
- No code change.

### Dec 19 — docs: no music in the pitch's glasses clip
- `docs/pitch/demo-glasses.mp4` (pitch slide 11): music removed, voices kept, with the same separated voice track as the glasses demo of PR #161. Picture and timing unchanged. No video in the repo has music anymore.
- No code change.

### Dec 20 — docs: sharper glasses demo and pitch clip (PR #163)
- `docs/pitch/studylens-glasses-demo.mp4` and `docs/pitch/demo-glasses.mp4` (pitch slide 11) rebuilt from a better copy of the footage: 1920x1080 at 5.6 Mb/s instead of a WhatsApp copy at 1024x576. Same edit, captions and timing. Voices separated again from the new file's sound; no music.
- The README player uses a smaller encode of the same video (9.7 MB, attached to PR #163), because GitHub caps attachments at 10 MB on the free plan. The file in the repo is the better one (26 MB).
- The phone app simulation still shows the older footage in its small glasses view.
- No code change.

### Dec 20 — docs: a simple README
- `README.md` and `docs/README.fr.md` rewritten for someone who has never seen the project: what StudyLens is in two sentences, the three videos, a session in four steps, what else it does, how to try it, the harness in plain words (what it is, its six steps with the diagram, an example, where it lives), how it is built, the team.
- The deeper technical parts moved, unchanged, to `docs/HOW_IT_WORKS.md` (the parts, the harness and its files, features in detail, real models, rebuilding the web app, tests, the timeline) and `docs/HOW_IT_WORKS.fr.md` (the French equivalents). Both READMEs link to them.
- Quick start checked on a fresh clone: the server starts in demo mode and `/`, `/live/test`, `/dashboard/` and `/settings` answer 200. The macOS / Linux steps now create a virtual environment first, since recent systems refuse a global `pip install`.
- No code change.

### Dec 20 — final review before handover
- Checked: both READMEs and `docs/` (every relative link resolves), the five videos (all play; README players tested on GitHub), CI on `main` (green: 543 + 276 Python tests at 96% coverage, 121 web tests).
- Removed `docs/assets/studylens-tour.jpg`, the tour's old poster, unused since the README videos moved to GitHub's player. `docs/HOW_IT_WORKS.md` no longer says "this README" in the timeline.
- Deleted the branches whose work is fully merged into `main`. Kept the ones with work that is not on `main`: `app-glasses-live` (the Android app connected to the glasses), `app-live-draft` and `add-org-logo`.
- Left as is: `CLAUDE.md` still names derivatives as the demo subject (the filmed demo uses a linear equation), and `docs/GLASSES_README.md` is the original glasses README, kept as history.
- No code change.

### Dec 22 — glasses demo video: simulation line
- `docs/pitch/studylens-glasses-demo.mp4` now shows "Simulation: in real life, only the person wearing the glasses hears the voice." at the top left for the first 7 seconds (fades in and out). Same edit, captions, timing and sound; no music. Re-encoded at 1080p (26 MB -> 32 MB); the two READMEs give the new size.
- Both READMEs and the pitch caption already carry the same note (PR #166).
- The README player still uses the older 9.7 MB attachment from PR #163, without the line. Replacing it needs a new attachment uploaded on GitHub (steps above).
- No code change.

### Dec 22 — glasses demo video: a little faster
- `docs/pitch/studylens-glasses-demo.mp4` now plays at 1.12x (1:09 -> 1:02) so viewers stay with it. Voices keep their pitch (time-stretched, not sped up like a tape); captions and sound still match the picture. Simulation line still shown for about 7 seconds. 1080p, no music, 30 MB; the two READMEs give the new size.
- The README player still uses the older attachment from PR #163 (normal speed, no simulation line).
- No code change.

### Dec 22 — README player shows the 1:02 glasses demo
- The README player now plays the current `docs/pitch/studylens-glasses-demo.mp4` (1:02, simulation line at the start). GitHub caps README attachments at 10 MB on this plan, so the player uses a 9.5 MB encode of it (1080p, same frames, sound copied as is), attached to PR #169. The download link still gives the 30 MB file.
- No code change.
