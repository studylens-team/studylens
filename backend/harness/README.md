# backend/harness/

The learning harness (Harness side): the `POST /ask` flow, modes, student memory and mastery.

| File | What |
|---|---|
| `flow.py` | `/ask` modes: `hint` (no memory write), `check` (records a mistake or a correct answer), `exercise` (targets the weakest concept), and `POST /exercises`. Picks `mocks` or `real` tools from `USE_MOCKS`. Any tool error gives the fallback reply with `error`; if only text-to-speech fails, the reply is kept with `reply_audio_url: null`. |
| `memory.py` | SQLite at `DATABASE_PATH` (default `studylens.db`): mistakes per concept, mastered after 3 correct in a row, kept until a new mistake. The expected answer of the latest exercise stays here, never sent to the app. |
| `guard.py` | Checks each hint before it is spoken: a hint that states the answer is asked for once more, then replaced by a safe hint. |

Run the demo from the repo root (the server reads `.env`; values set in the shell win):

    pip install -r requirements.txt
    python scripts/seed_demo.py
    USE_MOCKS=1 uvicorn backend.main:app --host 0.0.0.0 --port 8000

Tests: `python -m unittest discover -s tests -v`.
