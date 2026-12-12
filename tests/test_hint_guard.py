"""Hints never give the final answer. Run: python -m unittest discover -s tests -v"""

import os as _os

_os.environ.setdefault("TUTOR_LANGUAGE", "English")  # what tests/conftest.py does, for python -m unittest too

import unittest

from backend.harness.guard import guarded_hint, leaks_answer, safe_hint
from backend.tools import mocks

DETECTED = {"concept": "derivatives", "mistake": "product rule forgotten", "step": "2"}


class LeakTest(unittest.TestCase):
    def test_finished_derivative_leaks(self):
        for text in ("So f'(x) = 2x sin(x) + x^2 cos(x).",
                     "dy/dx = 2x*sin(x) + x^2*cos(x)",
                     "The answer is 2x sin x + x² cos x."):
            with self.subTest(text=text):
                self.assertTrue(leaks_answer(text))

    def test_french_and_solved_values_leak(self):
        for text in ("La réponse est x = -2.",
                     "Tu développes, puis on trouve -2x = 4.",
                     "Donc x = −2.",
                     "Regarde bien : x = 2/3"):
            with self.subTest(text=text):
                self.assertTrue(leaks_answer(text))

    def test_french_questions_do_not_leak(self):
        for text in ("Qu'est-ce qu'on obtient quand tu développes 3(x − 4) ?",
                     "Si x = 0, est-ce que les deux côtés sont égaux ?",
                     "Regarde l'étape 2 : quel signe devant le 12 ?",
                     "Rappelle-toi la règle : a(b − c) = ab − ac. Que vaut 3 × 4 ?"):
            with self.subTest(text=text):
                self.assertFalse(leaks_answer(text))

    def test_questions_and_rules_do_not_leak(self):
        for text in (mocks.write_hint("", "", DETECTED),
                     "Remember (uv)' = u'v + uv'. What are u and v here?",
                     "Which rule do you need for f'(x)?"):
            with self.subTest(text=text):
                self.assertFalse(leaks_answer(text))


class GuardedHintTest(unittest.TestCase):
    def test_retries_once_when_first_hint_leaks(self):
        replies = iter(["f'(x) = 2x sin(x) + x^2 cos(x)", "What rule applies to a product?"])
        hint = guarded_hint(lambda *a: next(replies), "", "", DETECTED)
        self.assertEqual(hint, "What rule applies to a product?")

    def test_falls_back_when_every_hint_leaks(self):
        hint = guarded_hint(lambda *a: "The answer is 2x sin(x).", "", "", DETECTED)
        self.assertEqual(hint, safe_hint(DETECTED))
        self.assertFalse(leaks_answer(hint))
        self.assertIn("step 2", hint)


if __name__ == "__main__":
    unittest.main()
