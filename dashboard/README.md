# dashboard/

Plain HTML + JS page that shows a student's weak spots: per concept, the mistake types and counts, when it was last seen, and whether it's mastered. Weak spots come first. It refreshes every 5 seconds, so it updates live during the demo.

## Run
Easiest: start the backend (`python scripts/start_demo.py`) and open `http://localhost:8000/dashboard/`.
The backend serves this folder and the page calls that same server. It also shows the error grid
(`GET /student/{id}/errors`) and the tutor rules parents and teachers set (`GET /settings/{id}`).

Or on its own, from the repo root: `python -m http.server 8080`, then open
`http://localhost:8080/dashboard/?api=http://LAPTOP_IP:8000&student=s1`

- Without `?api=`, or when the backend can't be reached, it shows `sample-memory.json` and says so in a banner.
- The backend has to allow CORS from the dashboard's origin (FastAPI `CORSMiddleware`).

## Data it expects from `GET /student/{id}/memory`
A proposal, not in `contracts/` yet (to be agreed in the Slack DM first):

```json
{ "student_id": "demo",
  "records": [ { "concept": "product rule", "mistake_type": "product rule forgotten",
                 "count": 3, "last_seen": "2026-01-15T10:42:00Z", "mastered": false } ] }
```
A concept shows as mastered only when every record for it is mastered.
