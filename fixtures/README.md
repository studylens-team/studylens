# fixtures/

Shared mock data for the demo, used by both the Harness and the Tools side when `USE_MOCKS=1`.
Everything here is fake sample output: no real API calls, no keys, no real student data.

Demo story (derivatives): the student works on `f(x) = x^2 * sin(x)`, writes `f'(x) = 2x * cos(x)`
(product rule forgotten), asks for help, gets a hint, the mistake is caught and linked to yesterday's,
memory updates, and a new targeted exercise comes.

| File | Used by | What it stands for |
|---|---|---|
| `demo/stt.json` | Tools (STT mock) | transcript of the student's spoken question |
| `demo/vision.json` | Tools (vision mock) | text read from the photo of the handwritten work |
| `demo/codex_check.json` | Tools (Codex mock), `mode=check` | structured mistake detection |
| `demo/codex_exercise.json` | Tools (Codex mock), `mode=exercise` | new targeted exercise |
| `demo/hint.json` | Tools (chat mock), `mode=hint` | short spoken hint, no final answer |
| `demo/tts.mp3` | Tools (TTS mock) | 1 s of silence standing in for the spoken reply |
| `demo/memory_seed.json` | Harness | "yesterday's" record pre-loaded before the demo |
| `demo/ask_response_hint.json` | Harness, app, tests | full `/ask` reply for `mode=hint` |
| `demo/ask_response_check.json` | Harness, app, tests | full `/ask` reply for `mode=check` |
| `demo/inputs/` | app, Harness | where the real sample photo and audio go (see its README) |

The shapes of the tool outputs are a proposal to confirm at 9:00. The two `ask_response_*.json`
files follow `contracts/ask.json` (note: `detected.step` is a string there).
