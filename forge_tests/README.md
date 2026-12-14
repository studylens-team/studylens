# Backend test harness

Run from `backend/`:

```bash
pytest
```

The suite is hermetic:

- `conftest.py` configures `DATABASE_URL` and `UPLOAD_DIR` before importing
  `app.main`, so the import-time `create_all` can only create
  `backend/tests/.tmp/studyforge-test.sqlite3`.
- `backend/studyforge.db` and `backend/uploads/` are never opened or modified;
  the session guard fails the run if their snapshot changes.
- Each test gets a fresh scratch database and upload directory.
- The default run forces an empty OpenAI key and a localhost provider URL,
  so it cannot reach OpenAI or read a real credential from `backend/.env`.
- `.tmp/` is ignored and removed after the session.

Optional runs:

```bash
pytest --run-live-provider   # only the explicitly opt-in live test
pytest --run-pending         # staged intended-contract tests
```

`pending` tests encode a policy that is still ambiguous (for example the exact
oversize-upload status or whether empty-source generation must be rejected
rather than returned as Demo Mode). They are skipped by default.
