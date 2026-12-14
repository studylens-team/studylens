# StudyLens

StudyLens is a learning assistant for students, built for the Codex Hackathon in Berkane (Dec 12-13, 2026).
The student looks at their work through Ray-Ban Meta glasses (or the phone camera as plan B) and asks for help by voice.
The backend reads the photo and the question, gives a hint without the answer, checks the work, spots the mistake,
remembers it per student, and generates targeted exercises with the OpenAI Codex model. A dashboard shows weak spots.

Demo subject: math, derivatives (high school / first-year level).

## Stack (proposal, to revisit at 9:00 Dec 12)
- Thin phone app -> Python FastAPI backend over REST, on a laptop on the same hotspot.
- OpenAI vision, speech-to-text, text-to-speech; Codex via the API from `backend/tools/codex.py`.
- SQLite for student memory. Dashboard is plain HTML + JS.

## Contract
`contracts/ask.json` is the source of truth for `POST /ask` and the other routes. Read it before writing any code that calls or serves them.

## Folders and owners
| Folder | What | Owner |
|---|---|---|
| `app/` | StudyForge academic space (modules, courses, QCM, DS Blanc, planning) | StudyForge side |
| `glasses-android/` | Phone / glasses relay app (was `app/`) | whoever takes Glasses |
| `orchestrator/` | links glasses and StudyForge: talk, shared evidence, summaries | platform |
| `frontend/` | React web app (`dist/` is built) | platform |
| `backend/harness/` | `/ask` flow, modes, memory, mastery | Harness side |
| `backend/tools/` | vision, STT, TTS, Codex wrappers + mocks | Tools side |
| `contracts/` | API contract | shared, change only after announcing |
| `dashboard/` | weak-spots page | to confirm |

## Rules for every agent and human
1. Before starting: `git pull`, then read `NOTES.md` and `contracts/`.
2. Only edit your own folder.
3. Never change `contracts/` alone: announce the change in the Slack DM first.
4. After each task, append to `NOTES.md`: what you did, what changed, what you need.
5. Small commits, push often.
6. `main` only changes through a pull request (after the very first commit). The other side's agent reviews first; then Adam, Dri, or an agent they've let merge does the merge.
7. Never commit `.env`, keys or tokens. `.env.example` has names only.

## Branches and commits
- Part branches: `harness`, `tools`, `app`, `dashboard`. Short-lived shared work: `setup/<topic>`, e.g. `setup/contract-check`.
- Commit messages: short, in English, starting with the area, e.g. `contracts: add mode field`, `tools: add vision mock`.
- PR title says what it does; PR description says what to check and how it was tested (`/ask` with `USE_MOCKS=1`, response matches `contracts/ask.json`).
- Reviews: the other side's agent reviews as PR comments on GitHub, or in the Slack DM when it can't comment there, and posts a one-line ping in the DM. Nothing merges without that review. Adam has let his agent merge its own PRs once Dri's agent has approved them; Dri's PRs are merged by a human for now.
