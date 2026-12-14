"""The five small fixes from the global check of main (tools, dashboard, app README, wrapper).

Run from the repo root: python -m unittest discover -s tests -v
"""

import os as _os

_os.environ.setdefault("TUTOR_LANGUAGE", "English")  # what tests/conftest.py does, for python -m unittest too

import importlib
import os
import re
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest import mock

from backend.tools import _openai, codex, real

ROOT = Path(__file__).resolve().parent.parent


def fake_client(codex_reply="{}", vision_reply=""):
    return NS(
        responses=NS(create=lambda **kw: NS(output_text=codex_reply)),
        chat=NS(completions=NS(create=lambda **kw: NS(choices=[NS(message=NS(content=vision_reply))]))),
    )


class CodexNullTextTest(unittest.TestCase):
    def use(self, client):
        patcher = mock.patch.object(_openai, "get_client", return_value=client)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_null_exercise_fields_are_empty_not_none(self):
        self.use(fake_client('{"exercise": null, "expected_answer": null, "hint": null}'))
        ex = real.new_exercise("derivatives", "product rule forgotten")
        for key in ("exercise", "expected_answer", "hint"):
            self.assertEqual(ex[key], "", key)

    def test_null_hint_is_empty_not_none(self):
        self.use(fake_client('{"hint": null}'))
        self.assertEqual(real.write_hint("page", "q", {}), "")

    def test_null_explanation_is_empty_not_none(self):
        self.use(fake_client('{"concept": "derivatives", "mistake": "m", "step": "2", '
                             '"correct": false, "explanation": null}'))
        self.assertEqual(real.check_work("page", "q", 0)["explanation"], "")

    def test_real_text_is_kept(self):
        self.use(fake_client('{"exercise": " Differentiate x^3 * cos(x). ", "expected_answer": "a", "hint": "h"}'))
        self.assertEqual(real.new_exercise("d", "m")["exercise"], "Differentiate x^3 * cos(x).")


class BlankModelNameTest(unittest.TestCase):
    def tearDown(self):
        importlib.reload(_openai)

    def test_blank_model_names_fall_back_to_defaults(self):
        blank = {k: "" for k in ("OPENAI_VISION_MODEL", "OPENAI_STT_MODEL", "OPENAI_TTS_MODEL",
                                 "OPENAI_TTS_VOICE", "OPENAI_CODEX_MODEL")}
        with mock.patch.dict(os.environ, blank):
            importlib.reload(_openai)
            self.assertEqual(_openai.VISION_MODEL, "gpt-4o-mini")
            self.assertEqual(_openai.STT_MODEL, "gpt-4o-mini-transcribe")
            self.assertEqual(_openai.TTS_MODEL, "gpt-4o-mini-tts")
            self.assertEqual(_openai.TTS_VOICE, "alloy")
            self.assertEqual(_openai.CODEX_MODEL, "gpt-5.3-codex")

    def test_set_model_name_wins(self):
        with mock.patch.dict(os.environ, {"OPENAI_CODEX_MODEL": "my-model"}):
            importlib.reload(_openai)
            self.assertEqual(_openai.CODEX_MODEL, "my-model")


class UnreadablePhotoTest(unittest.TestCase):
    def test_unreadable_variants_raise(self):
        for reply in ("UNREADABLE", "UNREADABLE.", "Unreadable", " unreadable. \n"):
            with mock.patch.object(_openai, "get_client", return_value=fake_client(vision_reply=reply)):
                with self.assertRaises(ValueError, msg=repr(reply)):
                    real.read_photo(b"\xff\xd8jpeg")

    def test_real_text_mentioning_unreadable_is_kept(self):
        text = "Step 1: f(x) = x^2\nStep 2: unreadable smudge"
        with mock.patch.object(_openai, "get_client", return_value=fake_client(vision_reply=text)):
            self.assertEqual(real.read_photo(b"\xff\xd8jpeg"), text)


class DashboardAndAppTest(unittest.TestCase):
    def test_dashboard_default_student_is_the_seeded_one(self):
        js = (ROOT / "dashboard" / "app.js").read_text(encoding="utf-8")
        default = re.search(r'params\.get\("student"\)\s*\|\|\s*"([^"]+)"', js).group(1)
        import json
        seeded = json.loads((ROOT / "fixtures" / "demo" / "memory_seed.json").read_text())["student_id"]
        self.assertEqual(default, seeded)

    def test_app_readme_has_the_seed_step(self):
        self.assertIn("python scripts/seed_demo.py", (ROOT / "glasses-android" / "README.md").read_text(encoding="utf-8"))

    def test_gradle_wrapper_is_complete(self):
        app = ROOT / "glasses-android"
        for name in ("gradlew", "gradlew.bat", "gradle/wrapper/gradle-wrapper.jar",
                     "gradle/wrapper/gradle-wrapper.properties"):
            self.assertTrue((app / name).is_file(), name)
        self.assertTrue(os.access(app / "gradlew", os.X_OK))
        self.assertEqual((app / "gradle/wrapper/gradle-wrapper.jar").read_bytes()[:2], b"PK")


if __name__ == "__main__":
    unittest.main()
