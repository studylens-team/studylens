<p align="center">
  <img src="docs/assets/banner.svg" alt="StudyLens: the tutor that sees your work, talks it through, and remembers your mistakes" width="100%">
</p>

<p align="center"><a href="docs/README.fr.md">Version française</a></p>

# StudyLens

**A tutor that looks at your homework through smart glasses and helps you find the answer yourself.**

You work on paper, wearing Ray-Ban Meta glasses. When you're stuck, you ask out loud. StudyLens sees your page, hears your question and answers in your ear, but with a **hint, not the answer**. It remembers your mistakes, so your next exercises target exactly what went wrong.

Most AI homework apps just give the answer, and you learn nothing. StudyLens makes you do the thinking.

## 🎥 See it in action

### A real session with the glasses

https://github.com/user-attachments/assets/37ba77cb-8abd-4774-830c-b7f83a7de250

A student solves 3(x − 1) + 2 = 3 + 5x on paper. The tutor speaks in the glasses (in Darija, Moroccan Arabic) and points out each sign mistake without giving the answer. The screens are the real app in demo mode, timed to the filmed session. [Download (MP4, 32 MB, better quality)](docs/pitch/studylens-glasses-demo.mp4?raw=true).

> The video is a simulation to show the idea. In real life, only the person wearing the glasses hears the voice.

### The whole app in 1:45

https://github.com/user-attachments/assets/075280f1-8ae3-4905-9d1f-d409ed62cd3e

Every feature, recorded in the real app. No sound. [Download (MP4, 6 MB)](docs/assets/studylens-tour.mp4?raw=true).

### The phone app, connected to the glasses

https://github.com/user-attachments/assets/f1554ae6-8b91-4a3f-90b4-e85ec708f4e7

A **simulation** of the Android app while the glasses stream to it. The app that connects to real glasses is on the branch [`app-glasses-live`](https://github.com/studylens-team/studylens/tree/app-glasses-live), not yet on `main`. [Download (MP4, 9 MB)](docs/pitch/studylens-phone-app.mp4?raw=true).

## 🎬 How a session goes

<p align="center">
  <img src="docs/assets/session.svg" alt="1. The glasses read the sheet. 2. The student asks out loud. 3. The tutor gives a hint, not the answer. 4. The mistake is saved and Codex writes a new exercise on it." width="100%">
</p>

1. **The glasses look** at your sheet.
2. **You ask** out loud: "Where did I go wrong?"
3. **The tutor gives a hint.** Up to three hints, and the full solution only after that. The answer never slips out early.
4. **It remembers** the mistake. Next time, it reminds you, and it writes a new exercise aimed at that mistake.

## ✨ What else it does

- **No glasses? Use a webcam** or the phone camera instead.
- **A study space you talk to:** say "I have an algebra exam on December 20" and it plans your revision. Upload a course (PDF, photo or text) and get quizzes and timed mock exams.
- **Honest progress:** a skill counts as mastered only when you get it right on your own, not after seeing the solution.
- **Parents and teachers set the rules:** how many hints, whether to show the solution, which language.

<p align="center">
  <img src="docs/screenshots/dec17/02-glasses.png" alt="A glasses session in the web app: the page the glasses see, the tutor's replies, the mistakes found and the student's progress" width="100%">
</p>

## 🚀 Try it on your computer

It runs **without an AI key**, in demo mode. You need Python 3.

**Windows:** double-click `start.bat`. It installs everything and opens http://localhost:8000.

**macOS / Linux:**

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python scripts/seed_demo.py --recall
python -m uvicorn server:app --port 8000
```

Then open http://localhost:8000 in Chrome or Edge, and talk to the tutor with your microphone. Also try:

- http://localhost:8000/live/test: a glasses session, with your webcam in place of the glasses
- http://localhost:8000/dashboard/: what each student keeps getting wrong
- http://localhost:8000/settings: the parents' and teachers' rules

To use the real AI models, put an OpenAI key in `.env` and set `USE_MOCKS=0`.

## 🧩 The harness: the heart of StudyLens

StudyLens was built for a hackathon whose theme was **"Build your own harness"**.

**What is a harness?** An AI model on its own just answers what it is asked: ask it for the answer and it gives it. The **harness** is the code we wrote *around* the AI models. On every turn, our code decides what happens, calls the right tools, checks every reply and remembers the student. The models do the reading, listening and talking; the harness makes sure the tutor's rules are always kept.

**How it works, step by step.** Each time the student speaks:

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

1. **Read.** Turn the student's voice into text, read the page through the glasses, and find the part of the teacher's course that fits.
2. **Decide.** Choose what to do: give a hint, check the work, or write a new exercise. Our code makes this choice from the student's words (English, French or Darija), not the AI model.
3. **Use tools.** Call the right tool: vision to read the work, **SymPy** to check each maths step, **Codex** to write a new exercise.
4. **Guard.** Check every reply before the student hears it. If it gives the answer away, it is written again or replaced by a safe hint. The solution comes only after three hints (parents can change that number, or turn the solution off).
5. **Remember.** Save the mistake and its kind (a careless slip, a method problem, or a habit that keeps coming back). A skill counts as mastered only after three right answers in a row on your own.
6. **Show its work.** Log every decision and tool call, so parents, teachers and the team can see why the tutor did what it did.

**An example.** The student says "just tell me the answer". The harness sees that they want the answer, not help, and asks for a hint instead. If the AI model still writes "x = −2", the guard catches it before it is spoken and replaces it with a hint.

**Where it lives.** In [`backend/harness/`](backend/harness): [`flow.py`](backend/harness/flow.py) runs one turn, [`controller.py`](backend/harness/controller.py) decides, [`guard.py`](backend/harness/guard.py) blocks answers, [`memory.py`](backend/harness/memory.py) remembers the student. The glasses, the live conversation and the web chat all go through this same harness.

## 🛠️ How it's built

A Python server (FastAPI) holds everything: the harness, the study space and the student's memory (SQLite). A React web app and an Android app for the glasses talk to it. OpenAI models read the page, listen and speak.

Developers: all the parts, the harness file by file, the tests and the project's history are in **[How it works](docs/HOW_IT_WORKS.md)**.

## 👥 Team

Built in one weekend at the **Codex Hackathon in Berkane, Morocco** (December 12–13, 2026), by **Adam El Asri**, **Mouad Soughou**, **Abdeljalil Serrakhi**, **Abdelhamid Hour** and **Taha Moussahil**, with two AI coding agents. Their shared log is in [`NOTES.md`](NOTES.md).

**More:** [the pitch](docs/pitch/studylens-pitch.html) (15 slides; download the `docs/pitch/` folder and open it in a browser) · [the glasses tutor's routes and contracts](docs/GLASSES_README.md) · [the original idea](docs/IDEA.md)
