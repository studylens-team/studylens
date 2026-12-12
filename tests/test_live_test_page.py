"""The browser test page for live mode (/live/test): served, and in step with contracts/live.json.

Run: python -m unittest discover -s tests -v
"""

import os as _os

_os.environ.setdefault("TUTOR_LANGUAGE", "English")  # what tests/conftest.py does, for python -m unittest too

import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

os.environ["USE_MOCKS"] = "1"

from fastapi.testclient import TestClient  # noqa: E402

from backend.main import LIVE_TEST_PAGE, app  # noqa: E402

CONTRACT = json.loads((Path(__file__).resolve().parent.parent / "contracts" / "live.json").read_text(encoding="utf-8"))


def script() -> str:
    return re.search(r"<script>(.*)</script>", LIVE_TEST_PAGE.read_text(encoding="utf-8"), re.S).group(1)


class LiveTestPageTest(unittest.TestCase):
    def test_the_page_is_served(self):
        r = TestClient(app).get("/live/test")
        self.assertEqual(r.status_code, 200)
        self.assertIn("text/html", r.headers["content-type"])
        self.assertIn("Envoyer une photo nette", r.text)
        self.assertIn("/live?student_id=", r.text)

    def test_it_sends_only_what_the_contract_lists(self):
        sent = set(re.findall(r'send\(\{ type: "(\w+)"', script()))
        self.assertEqual(sent, set(CONTRACT["client_to_server"]))

    def test_it_handles_every_message_the_server_sends(self):
        handled = set(re.findall(r'case "(\w+)":', script()))
        self.assertEqual(handled, set(CONTRACT["server_to_client"]))

    def test_the_script_parses(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("node not installed")
        with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
            f.write(script())
        try:
            done = subprocess.run([node, "--check", f.name], capture_output=True, text=True)
        finally:
            os.unlink(f.name)
        self.assertEqual(done.returncode, 0, done.stderr)


if __name__ == "__main__":
    unittest.main()
