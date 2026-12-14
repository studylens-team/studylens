# StudyLens

> This is the original README of the glasses tutor, kept for its routes, contracts and demo steps. The Android app now lives in `glasses-android/`, and `app/` holds the StudyForge academic space. The main README is at the repo root.

StudyLens is a live tutor for students, built for the Codex Hackathon in Berkane (Dec 12-13, 2026).
The student wears Ray-Ban Meta glasses (or uses the phone camera), works on paper and talks. The tutor sees the
sheet, hears the student and answers out loud: hints, never the answer, and the full solution only after the hints
(3 by default). It steps in on its own after a silence, names the kind of mistake (inattention, method, habit),
remembers it from one session to the next and follows the teacher's course. Parents and teachers set the rules on
`/settings` and follow the student on the dashboard. When the camera is too blurry, the tutor asks for one sharp photo.

Demo: the equation 3(x - 4) + 2 = 5x - 6 (maths, any level).

## Day of the demo: what's left by hand

Everything else is coded. These steps need a person, a key or the hardware:

1. **Key:** copy `.env.example` to `.env`, put the organisers' OpenAI key in `OPENAI_API_KEY`, set `USE_MOCKS=0`.
   Model names only if the organisers give others than the defaults.
2. **Start:** `python scripts/start_demo.py` (add `--seed` for "yesterday's" mistake, the habit part).
   It checks `.env`, tests every real tool once, starts the server, prints the address for the app and opens
   `/live/test`, `/settings` and `/dashboard/`. If the key fails: `python scripts/start_demo.py --demo`.
3. **Parents' rules:** on `/settings`, set the rules to show in the video (3 hints, solution on, maths).
4. **Glasses (Adam):** accept the Meta developer terms, turn on Developer Mode in the Meta AI app (or put the
   app id and client token in `glasses-android/local.properties`, never in git), pair the glasses with the phone.
5. **App:** in `glasses-android/local.properties`, `studylens.server_url=` the address the script printed (it can also be
   typed in the app). Open `glasses-android/` in Android Studio on branch `app-glasses-live`, Build, Run on the phone,
   tap Glasses, approve in Meta AI, then Live. Details: `docs/GLASSES.md`.
6. **Film:** the 2-minute video from the script in `PITCH.md` (shared files), with the captions on screen
   ("Hint 1 of 3", the error type, "Steps in after a silence", the sharp photo). Then a 1-minute backup cut.
7. **Before going on stage:** video tested on the projected computer with sound, pitch timed at 5 minutes.

## Repo layout

| Path | What |
|---|---|
| `backend/main.py` | FastAPI app: `POST /ask`, `GET /health`, `GET /audio/{file}`, `GET /student/{id}/memory`, `POST /exercises` |
| `backend/harness/` | The `/ask` flow and modes, the hint guard, SQLite memory and mastery (see its README) |
| `backend/tools/` | Vision, speech-to-text, text-to-speech and Codex wrappers, plus mocks (see its README) |
| `contracts/` | JSON contracts: `ask.json` (source of truth for `/ask`), `memory.json`, `exercises.json` |
| `fixtures/demo/` | Demo data the mocks read, and the memory seed |
| `dashboard/` | Plain HTML + JS weak-spots page |
| `glasses-android/` | Android phone app (Kotlin, Jetpack Compose) |
| `scripts/` | `seed_demo.py` and `smoke_real.py` |
| `tests/` | Contract, flow, real-mode and end-to-end HTTP tests |
| `CLAUDE.md`, `NOTES.md` | Team rules, and the running log of who did what |

## Run the backend

Python 3 with the packages in `requirements.txt` (`requirements-dev.txt` adds `httpx` for the tests):

```
pip install -r requirements-dev.txt
cp .env.example .env
python scripts/seed_demo.py
```

`seed_demo.py` loads "yesterday's" mistake for student `s1` (from `fixtures/demo/memory_seed.json`) into the
SQLite file named by `DATABASE_PATH` (default `studylens.db`).

### Demo mode (mocks)

```
USE_MOCKS=1 uvicorn backend.main:app --host 0.0.0.0 --port 8000
```

`USE_MOCKS=1` is the default. The tools then answer from `fixtures/demo/*.json` and no API key is needed.
`GET /health` shows `"mocks": true`.

### Real mode

Put your OpenAI key in `.env` as `OPENAI_API_KEY`, fill in the model names, and set `USE_MOCKS=0`.
`.env` is in `.gitignore`: never commit it, and never put keys in any other file. `.env.example` has the names only.

The server reads `.env` itself when it starts (values already set in the shell win), so start it as usual:

```
uvicorn backend.main:app --host 0.0.0.0 --port 8000
```

To try each real tool once before the demo:

```
python scripts/smoke_real.py
```

It reads `.env` itself (values already set in the shell win), never prints the key, and reports which tools
work. It uses `fixtures/demo/inputs/photo.jpg` and `question.m4a` when they are there.

Before filming the pitch video, `python scripts/smoke_real.py --video` checks shots 3, 4, 5 and 7 against
the real models: the wrong distribution should come back as a method error, the sign mistake 3x - 5x = -6 - 10 as a mistake,
x = -2 as correct, and `fixtures/demo/inputs/blurry.jpg` (if present) as unreadable.

## Dashboard

From the repo root:

```
python -m http.server 8080
```

Then open `http://localhost:8080/dashboard/?api=http://LAPTOP_IP:8000&student=s1`.
Without `?api=`, or when the backend can't be reached, it shows `sample-memory.json` and says so.
It refreshes every 5 seconds. See `dashboard/README.md`.

## Android app

Open `glasses-android/` in Android Studio, run it on a phone on the same Wi-Fi as the laptop, and enter `LAPTOP_IP:8000`
in Settings. The student holds the button to ask, picks Hint, Check my work or Exercise, and hears the reply.
The app has not been built yet, and the glasses source is a stub. See `glasses-android/README.md`.

## Live mode (proposal, `/live`)

Live mode is the Gemini Live style of StudyLens: the student turns it on once, keeps filming the page and
talking, and hears the tutor answer when they stop speaking, with no button per question. Talking over the tutor
stops it. Push-to-talk with `POST /ask` stays as the fallback.

- **Route:** a WebSocket at `ws://LAPTOP_IP:8000/live?student_id=s1`. The app sends microphone audio
  (PCM 16-bit, 24 kHz, mono, base64) and about one JPEG frame per second. Messages are in `contracts/live.json`
  (a proposal for Adam's side to review).
- **Real mode:** `backend/live.py` bridges to the OpenAI Realtime API. The Harness tools (`check_work`,
  `give_hint`, `new_exercise`) are Realtime functions, so memory, mastery, the hint guard and the dashboard
  work as with `/ask`. While the student talks, the server forwards the camera to the session at about one frame
  per second (only frames that changed), and keeps only the last 3 frames in the conversation.
  Set `OPENAI_REALTIME_MODEL` and `OPENAI_REALTIME_VOICE` in `.env` (defaults `gpt-realtime-2.1-mini`, `marin`).
- **Tutor rules (Mouad, Dec 12):** the tutor speaks the student's language, gives up to 3 hints per exercise
  and then the solution, sorts each mistake with the error grid (inattention said briefly, method re-explained,
  habit linked to an earlier session: "same trap as yesterday"), and speaks first when it sees a new mistake
  after 4 s of quiet (at most every 15 s, never while someone talks). See `backend/harness/README.md`.
- **Clear photo when the camera can't read (Mouad, Dec 12 13:03):** live frames are often too poor. When the
  page can't be read, the tutor says so out loud and the server sends `photo_request`. The app sends one
  full-resolution `photo` (proposal in `contracts/live.json`); the tutor reads it for the next 45 s, answers the
  question that waited, and live mode carries on. In real mode the model can also ask by itself (`ask_for_photo`).
- **Browser test page:** open `http://localhost:8000/live/test` on the laptop running the server. It streams the
  webcam and mic to `/live`, plays the tutor's answer (the browser's voice in demo mode), and has a "send a sharp
  photo" button. Use it to rehearse the live demo without the app; headphones avoid the tutor hearing itself.
  Browsers allow the camera only on localhost or https, so a phone needs the app.
- **Teacher's course:** `POST /courses/upload` (text, a `.txt`/`.md` file or a photo; proposal in
  `contracts/courses.json`). In real mode `/live` adds the latest course to the tutor's instructions.
- **Demo mode:** with `USE_MOCKS=1` and no key, a loudness detector ends the turn and the answers come from the
  equation scenario in `fixtures/demo/scenario.json` (3(x − 4) + 2 = 5x − 6: an inattention slip, yesterday's
  habit, a method mistake, then correct work). Run `python scripts/seed_demo.py` first so yesterday's habit is in
  memory. It sends text only, and the app reads it aloud with the phone's voice.
- **When the real tutor fails** (no key, key refused, wrong model name, network down), the server sends an
  `error` and the same session carries on in demo mode (a second `ready` with `mocks: true`). The cause is
  logged on the server as a `live:` line.
- Not tried with a real key yet. The app's live screen is in PR #25, not compiled yet. Demo runbook: `DEMO.md`.

## Parent and teacher settings (`/settings`)

Parents and teachers set the tutor's rules for a student on `http://localhost:8000/settings`: hints before
the full solution (default 3), whether the full solution is given at all, allowed subjects and the
tutor's language. The Harness applies the hint rules on `/ask` and in live mode, and `/live` adds all
four to the tutor's instructions. The app never calls these endpoints, so a student can't change them;
set `SETTINGS_PIN` in `.env` to ask for a PIN too. Contract: `contracts/settings.json`.

## Tests

```
python -m unittest discover -s tests
```

`tests/test_e2e_http.py` starts a real uvicorn server with mocks and a fresh database and plays the whole demo.

## Demo scenario

The student works on f(x) = x² · sin(x) and writes f'(x) = 2x · cos(x) at step 2, forgetting the product rule.
The same mistake was seeded as "yesterday's".

1. Hint: the tutor points to step 2 and asks which rule applies to a product, without giving the answer.
2. Check: it names the mistake (product rule forgotten) and says it is the same slip as last time.
3. Exercise: Codex writes a new exercise aimed at that mistake; the expected answer is never sent to the student.
4. Three correct answers in a row mark derivatives as mastered, and the dashboard updates.

## Team rules

Read `CLAUDE.md` before working: branches and PRs into `main`, the other side reviews first,
`contracts/` changes only after announcing them, and a `NOTES.md` entry after each task.
