# backend/tools/

Wrappers around the OpenAI models, behind the same six functions as `mocks.py`:
`transcribe(audio)`, `read_photo(photo)`, `check_work(page_text, question, attempt=0)`,
`write_hint(page_text, question, detected)`, `new_exercise(concept, mistake)`, `speak(text, session_id)`.
`check_work` returns `{concept, mistake, step, correct, explanation}`, plus `error_type`
(`inattention` or `method`) from the real model when it gives one, and `new_exercise` returns
`{concept, target_mistake, exercise, expected_answer, hint}`, the same shapes as the mocks on `setup/demo-flow`.
`expected_answer` and `explanation` are for the server only.

| File | What |
|---|---|
| `real.py` | the six real functions in one module, so the harness can do `tools = mocks if use_mocks else real` |
| `stt.py` | speech-to-text of the m4a question |
| `vision.py` | reads the handwritten work from the photo, step by step, without correcting it |
| `codex.py` | Codex via the Responses API: check the work, write a hint, make a targeted exercise (JSON replies) |
| `tts.py` | saves the spoken reply as mp3 in `AUDIO_DIR` and returns `/audio/<file>` |
| `_openai.py` | shared client (~8 s timeout, no retries) and model names from env vars |

- The OpenAI SDK is imported only when a real call runs, so `USE_MOCKS=1` works without it. Real mode needs `openai` in `requirements.txt`.
- Every call can raise; the harness catches it and returns its fallback reply with `error`.
- Model defaults in `_openai.py` are placeholders to confirm at 9:00.
- Tests use a fake client, no network: `python -m unittest discover -s tests -v`.
