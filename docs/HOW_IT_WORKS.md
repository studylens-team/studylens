# How StudyLens works

The technical side of StudyLens, for developers. New here? Start with the [README](../README.md). [Version française](HOW_IT_WORKS.fr.md).

## The parts

```mermaid
%%{init: {'theme':'base','themeVariables':{'primaryColor':'#0A2472','primaryTextColor':'#FFFFFF','primaryBorderColor':'#A6E1FA','lineColor':'#0E6BA8','secondaryColor':'#DCF1FD','tertiaryColor':'#EFF8FE','edgeLabelBackground':'#0E6BA8','clusterBkg':'#EFF8FE','clusterBorder':'#0E6BA8','fontFamily':'Inter, Segoe UI, sans-serif'}}}%%
flowchart LR
    G["👓 Ray-Ban Meta glasses"] --> A["📱 Android relay app<br/>Kotlin"]
    W["💻 Web app<br/>React + TypeScript"]
    A -- "live audio + frames" --> S
    W -- "REST" --> S
    subgraph S["FastAPI server · server.py"]
        H["Glasses tutor<br/>hints, hint guard, mistakes"]
        O["Orchestrator<br/>conversation, shared evidence"]
        F["Study space<br/>courses, quizzes, mock exams, plan"]
        O --- H
        O --- F
    end
    S --> AI["🤖 OpenAI models + Codex"]
    S --> DB[("SQLite<br/>student<br/>memory")]
```

| Part | Folder | Stack |
|---|---|---|
| Glasses tutor: `/ask`, live mode, hint guard, mistake memory | [`backend/`](../backend) | Python, FastAPI |
| Study space: modules, courses, quizzes, mock exams, planning | [`app/`](../app) | Python, FastAPI, SQLAlchemy |
| Orchestrator joining both: conversation, shared evidence, session summaries, maths sub-agent | [`orchestrator/`](../orchestrator) | Python |
| Web interface | [`frontend/`](../frontend) | React, TypeScript, Tailwind, Vite |
| Glasses relay app | [`glasses-android/`](../glasses-android) | Kotlin, Android |
| Parents' and teachers' dashboard | [`dashboard/`](../dashboard) | HTML, CSS, JavaScript |
| API contracts | [`contracts/`](../contracts) | JSON |

## The harness

The hackathon's theme was **build your own harness**, and every part of StudyLens serves it. The models (OpenAI vision, speech, Realtime and Codex) are the engines. The **harness** is our code around them: on every turn it decides what happens, calls the tools, enforces the tutor's rules and remembers the student, whatever the model would have said on its own.

```mermaid
%%{init: {'theme':'base','themeVariables':{'primaryColor':'#0A2472','primaryTextColor':'#FFFFFF','primaryBorderColor':'#A6E1FA','lineColor':'#0E6BA8','secondaryColor':'#DCF1FD','tertiaryColor':'#EFF8FE','edgeLabelBackground':'#0E6BA8','clusterBkg':'#EFF8FE','clusterBorder':'#0E6BA8','fontFamily':'Inter, Segoe UI, sans-serif'}}}%%
flowchart LR
    Q["🎙️ Question<br/>+ page"] --> R["1 · Read<br/>speech, page,<br/>teacher's course"]
    R --> D["2 · Decide<br/>hint, check<br/>or exercise"]
    D --> T["3 · Tools<br/>vision, Codex,<br/>SymPy"]
    T --> G["4 · Guard<br/>no answer<br/>given away"]
    G --> M["5 · Remember<br/>mistake kind,<br/>mastery"]
    M --> A["🔊 Reply"]
    D -.-> L["6 · Trace<br/>every call<br/>and decision"]
```

1. **Read**: hear the question, read the sheet, and pull the passages of the teacher's course that fit, so hints use the teacher's method.
2. **Decide**: hint, check or new exercise. Code chooses, from the student's words in English, French or Darija, not the model.
3. **Call the tools**: `check_work`, `write_hint`, `new_exercise` (Codex), plus SymPy to verify each algebra step.
4. **Guard**: up to three hints before the solution, and every hint and every spoken sentence is checked. One that states the answer is replaced.
5. **Remember**: each mistake gets a kind (inattention, method or habit) and is kept per student. A skill is mastered only after three right answers alone.
6. **Show its work**: every tool call, its timing and the decision go into a trace that the dashboard and the chat display.

**Where it lives.** The harness is [`backend/harness/`](../backend/harness):

| File | Role in the harness |
|---|---|
| [`flow.py`](../backend/harness/flow.py) | One turn from question to reply: modes, the hint ladder, the error grid, the fallback when a tool fails |
| [`controller.py`](../backend/harness/controller.py) | Chooses hint, check or exercise from what the student says |
| [`guard.py`](../backend/harness/guard.py) | Blocks a hint or a spoken sentence that gives the answer away |
| [`memory.py`](../backend/harness/memory.py) | Per-student memory in SQLite: mistakes, hints per exercise, mastery, parents' settings, traces |
| [`course.py`](../backend/harness/course.py), [`course_method.py`](../backend/harness/course_method.py) | The teacher's course and method, added to each hint |
| [`similar.py`](../backend/harness/similar.py) | Recognises the same mistake in other words, for "same trap as yesterday" |
| [`trace.py`](../backend/harness/trace.py) | Records each tool call and decision |
| [`wording.py`](../backend/harness/wording.py) | The tutor's sentences in English or French |

The tools it calls are in [`backend/tools/`](../backend/tools) (vision, speech, Codex, the SymPy step checker, and mocks for demo mode). All three ways in go through the same harness:

- **Glasses, one question** (`POST /ask`, [`backend/main.py`](../backend/main.py)) calls `flow.handle_ask`.
- **Glasses, live conversation** ([`backend/live.py`](../backend/live.py)): the Realtime model can only act through the harness's tools (`check_work`, `give_hint`, `new_exercise`, which call `flow.live_turn`), and the guard checks its speech as it streams.
- **Web chat** ([`orchestrator/talk.py`](../orchestrator/talk.py)): code routes each sentence, maths goes to `flow.live_turn` with the typed page, and every reply passes the guard.

## Features in detail

- **Sees your work.** Live tutoring through the glasses or a phone camera. The tutor reads the page, hears the question and answers out loud. If the photo is blurry, it asks for a sharper one.
- **Hints first.** Up to three hints before the solution. A guard checks every reply before it is spoken, so the result never slips out early.
- **Remembers mistakes.** Each slip is named (inattention, method or habit) and stored per student. The next session opens with what went wrong last time.
- **Practice by Codex.** Codex writes a fresh exercise aimed at the exact mistake. SymPy checks algebra steps, so the maths is verified, not guessed.
- **A study space you talk to.** Say it in English or French: “I have an algebra exam on December 20”, “how am I doing?”, “give me a QCM on my weak spot”. It answers in the tutor's language. Courses from PDF, photo or text, quizzes, mock exams, a study plan and XP.
- **Honest mastery.** A skill counts as mastered only when solved alone with the glasses or right on the first official quiz. Retries and demos never count. Parents and teachers set the rules.

## Use the real models

Put your OpenAI key in `.env` and set `USE_MOCKS=0`. Model names are set in `.env` too (see `.env.example`). Never commit `.env`.

## Rebuild the web app

The built app ships in `frontend/dist`. To rebuild it:

```bash
cd frontend && npm ci && npm run build
```

## Run the tests

```bash
python -m pytest -q tests                                   # glasses tutor and orchestrator
python -m pytest -q -c forge_tests/pytest.ini forge_tests   # study space
cd frontend && npm test                                     # web app
ruff check --select F,E741,B007 .                           # lint: unused imports, undefined names, unclear names
```

CI runs all four on every pull request, and fails if Python test coverage drops under 90% (96% today). Locally: `coverage run -m pytest -q tests && coverage run --append -m pytest -q -c forge_tests/pytest.ini forge_tests && coverage report`.

## From hackathon to here

| When | What happened |
|---|---|
| **Dec 12–13, 2026** | Built at the Codex Hackathon in Berkane: the glasses tutor and its Android relay app, then merged with the StudyForge study space into one platform. Pitched to the jury on December 13. |
| **Dec 14, 2026** | Polished after the event: the final version brought into this repo, CI on every pull request, a clean web build, code cleanup and this README. |
| **Dec 15, 2026** | Hardened: the study-space chat understands English phrasing and more date formats, refuses exam dates already past and oversized uploads, and answers in English or French, whichever the tutor speaks; course uploads and session summaries follow the same language. The whole web app, its settings page and the progress dashboard are in English. The step checker reads handwriting conventions (⇔, "donc", −, x², numbered steps, "x = 2 ou x = −2") and the answer guard no longer mistakes the exercise's own numbers for the student's answer. Auto mode hears Darija in Latin letters ("3awni", "wach s7i7a?"), and the guard catches more ways of asking for the answer ("solve it for me", "7elha liya") and of giving it ("you should get 4"). CI now lints the Python code too. Over 800 automated tests, at over 90% coverage, now cover the tutor, the orchestrator, the study space and the web app. |

Two AI coding agents worked alongside the team the whole time, one per side, reviewing each other's pull requests. Their running log is in [`NOTES.md`](../NOTES.md).
