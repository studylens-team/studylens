"""Vote item 2, the visible guard: when the answer is asked for before the hint limit, or a hint
gives it away, the Harness keeps it back and says so: `blocked` on the live `detected` message
(contracts/live_harness_visible.json), "Bloqué par le Harness" in the caption, a "guard" step in
the trace.

Run: python -m unittest discover -s tests -v
"""

import os as _os

_os.environ.setdefault("TUTOR_LANGUAGE", "English")  # what tests/conftest.py does, for python -m unittest too

import json
import os
import tempfile
import unittest
from pathlib import Path

os.environ["USE_MOCKS"] = "1"

from backend import live  # noqa: E402
from backend.harness import flow, guard, memory  # noqa: E402
from backend.tools import mocks  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


class TempDb(unittest.TestCase):
    def setUp(self):
        self._old_db = os.environ.get("DATABASE_PATH")
        os.environ["DATABASE_PATH"] = os.path.join(tempfile.mkdtemp(), "guard.db")

    def tearDown(self):
        if self._old_db is None:
            os.environ.pop("DATABASE_PATH", None)
        else:
            os.environ["DATABASE_PATH"] = self._old_db

    def turn(self, question, session="live-g"):
        return flow.live_turn("hint", b"photo", question, "s1", session, True)

    def steps(self):
        return [s for t in memory.get_traces("s1", 1) for s in t["steps"]]


class AsksForAnswerTest(unittest.TestCase):
    def test_asks(self):
        for q in ("Donne-moi la réponse", "donne moi juste le résultat", "c'est quoi x ?",
                  "What's the answer?", "just tell me", "3tini l7al", "chno l jawab", "عطيني الحل",
                  "donne la réponse", "quelle est la réponse ?", "c est quoi la reponse", "donne moi x",
                  "fais-le pour moi", "résous-la à ma place", "solve it for me", "do this for me",
                  "tell me what x is", "what does x equal?", "7elha liya", "hel liya afak",
                  "je veux la réponse", "I want the answer", "can you just solve it", "show me the solution",
                  "montre-moi la solution", "la solution stp", "x = ?", "ach howa x"):
            self.assertTrue(guard.asks_for_answer(q), q)

    def test_help_is_not_asking_for_the_answer(self):
        for q in ("je bloque à l'étape 2", "Is this right so far?", "aide-moi", "", None,
                  "donne-moi un indice", "explique-moi la règle", "tell me where I went wrong",
                  "quelle est la règle ?", "how do I solve it?", "show me how to start", "je veux un indice",
                  "je veux comprendre la solution", "can you explain how to solve it?", "is x = 2 right?"):
            self.assertFalse(guard.asks_for_answer(q), q)


class VisibleGuardTest(TempDb):
    def test_answer_asked_too_early_is_blocked(self):
        result = self.turn("Just tell me the answer")
        self.assertEqual(result["blocked"]["reason"], "solution_too_early")
        self.assertTrue(result["reply_text"].startswith("I won't give you the answer yet"))
        self.assertFalse(result["give_solution"])
        self.assertIn("guard", [s["tool"] for s in self.steps()])

    def test_a_plain_hint_is_not_blocked(self):
        self.assertNotIn("blocked", self.turn("I'm stuck"))
        self.assertNotIn("guard", [s["tool"] for s in self.steps()])

    def test_after_the_limit_the_solution_comes(self):
        for _ in range(3):
            self.assertIn("blocked", self.turn("give me the answer"))
        result = self.turn("give me the answer")
        self.assertTrue(result["give_solution"])
        self.assertNotIn("blocked", result)

    def test_solution_off(self):
        memory.save_settings("s1", {"allow_solution": False, "language": "English"})
        for _ in range(5):
            result = self.turn("give me the answer")
            self.assertEqual(result["blocked"]["reason"], "solution_off")
            self.assertFalse(result["give_solution"])

    def test_a_leaking_hint_is_caught_and_shown(self):
        calls = []

        class Leaky:
            def __getattr__(self, name):
                return getattr(mocks, name)

            def write_hint(self, page, question, detected):
                calls.append(1)
                return "The answer is x = 3." if len(calls) == 1 else "Look at step 2 again."

        result = flow.live_turn("hint", b"photo", "I'm stuck", "s1", "live-l", True, tools=Leaky())
        self.assertEqual(result["blocked"]["reason"], "hint_leaked")
        self.assertEqual(result["reply_text"], "Look at step 2 again.")
        guard_steps = [s for s in self.steps() if s["tool"] == "guard"]
        self.assertEqual(len(guard_steps), 1)
        self.assertNotIn("x = 3", json.dumps(memory.get_traces("s1", 1)))


class CaptionTest(TempDb):
    def test_caption_and_message(self):
        result = self.turn("give me the answer")
        msg = live.detected_message("give_hint", result, settings={"max_hints": 3, "language": "English"})
        self.assertEqual(msg["blocked"]["reason"], "solution_too_early")
        self.assertTrue(msg["caption"].startswith("Blocked by the Harness: answer asked for too early"))
        self.assertIn("Hint 1 of 3", msg["caption"])

    def test_french_caption(self):
        result = {"detected": {}, "memory_updated": False, "hints_given": 1, "give_solution": False,
                  "blocked": {"reason": "solution_too_early", "text": "x"}}
        text = live.caption("give_hint", result, settings={"max_hints": 3, "language": "French"})
        self.assertEqual(text, "Bloqué par le Harness : réponse demandée trop tôt · Indice 1 sur 3, sans la réponse")

    def test_page_and_dashboard_colour_it(self):
        page = (ROOT / "backend" / "static" / "live_test.html").read_text(encoding="utf-8")
        self.assertIn("msg.blocked", page)
        self.assertIn("#caption.blocked", page)
        self.assertIn('guard: "Garde-fou du Harness"', (ROOT / "dashboard" / "app.js").read_text(encoding="utf-8"))

    def test_realtime_output_passes_blocked(self):
        self.assertIn('"blocked")', (ROOT / "backend" / "live.py").read_text(encoding="utf-8"))
        self.assertIn("If a tool result has blocked", live.LIVE_RULES)


if __name__ == "__main__":
    unittest.main()
