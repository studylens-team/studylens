"""Habit matching on meaning, not exact text (backend/harness/similar.py): in real mode the model
rewords the same mistake each time, and the habit must still be recognised and counted once.

Run: python -m unittest discover -s tests -v
"""

import os as _os

_os.environ.setdefault("TUTOR_LANGUAGE", "English")

import os
import tempfile
import types
import unittest

os.environ["USE_MOCKS"] = "1"

from backend.harness import flow, memory, similar  # noqa: E402
from backend.tools import mocks_scenario  # noqa: E402

SIGN = "sign not changed when moving a term to the other side"


def tools_saying(concept, mistake):
    """mocks_scenario, but check_work finds this mistake (as a real model would word it)."""
    def check_work(page, question, attempt=0):
        return {"correct": False, "concept": concept, "mistake": mistake, "step": "3",
                "explanation": "e", "error_type": "method"}
    return types.SimpleNamespace(**{n: getattr(mocks_scenario, n) for n in
                                    ("transcribe", "read_photo", "write_hint", "new_exercise", "speak")},
                                 check_work=check_work)


class SimilarTest(unittest.TestCase):
    def test_reworded_and_translated_mistakes_match(self):
        for other in ("forgot to change the sign of -10 when it moves to the other side",
                      "sign not flipped when moving a term across",
                      "signe du -10 pas changé en le passant de l'autre côté"):
            self.assertTrue(similar.same_mistake(SIGN, other), other)

    def test_different_mistakes_do_not_match(self):
        for other in ("divided only one side by 2", "calculation slip: -12 + 2 is not -14",
                      "forgot to distribute the 3 to the second term"):
            self.assertFalse(similar.same_mistake(SIGN, other), other)

    def test_concepts_match_on_meaning(self):
        self.assertTrue(similar.same_concept("linear equations", "équations du premier degré"))
        self.assertFalse(similar.same_concept("linear equations", "derivatives"))


class FuzzyHabitTest(unittest.TestCase):
    def setUp(self):
        self._old_db = os.environ.get("DATABASE_PATH")
        os.environ["DATABASE_PATH"] = os.path.join(tempfile.mkdtemp(), "habit.db")
        memory.seed({"student_id": "s1", "records": [
            {"concept": "linear equations", "mistake_type": SIGN, "count": 1,
             "last_seen": "2026-01-01T00:00:00Z", "days_ago": 1, "mastered": False}]})

    def tearDown(self):
        if self._old_db is None:
            os.environ.pop("DATABASE_PATH", None)
        else:
            os.environ["DATABASE_PATH"] = self._old_db

    def check(self, concept, mistake, session="day-2"):
        return flow.live_turn("check", b"jpeg", "is it right?", "s1", session, True,
                              tools=tools_saying(concept, mistake))

    def test_a_reworded_mistake_from_an_earlier_session_is_a_habit(self):
        out = self.check("linear equations", "forgot to change the sign of -10 when it moves to the other side")
        self.assertEqual(out["error_type"], "habit")
        self.assertIn("2 times now", out["reply_text"])
        rec = memory.find("s1", "linear equations", SIGN)
        self.assertEqual(rec["count"], 2)  # counted on the record it repeats, not a new one
        self.assertEqual(len(memory.get_records("s1")), 1)

    def test_a_translated_concept_and_mistake_is_still_the_habit(self):
        out = self.check("équations du premier degré", "signe du -10 pas changé en le passant de l'autre côté")
        self.assertEqual(out["error_type"], "habit")
        self.assertEqual(memory.find("s1", "linear equations", SIGN)["count"], 2)

    def test_a_different_mistake_is_not_a_habit(self):
        out = self.check("linear equations", "divided only one side by 2")
        self.assertNotEqual(out["error_type"], "habit")
        self.assertEqual(len(memory.get_records("s1")), 2)

    def test_a_reworded_repeat_in_the_same_session_is_not_called_a_habit_again(self):
        self.check("linear equations", "divided only one side by 2", session="day-3")
        again = self.check("linear equations", "only divided one side by 2", session="day-3")
        self.assertNotEqual(again["error_type"], "habit")


if __name__ == "__main__":
    unittest.main()
