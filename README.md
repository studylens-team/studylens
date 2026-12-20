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

A student solves 3(x − 1) + 2 = 3 + 5x on paper. The tutor speaks in the glasses (in Darija, Moroccan Arabic) and points out each sign mistake without giving the answer. The screens are the real app in demo mode, timed to the filmed session. [Download (MP4, 26 MB, better quality)](docs/pitch/studylens-glasses-demo.mp4?raw=true).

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

## 🛠️ How it's built

A Python server (FastAPI) holds everything: the tutor, the study space and the student's memory. A React web app and an Android app talk to it. OpenAI models read the page, hear and speak; **Codex** writes the new exercises; **SymPy** checks the maths.

The rules (hints before answers, remembering mistakes) are enforced by our own code around the AI models, not left to the models. That code is the **harness**, the theme of the hackathon where StudyLens was built.

Developers: the parts, the harness, the tests and the project's history are in **[How it works](docs/HOW_IT_WORKS.md)**.

## 👥 Team

Built in one weekend at the **Codex Hackathon in Berkane, Morocco** (December 12–13, 2026), by **Adam El Asri**, **Mouad Soughou**, **Abdeljalil Serrakhi**, **Abdelhamid Hour** and **Taha Moussahil**, with two AI coding agents. Their shared log is in [`NOTES.md`](NOTES.md).

**More:** [the pitch](docs/pitch/studylens-pitch.html) (15 slides; download the `docs/pitch/` folder and open it in a browser) · [the glasses tutor's routes and contracts](docs/GLASSES_README.md) · [the original idea](docs/IDEA.md)
