"""POST /ask on the skeleton, with mocks. Run: python -m unittest discover -s tests -v"""

import os as _os

_os.environ.setdefault("TUTOR_LANGUAGE", "English")  # what tests/conftest.py does, for python -m unittest too

import json
import os
import unittest
from pathlib import Path

import tempfile

os.environ["USE_MOCKS"] = "1"
os.environ["DATABASE_PATH"] = os.path.join(tempfile.mkdtemp(), "test.db")

from fastapi.testclient import TestClient  # noqa: E402

from backend.main import app  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CONTRACT = ROOT / "contracts" / "ask.json"
REQUIRED = json.loads(CONTRACT.read_text(encoding="utf-8"))["response"]["required"]


def post(mode):
    client = TestClient(app)
    return client.post(
        "/ask",
        files={"photo": ("page.jpg", b"fake-jpeg", "image/jpeg"),
               "audio": ("q.m4a", b"fake-audio", "audio/m4a")},
        data={"student_id": "s1", "session_id": "abc", "mode": mode},
    )


class AskRouteTest(unittest.TestCase):
    def test_each_mode_returns_200_with_required_fields(self):
        for mode in ("hint", "check", "exercise", "unclear"):
            with self.subTest(mode=mode):
                r = post(mode)
                self.assertEqual(r.status_code, 200)
                body = r.json()
                for key in REQUIRED:
                    self.assertIn(key, body)
                self.assertIsInstance(body["reply_text"], str)
                self.assertIsInstance(body["memory_updated"], bool)
                self.assertNotIn("error", body)

    def test_mode_ignores_case_and_spaces(self):
        # "Auto" and " auto " are still auto: the reply carries the mode the Harness chose.
        for mode in ("Auto", " auto ", "AUTO"):
            with self.subTest(mode=mode):
                body = post(mode).json()
                self.assertIn(body.get("mode"), ("hint", "check", "exercise"))
        self.assertNotIn("mode", post("Hint").json())

    def test_audio_rejects_paths_outside_the_audio_folder(self):
        client = TestClient(app)
        for name in ("..%2F.env", "..%2F..%2Fetc%2Fpasswd", "x.txt", ".env"):
            with self.subTest(name=name):
                self.assertEqual(client.get(f"/audio/{name}").status_code, 404)

    @unittest.skipUnless((ROOT / "fixtures" / "demo" / "tts.mp3").is_file(), "needs the fixtures from setup/mock-fixtures")
    def test_audio_serves_mock_reply(self):
        r = TestClient(app).get("/audio/abc-mock.mp3")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.headers["content-type"], "audio/mpeg")

    def test_cors_allows_dashboard_origin(self):
        r = TestClient(app).get("/health", headers={"Origin": "http://192.168.1.20:5500"})
        self.assertEqual(r.headers.get("access-control-allow-origin"), "*")

    def test_health(self):
        self.assertEqual(TestClient(app).get("/health").json(), {"ok": True, "mocks": True})


class AskUploadLimitTest(unittest.TestCase):
    def test_oversized_upload_gets_the_spoken_fallback_without_calling_the_tools(self):
        from unittest import mock

        import backend.main as main

        client = TestClient(app)
        for field in ("photo", "audio"):
            with self.subTest(field=field), mock.patch.object(main, "ASK_MAX_BYTES", 10), \
                    mock.patch.object(main, "handle_ask") as handle:
                files = {"photo": ("page.jpg", b"fake-jpeg", "image/jpeg"),
                         "audio": ("q.m4a", b"fake-audio", "audio/m4a")}
                name, _data, kind = files[field]
                files[field] = (name, b"x" * 11, kind)
                r = client.post("/ask", files=files, data={"student_id": "s1", "session_id": "abc", "mode": "hint"})
                self.assertEqual(r.status_code, 200)
                body = r.json()
                self.assertEqual(body["error"], "file_too_large")
                for key in REQUIRED:
                    self.assertIn(key, body)
                self.assertTrue(body["reply_text"])
                handle.assert_not_called()

    def test_files_at_the_limit_still_go_through(self):
        from unittest import mock

        import backend.main as main

        with mock.patch.object(main, "ASK_MAX_BYTES", len(b"fake-audio")):
            r = post("hint")
        self.assertEqual(r.status_code, 200)
        self.assertNotIn("error", r.json())


if __name__ == "__main__":
    unittest.main()
