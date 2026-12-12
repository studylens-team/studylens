"""Real tool wrappers with a fake OpenAI client: no network, no SDK, no key.

Run from the repo root: python -m unittest discover -s tests -v
"""

import os as _os

_os.environ.setdefault("TUTOR_LANGUAGE", "English")  # what tests/conftest.py does, for python -m unittest too

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest import mock

from backend.tools import _openai, real, tts


class FakeClient:
    def __init__(self, codex_reply="{}"):
        self.codex_reply = codex_reply
        self.audio = NS(
            transcriptions=NS(create=lambda **kw: NS(text=" I'm stuck on step 2 ")),
            speech=NS(create=lambda **kw: NS(content=b"ID3fake-mp3")),
        )
        self.chat = NS(completions=NS(create=lambda **kw: NS(
            choices=[NS(message=NS(content="Step 1: f(x) = x^2 * sin(x)\nStep 2: f'(x) = 2x * cos(x)"))])))
        self.responses = NS(create=lambda **kw: NS(output_text=self.codex_reply))


class RealToolsTest(unittest.TestCase):
    def use(self, client):
        patcher = mock.patch.object(_openai, "get_client", return_value=client)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_same_six_functions_as_mocks(self):
        for name in ("transcribe", "read_photo", "check_work", "write_hint", "new_exercise", "speak"):
            self.assertTrue(callable(getattr(real, name)), name)

    def test_transcribe_and_read_photo(self):
        self.use(FakeClient())
        self.assertEqual(real.transcribe(b"audio"), "I'm stuck on step 2")
        self.assertIn("Step 2:", real.read_photo(b"\xff\xd8jpeg"))

    def test_check_work_matches_contract_shape(self):
        self.use(FakeClient('{"concept": "derivatives", "mistake": "product rule forgotten", "step": 2, '
                            '"correct": false, "explanation": "used (uv)\' = u\'v\'"}'))
        found = real.check_work("page", "q", 0)
        self.assertEqual({k: found[k] for k in ("concept", "mistake", "step", "correct")},
                         {"concept": "derivatives", "mistake": "product rule forgotten",
                          "step": "2", "correct": False})

    def test_check_work_correct_clears_mistake_and_step(self):
        self.use(FakeClient('{"concept": "derivatives", "mistake": null, "step": null, "correct": true}'))
        found = real.check_work("page", "q", 1)
        self.assertTrue(found["correct"])
        self.assertIsNone(found["mistake"])
        self.assertIsNone(found["step"])

    def test_check_work_passes_error_type(self):
        self.use(FakeClient('{"concept": "equations", "mistake": "sign dropped", "step": "2", '
                            '"correct": false, "explanation": "e", "error_type": "Inattention"}'))
        self.assertEqual(real.check_work("page", "q", 0)["error_type"], "inattention")

    def test_check_work_drops_unknown_or_missing_error_type(self):
        self.use(FakeClient('{"concept": "c", "mistake": "m", "step": "1", "correct": false, "error_type": "habit"}'))
        self.assertNotIn("error_type", real.check_work("page", "q", 0))
        self.use(FakeClient('{"concept": "c", "mistake": "m", "step": "1", "correct": false}'))
        self.assertNotIn("error_type", real.check_work("page", "q", 0))

    def test_check_work_correct_has_no_error_type(self):
        self.use(FakeClient('{"concept": "c", "mistake": null, "step": null, "correct": true, "error_type": "method"}'))
        self.assertNotIn("error_type", real.check_work("page", "q", 0))

    def test_tutor_rules_cover_any_level_and_language(self):
        from backend.tools import codex
        self.assertNotIn("derivatives", codex.TUTOR_RULES)
        self.assertIn("any level", codex.TUTOR_RULES)
        self.assertIn("language of the student", codex.TUTOR_RULES)

    def test_new_exercise_matches_mock_shape(self):
        self.use(FakeClient('{"exercise": "Differentiate x^3 * cos(x).", "expected_answer": "a", "hint": "h"}'))
        ex = real.new_exercise("derivatives", "product rule forgotten")
        self.assertEqual(set(ex), {"concept", "target_mistake", "exercise", "expected_answer", "hint"})
        self.assertEqual(ex["target_mistake"], "product rule forgotten")

    def test_codex_json_wrapped_in_text_is_parsed(self):
        self.use(FakeClient('Sure: {"hint": "Which rule do you use for a product?"} '))
        self.assertEqual(real.write_hint("page", "q", {}), "Which rule do you use for a product?")

    def test_codex_without_json_raises(self):
        self.use(FakeClient("no json here"))
        with self.assertRaises(ValueError):
            real.new_exercise("derivatives", "product rule forgotten")

    def test_speak_writes_mp3_and_returns_audio_url(self):
        self.use(FakeClient())
        with tempfile.TemporaryDirectory() as d, mock.patch.object(tts, "AUDIO_DIR", Path(d)):
            url = real.speak("hello", "abc/../x")
            self.assertTrue(url.startswith("/audio/abc"))
            self.assertNotIn("..", url)
            self.assertEqual((Path(d) / url.split("/")[-1]).read_bytes(), b"ID3fake-mp3")


if __name__ == "__main__":
    unittest.main()
