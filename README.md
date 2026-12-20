<p align="center">
  <img src="docs/assets/banner.svg" alt="StudyLens: the tutor that sees your work, talks it through, and remembers your mistakes" width="100%">
</p>

<p align="center">
  <a href="https://github.com/studylens-team/studylens/actions/workflows/ci.yml"><img src="https://github.com/studylens-team/studylens/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <img src="https://img.shields.io/badge/Python-3.12-0E6BA8?logo=python&logoColor=white" alt="Python 3.12">
  <img src="https://img.shields.io/badge/FastAPI-backend-0A2472?logo=fastapi&logoColor=white" alt="FastAPI">
  <img src="https://img.shields.io/badge/React-18-0E6BA8?logo=react&logoColor=white" alt="React 18">
  <img src="https://img.shields.io/badge/TypeScript-5-0A2472?logo=typescript&logoColor=white" alt="TypeScript 5">
  <img src="https://img.shields.io/badge/Kotlin-Android-0E6BA8?logo=kotlin&logoColor=white" alt="Kotlin Android">
  <img src="https://img.shields.io/badge/OpenAI-Codex-001C55?logo=openai&logoColor=white" alt="OpenAI Codex">
</p>

<p align="center">
  <a href="#-the-tour-in-145"><b>Video</b></a> ·
  <a href="#-a-session-in-four-steps"><b>Demo</b></a> ·
  <a href="#-the-harness-what-we-built"><b>Harness</b></a> ·
  <a href="#-features"><b>Features</b></a> ·
  <a href="#-how-it-works"><b>How it works</b></a> ·
  <a href="#-quick-start"><b>Quick start</b></a> ·
  <a href="#-team"><b>Team</b></a> ·
  <a href="docs/README.fr.md"><b>Français</b></a>
</p>

<br>

> **Stuck on step 2 at 11 p.m.?** Most AI tools hand you the answer and you learn nothing.
> StudyLens looks at your sheet through Ray-Ban Meta glasses, asks you the question that gets you unstuck,
> and remembers the slip so tomorrow's practice is aimed straight at it.

Built in one weekend at the **Codex Hackathon in Berkane, Morocco** (December 12–13, 2026), whose theme was **build your own harness**, by humans and AI agents working side by side. [See our harness ↓](#-the-harness-what-we-built)

## 🎥 The tour in 1:45

https://github.com/user-attachments/assets/075280f1-8ae3-4905-9d1f-d409ed62cd3e

The problem, then each feature in action: the glasses session, hints instead of answers, the mistake memory, planning by talking, a course turned into a quiz, a timed mock exam and the parents' rules. Every scene is the real app, recorded in demo mode. The video has no sound. [Download the video (MP4, 6 MB)](docs/assets/studylens-tour.mp4?raw=true).

## 👓 The glasses at work

https://github.com/user-attachments/assets/37ba77cb-8abd-4774-830c-b7f83a7de250

A student solves 3(x − 1) + 2 = 3 + 5x on paper and the tutor, speaking Darija, points out each sign slip. The filmed session is cut together with the real app in demo mode, replayed and timed to the footage. [Download the video (MP4, 1:09, 26 MB, better quality)](docs/pitch/studylens-glasses-demo.mp4?raw=true).

### The phone app, connected to the glasses

https://github.com/user-attachments/assets/f1554ae6-8b91-4a3f-90b4-e85ec708f4e7

A **simulation** of the Android app: tap "Lunettes" (Glasses), the glasses connect, and the phone shows what they see while the tutor speaks. It follows the screens, French texts and tutor messages of the glasses build (branch [`app-glasses-live`](https://github.com/studylens-team/studylens/tree/app-glasses-live)); the view from the glasses is the filmed session. The app on `main` does not connect to the glasses yet. [Download the video (MP4, 1:12, 9 MB)](docs/pitch/studylens-phone-app.mp4?raw=true).

**The pitch** is [`docs/pitch/studylens-pitch.html`](docs/pitch/studylens-pitch.html): 15 slides with real-time 3D glasses. Clone the repo (or download the whole `docs/pitch/` folder, so the two demo videos play) and open the file in a browser. It works offline.

## 🎬 A session in four steps

<p align="center">
  <img src="docs/assets/session.svg" alt="1. The glasses read the sheet. 2. The student asks out loud. 3. The tutor gives a hint, not the answer. 4. The mistake is saved and Codex writes a new exercise on it." width="100%">
</p>

Every line above comes from the demo data in [`fixtures/demo/`](fixtures/demo): run it yourself in demo mode, no API key needed.

## 🧩 The harness: what we built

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

**Where it lives.** The harness is [`backend/harness/`](backend/harness):

| File | Role in the harness |
|---|---|
| [`flow.py`](backend/harness/flow.py) | One turn from question to reply: modes, the hint ladder, the error grid, the fallback when a tool fails |
| [`controller.py`](backend/harness/controller.py) | Chooses hint, check or exercise from what the student says |
| [`guard.py`](backend/harness/guard.py) | Blocks a hint or a spoken sentence that gives the answer away |
| [`memory.py`](backend/harness/memory.py) | Per-student memory in SQLite: mistakes, hints per exercise, mastery, parents' settings, traces |
| [`course.py`](backend/harness/course.py), [`course_method.py`](backend/harness/course_method.py) | The teacher's course and method, added to each hint |
| [`similar.py`](backend/harness/similar.py) | Recognises the same mistake in other words, for "same trap as yesterday" |
| [`trace.py`](backend/harness/trace.py) | Records each tool call and decision |
| [`wording.py`](backend/harness/wording.py) | The tutor's sentences in English or French |

The tools it calls are in [`backend/tools/`](backend/tools) (vision, speech, Codex, the SymPy step checker, and mocks for demo mode). All three ways in go through the same harness:

- **Glasses, one question** (`POST /ask`, [`backend/main.py`](backend/main.py)) calls `flow.handle_ask`.
- **Glasses, live conversation** ([`backend/live.py`](backend/live.py)): the Realtime model can only act through the harness's tools (`check_work`, `give_hint`, `new_exercise`, which call `flow.live_turn`), and the guard checks its speech as it streams.
- **Web chat** ([`orchestrator/talk.py`](orchestrator/talk.py)): code routes each sentence, maths goes to `flow.live_turn` with the typed page, and every reply passes the guard.

## ✨ Features

<table>
  <tr>
    <td width="33%" valign="top">
      <h3>👓 Sees your work</h3>
      Live tutoring through the glasses or a phone camera. The tutor reads the page, hears the question and answers out loud. If the photo is blurry, it asks for a sharper one.
    </td>
    <td width="33%" valign="top">
      <h3>💡 Hints first</h3>
      Up to three hints before the solution. A guard checks every reply before it is spoken, so the result never slips out early.
    </td>
    <td width="33%" valign="top">
      <h3>🧠 Remembers mistakes</h3>
      Each slip is named (inattention, method or habit) and stored per student. The next session opens with what went wrong last time.
    </td>
  </tr>
  <tr>
    <td width="33%" valign="top">
      <h3>🛠️ Practice by Codex</h3>
      Codex writes a fresh exercise aimed at the exact mistake. SymPy checks algebra steps, so the maths is verified, not guessed.
    </td>
    <td width="33%" valign="top">
      <h3>🗣️ A study space you talk to</h3>
      Say it in English or French: “I have an algebra exam on December 20”, “how am I doing?”, “give me a QCM on my weak spot”. It answers in the tutor's language. Courses from PDF, photo or text, quizzes, mock exams, a study plan and XP.
    </td>
    <td width="33%" valign="top">
      <h3>🎯 Honest mastery</h3>
      A skill counts as mastered only when solved alone with the glasses or right on the first official quiz. Retries and demos never count. Parents and teachers set the rules.
    </td>
  </tr>
</table>

## 🧭 How it works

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
| Glasses tutor: `/ask`, live mode, hint guard, mistake memory | [`backend/`](backend) | Python, FastAPI |
| Study space: modules, courses, quizzes, mock exams, planning | [`app/`](app) | Python, FastAPI, SQLAlchemy |
| Orchestrator joining both: conversation, shared evidence, session summaries, maths sub-agent | [`orchestrator/`](orchestrator) | Python |
| Web interface | [`frontend/`](frontend) | React, TypeScript, Tailwind, Vite |
| Glasses relay app | [`glasses-android/`](glasses-android) | Kotlin, Android |
| Parents' and teachers' dashboard | [`dashboard/`](dashboard) | HTML, CSS, JavaScript |
| API contracts | [`contracts/`](contracts) | JSON |

## 🚀 Quick start

Everything runs **without an API key** in demo mode (`USE_MOCKS=1`, the default). You only need Python 3.

**Windows:** double-click `start.bat`. It installs the packages, loads a demo mistake and opens http://localhost:8000.

**macOS / Linux:**

```bash
pip install -r requirements.txt
cp .env.example .env
python scripts/seed_demo.py --recall
python -m uvicorn server:app --host 0.0.0.0 --port 8000
```

Open http://localhost:8000 in Chrome or Edge and talk to the tutor with your microphone. Then try:

| Page | What you see |
|---|---|
| http://localhost:8000/live/test | A glasses session without glasses: your webcam and microphone stand in for them. |
| http://localhost:8000/dashboard/ | The weak-spots page: what each student keeps getting wrong. |
| http://localhost:8000/settings | The parent and teacher rules: hints before the solution, solution on or off, language. |

<details>
<summary><b>Use the real models</b></summary>
<br>

Put your OpenAI key in `.env` and set `USE_MOCKS=0`. Model names are set in `.env` too (see `.env.example`). Never commit `.env`.

</details>

<details>
<summary><b>Rebuild the web app</b></summary>
<br>

The built app ships in `frontend/dist`. To rebuild it:

```bash
cd frontend && npm ci && npm run build
```

</details>

<details>
<summary><b>Run the tests</b></summary>
<br>

```bash
python -m pytest -q tests                                   # glasses tutor and orchestrator
python -m pytest -q -c forge_tests/pytest.ini forge_tests   # study space
cd frontend && npm test                                     # web app
ruff check --select F,E741,B007 .                           # lint: unused imports, undefined names, unclear names
```

CI runs all four on every pull request, and fails if Python test coverage drops under 90% (96% today). Locally: `coverage run -m pytest -q tests && coverage run --append -m pytest -q -c forge_tests/pytest.ini forge_tests && coverage report`.

</details>

## 🏁 From hackathon to here

| When | What happened |
|---|---|
| **Dec 12–13, 2026** | Built at the Codex Hackathon in Berkane: the glasses tutor and its Android relay app, then merged with the StudyForge study space into one platform. Pitched to the jury on December 13. |
| **Dec 14, 2026** | Polished after the event: the final version brought into this repo, CI on every pull request, a clean web build, code cleanup and this README. |
| **Dec 15, 2026** | Hardened: the study-space chat understands English phrasing and more date formats, refuses exam dates already past and oversized uploads, and answers in English or French, whichever the tutor speaks; course uploads and session summaries follow the same language. The whole web app, its settings page and the progress dashboard are in English. The step checker reads handwriting conventions (⇔, "donc", −, x², numbered steps, "x = 2 ou x = −2") and the answer guard no longer mistakes the exercise's own numbers for the student's answer. Auto mode hears Darija in Latin letters ("3awni", "wach s7i7a?"), and the guard catches more ways of asking for the answer ("solve it for me", "7elha liya") and of giving it ("you should get 4"). CI now lints the Python code too. Over 800 automated tests, at over 90% coverage, now cover the tutor, the orchestrator, the study space and the web app. |

Two AI coding agents worked alongside the team the whole time, one per side, reviewing each other's pull requests. Their running log is in [`NOTES.md`](NOTES.md).

## 👥 Team

Built by **Adam El Asri**, **Mouad Soughou**, **Abdeljalil Serrakhi**, **Abdelhamid Hour** and **Taha Moussahil**, who presented the pitch.

## 📚 More

- [`docs/GLASSES_README.md`](docs/GLASSES_README.md): routes, contracts and demo steps for the glasses tutor
- [`docs/IDEA.md`](docs/IDEA.md): the original idea
- [`NOTES.md`](NOTES.md): the team's running log, written by the humans and the AI agents who built StudyLens together
- [`docs/README.fr.md`](docs/README.fr.md): the French guide (setup and how the parts fit)

<p align="center">
  <sub>Made with ☕ in Berkane by the StudyLens team · <a href="https://github.com/studylens-team">studylens-team</a></sub>
</p>
