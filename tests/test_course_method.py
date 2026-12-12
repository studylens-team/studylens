"""Vote item 7, the teacher's course: the student sends the course (photo, PDF or text) to
POST /courses/upload, the Harness pulls the teacher's method out of it (Codex in real mode, line
rules in demo mode), keeps it in SQLite, and a hint that fits cites it ("Comme dans ton cours :
..."), with a "course_method" step in the trace and "Méthode du cours utilisée" in the live caption.

Run: python -m unittest discover -s tests -v
"""

import os as _os

_os.environ.setdefault("TUTOR_LANGUAGE", "English")  # what tests/conftest.py does, for python -m unittest too

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ["USE_MOCKS"] = "1"

from fastapi.testclient import TestClient  # noqa: E402

from backend import live  # noqa: E402
from backend.harness import course_method, flow, memory  # noqa: E402
from backend.main import app  # noqa: E402
from backend.tools import codex, mocks_scenario  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
COURSE = """# Équations du premier degré
Méthode du prof pour résoudre une équation :
1. On développe chaque membre.
2. On passe les termes en x à gauche et les nombres à droite, en changeant leur signe.
3. On réduit, puis on divise par le coefficient de x.
4. On vérifie la solution dans l'équation de départ.
Exemple : 2x + 3 = 7.
"""


def pdf_with(text: str) -> bytes:
    """A tiny one-page PDF whose text pypdf can read (no extra library needed for the test)."""
    stream = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode("latin-1")
    objs = [b"<< /Type /Catalog /Pages 2 0 R >>",
            b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
            b"/Resources << /Font << /F1 5 0 R >> >> >>",
            b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    out, offsets = b"%PDF-1.4\n", []
    for i, body in enumerate(objs, 1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    out += b"".join(f"{o:010d} 00000 n \n".encode() for o in offsets)
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF".encode()
    return out


class TempDb(unittest.TestCase):
    def setUp(self):
        self._old_db = os.environ.get("DATABASE_PATH")
        os.environ["DATABASE_PATH"] = os.path.join(tempfile.mkdtemp(), "course.db")
        self.client = TestClient(app)

    def tearDown(self):
        if self._old_db is None:
            os.environ.pop("DATABASE_PATH", None)
        else:
            os.environ["DATABASE_PATH"] = self._old_db

    def upload_text(self, text=COURSE):
        r = self.client.post("/courses/upload", data={"student_id": "s1", "title": "Cours de Mme Alami"},
                             files={"file": ("cours.md", text.encode(), "text/markdown")})
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()


class ExtractTest(unittest.TestCase):
    def test_line_rules(self):
        lines = course_method.by_rules(COURSE)
        self.assertEqual(lines[0], "On développe chaque membre.")  # the heading isn't a step
        self.assertIn("On passe les termes en x à gauche et les nombres à droite, en changeant leur signe.", lines)
        self.assertNotIn("Exemple : 2x + 3 = 7.", lines)
        self.assertLessEqual(len(lines), course_method.MAX_LINES)

    def test_real_mode_asks_codex_and_falls_back(self):
        with mock.patch.object(codex, "extract_method", return_value=["Isoler x", "Vérifier"]):
            self.assertEqual(course_method.extract(COURSE, use_mocks=False), (["Isoler x", "Vérifier"], "codex"))
        with mock.patch.object(codex, "extract_method", side_effect=RuntimeError("no key")):
            lines, how = course_method.extract(COURSE, use_mocks=False)
        self.assertEqual(how, "rules")
        self.assertTrue(lines)

    def test_best_line_fits_the_mistake(self):
        lines = course_method.by_rules(COURSE)
        line = course_method.best_line(lines, "", "sign not changed when moving a term to the other side",
                                       "linear equations", "")
        self.assertIn("changeant leur signe", line)
        self.assertIsNone(course_method.best_line(lines, "loop", "python", ""))


class UploadTest(TempDb):
    def test_text_upload_returns_and_keeps_the_method(self):
        body = self.upload_text()
        self.assertIn("On développe chaque membre.", body["method"])
        self.assertEqual(memory.latest_course_method("s1"), body["method"])
        turn = memory.get_traces("s1", 1)[0]
        self.assertEqual((turn["route"], turn["mode"]), ("course", "upload"))
        self.assertEqual(turn["steps"][0]["tool"], "course_method")

    def test_pdf_upload(self):
        r = self.client.post("/courses/upload", data={"student_id": "s1", "title": "PDF"},
                             files={"file": ("cours.pdf", pdf_with("Methode : on isole x puis on verifie."),
                                             "application/pdf")})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertIn("on isole x", memory.latest_course("s1")["text"])
        self.assertTrue(r.json()["method"])

    def test_a_new_course_replaces_the_method(self):
        self.upload_text()
        self.upload_text("Juste du texte sans méthode.")
        self.assertEqual(memory.latest_course_method("s1"), [])


class HintCitesTest(TempDb):
    def test_live_hint_cites_the_course_and_shows_it(self):
        self.upload_text()
        result = flow.live_turn("hint", b"photo", "I'm stuck", "s1", "live-c", True, tools=mocks_scenario)
        self.assertIn("As in your course: ", result["reply_text"])
        self.assertIn(result["course_method"], result["reply_text"])
        self.assertIn("changeant leur signe", result["course_method"])  # the step the hint is about
        steps = [s["tool"] for s in memory.get_traces("s1", 1)[0]["steps"]]
        self.assertIn("course_method", steps)
        msg = live.detected_message("give_hint", result, settings={"max_hints": 3, "language": "French"})
        self.assertEqual(msg["course_method"], result["course_method"])
        self.assertIn("Méthode du cours utilisée", msg["caption"])

    def test_no_course_no_citation(self):
        result = flow.live_turn("hint", b"photo", "I'm stuck", "s1", "live-c", True, tools=mocks_scenario)
        self.assertNotIn("course_method", result)
        self.assertNotIn("As in your course", result["reply_text"])

    def test_realtime_instructions_carry_the_method(self):
        body = self.upload_text()
        text = live.instructions("cours", None, None, body["method"])
        self.assertIn("comme dans ton cours", text)
        self.assertIn("- On développe chaque membre.", text)

    def test_page_has_the_upload_button(self):
        page = (ROOT / "backend" / "static" / "live_test.html").read_text(encoding="utf-8")
        self.assertIn('fetch("/courses/upload"', page)
        self.assertIn('accept="image/*,application/pdf', page)
        self.assertIn("course_method:", (ROOT / "dashboard" / "app.js").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
