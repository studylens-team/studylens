"""POST /ask on the skeleton, with mocks. Run: python -m unittest discover -s tests -v"""

import json
import os
import unittest
from pathlib import Path

os.environ["USE_MOCKS"] = "1"

from fastapi.testclient import TestClient  # noqa: E402

from backend.main import app  # noqa: E402

CONTRACT = Path(__file__).resolve().parent.parent / "contracts" / "ask.json"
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

    def test_health(self):
        self.assertEqual(TestClient(app).get("/health").json(), {"ok": True, "mocks": True})


if __name__ == "__main__":
    unittest.main()
