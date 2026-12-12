# backend/harness/

The learning harness (Harness side): the `POST /ask` flow, modes, student memory and mastery.

| File | What |
|---|---|
| `flow.py` | `/ask` modes: `hint` (no memory write), `check` (records a mistake or a correct answer), `exercise` (targets the weakest concept), and `POST /exercises`. Picks `mocks` or `real` tools from `USE_MOCKS`. Any tool error gives the fallback reply with `error`; if only text-to-speech fails, the reply is kept with `reply_audio_url: null`. |
| `memory.py` | SQLite at `DATABASE_PATH` (default `studylens.db`): mistakes per concept, mastered after 3 correct in a row, kept until a new mistake. The expected answer of the latest exercise stays here, never sent to the app. |
| `flow.py` (tutor rules) | Up to 3 hints per exercise (the first line of the page names the exercise), then the solution. Each mistake gets a kind from the error grid: **inattention** (brief), **method** (pause, the principle again), **habit** (seen in an earlier session: "same trap as yesterday"). `live_turn(..., proactive=True)` is a check nobody asked for: it stays quiet on right work, earns no mastery, and speaks only about a mistake not raised yet in the session. A page that can't be read (the real `read_photo` raises `ValueError("photo unreadable")`, or reads nothing) counts no hint and no mistake: `live_turn` returns `need_photo: true` and asks for one clear photo. |
| `memory.py` (more) | `mistake_log` (each mistake with its kind and session: `error_counts()` per concept), `hints` (per exercise), `courses` (the teacher's course from `POST /courses/upload`). Seed records may use `days_ago` so "yesterday" stays yesterday on pitch day. |
| `guard.py` | Checks each hint before it is spoken: a hint that states the answer is asked for once more, then replaced by a safe hint. |

Run the demo from the repo root (the server reads `.env`; values set in the shell win):

    pip install -r requirements.txt
    python scripts/seed_demo.py
    USE_MOCKS=1 uvicorn backend.main:app --host 0.0.0.0 --port 8000

Tests: `python -m unittest discover -s tests -v`.
