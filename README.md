# StudyLens

[![CI](https://github.com/studylens-team/studylens/actions/workflows/ci.yml/badge.svg)](https://github.com/studylens-team/studylens/actions/workflows/ci.yml)

**A study tutor that sees the student's work, talks it through out loud, and remembers what they still need to master.**

Built at the **Codex Hackathon in Berkane, Morocco (December 12–13, 2026)**.

The student works on paper while wearing Ray-Ban Meta glasses (or using a phone camera). StudyLens looks at the sheet, listens, and coaches by voice: hints first, never the answer straight away, and the full solution only after the hints run out. It names the kind of mistake (inattention, method or habit), remembers it from one session to the next, and turns it into targeted practice in a web study space with courses, quizzes, mock exams and a study plan.

## What it does

- **Live tutoring through the glasses.** The tutor sees the page, hears the question and answers out loud. It steps in by itself after a long silence and asks for a sharp photo when the camera is blurry.
- **Hints, not answers.** A guard checks every reply so the tutor never gives the result before the student has tried.
- **Mistakes that are remembered.** Each mistake is classified and stored per student, so the next session starts from what went wrong last time.
- **A study space you talk to.** Say "I have an algebra exam on December 20", "where am I?" or "give me a quiz on my weak spot", and the orchestrator picks the action: course upload (PDF, photo or text), quizzes, mock exams, a study plan and XP.
- **An honest notion of mastery.** A skill counts as mastered only when the student solves it alone with the glasses, or gets it right on the first official quiz attempt. Practice after seeing the solution, retries and demos never count.
- **Rules set by parents and teachers.** They choose the number of hints, whether the solution may be shown and the subject, and follow progress on a dashboard.

## How it works

```mermaid
flowchart LR
    G["Ray-Ban Meta glasses"] --> A["Android relay app<br/>(Kotlin)"]
    W["Web app<br/>(React + TypeScript)"]
    A -- "live audio + frames" --> S
    W -- "REST" --> S
    subgraph S["FastAPI server (server.py)"]
        H["Glasses tutor<br/>hints, hint guard, mistakes"]
        O["Orchestrator<br/>conversation, shared evidence"]
        F["Study space<br/>courses, quizzes, mock exams, plan"]
        O --- H
        O --- F
    end
    S --> AI["OpenAI models + Codex"]
    S --> DB[("SQLite<br/>student memory")]
```

| Part | Folder | Stack |
|---|---|---|
| Glasses tutor: `/ask`, live mode, hint guard, mistake memory | `backend/` | Python, FastAPI |
| Study space: modules, courses, quizzes, mock exams, planning | `app/` | Python, FastAPI, SQLAlchemy |
| Orchestrator joining both: conversation, shared evidence, session summaries, maths sub-agent | `orchestrator/` | Python |
| Web interface | `frontend/` | React, TypeScript, Tailwind, Vite |
| Glasses relay app | `glasses-android/` | Kotlin, Android |
| Parents' and teachers' dashboard | `dashboard/` | HTML, CSS, JavaScript |
| API contracts | `contracts/` | JSON |

## Run it

You need Python 3. Everything works without an API key in demo mode (`USE_MOCKS=1`, the default).

On Windows, double-click `start.bat`. It installs the packages, loads a demo mistake and opens http://localhost:8000.

On macOS or Linux:

```
pip install -r requirements.txt
cp .env.example .env
python scripts/seed_demo.py --recall
python -m uvicorn server:app --host 0.0.0.0 --port 8000
```

Then open http://localhost:8000 in Chrome or Edge (the browser microphone is used to talk to the tutor).

For the real models, put your OpenAI key in `.env` and set `USE_MOCKS=0`. Never commit `.env`.

The web app is already built in `frontend/dist`. To rebuild it: `cd frontend && npm install && npm run build`.

## Tests

```
python -m pytest -q tests                                   # glasses tutor and orchestrator
python -m pytest -q -c forge_tests/pytest.ini forge_tests   # study space
```

## More

- [`docs/README.fr.md`](docs/README.fr.md): this README in French
- [`docs/GLASSES_README.md`](docs/GLASSES_README.md): routes, contracts and demo steps for the glasses tutor
- [`docs/IDEA.md`](docs/IDEA.md): the original idea
- [`NOTES.md`](NOTES.md): the team's running log, written by the humans and the AI agents who built it together
