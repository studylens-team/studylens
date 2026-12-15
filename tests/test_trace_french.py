"""The trace in French when the tutor speaks French (the dashboard is in French since #51).

Run: USE_MOCKS=1 python -m pytest -q tests/test_trace_french.py
"""

import os as _os

_os.environ.setdefault("TUTOR_LANGUAGE", "English")  # what tests/conftest.py does, for python -m unittest too

from unittest import mock

from backend.harness import flow, memory, trace
from backend.tools import mocks
from tests.test_tutor_rules import TempDb

FRENCH = {"language": "French"}


class FrenchTraceTest(TempDb):
    def last_turn(self):
        return memory.get_traces("s1")[0]

    def test_a_french_check_writes_the_decision_and_steps_in_french(self):
        with mock.patch.dict(memory.DEFAULT_SETTINGS, FRENCH):
            self.ask("check")
        turn = self.last_turn()
        self.assertIn("enregistré en mémoire", turn["decision"])
        steps = {s["tool"]: s["summary"] for s in turn["steps"]}
        self.assertTrue(steps["transcribe"].startswith("entendu"))
        self.assertRegex(steps["read_photo"], r"^\d+ lignes? lues? : ")
        self.assertNotIn("(s)", " ".join(steps.values()) + turn["decision"])
        self.assertTrue(steps["check_work"].startswith("erreur"))

    def test_french_hint_and_exercise_decisions(self):
        with mock.patch.dict(memory.DEFAULT_SETTINGS, FRENCH):
            self.ask("check")
            self.ask("hint")
            self.assertIn("indice", self.last_turn()["decision"])
            self.ask("exercise")
            self.assertIn("nouvel exercice", self.last_turn()["decision"])

    def test_auto_mode_reason_in_french(self):
        with mock.patch.dict(memory.DEFAULT_SETTINGS, FRENCH):
            self.ask("auto")
        step = next(s for s in self.last_turn()["steps"] if s["tool"] == "controller")
        self.assertTrue(step["summary"].startswith("choisi :"), step["summary"])

    def test_every_controller_reason_reads_in_french(self):
        self.assertEqual(flow._why_fr('heard "indice"'), "entendu « indice »")
        self.assertEqual(flow._why_fr("no clear ask, and the page ends on a result"),
                         "pas de demande claire, et la feuille finit sur un résultat")
        self.assertEqual(flow._why_fr("no clear ask: a hint is the safe default"),
                         "pas de demande claire : un indice par défaut, sans risque")
        self.assertEqual(flow._why_fr("something else"), "something else")

    def test_math_check_step_in_french(self):
        page = "3(x-4)+2 = 5x-6\n3x-4+2 = 5x-6"
        with mock.patch.dict(memory.DEFAULT_SETTINGS, FRENCH), \
                mock.patch.object(mocks, "read_photo", return_value=page):
            self.ask("check")
        step = next(s for s in self.last_turn()["steps"] if s["tool"] == "math_check")
        self.assertIn("change les solutions", step["summary"])

    def test_live_turn_trace_in_french(self):
        with mock.patch.dict(memory.DEFAULT_SETTINGS, FRENCH):
            flow.live_turn("check", b"photo", "c'est juste ?", "s1", "live-1", True)
        self.assertIn("enregistré en mémoire", self.last_turn()["decision"])

    def test_english_stays_english(self):
        self.ask("check")
        self.assertIn("saved to memory", self.last_turn()["decision"])

    def test_summaries_keep_server_only_fields_out_in_french_too(self):
        line = trace.summarize("new_exercise", {"exercise": "Dérive x^3", "target_mistake": "oubli",
                                                "expected_answer": "3x^2"}, "fr")
        self.assertNotIn("3x^2", line)
        line = trace.summarize("check_work", {"correct": False, "mistake": "m", "concept": "c",
                                              "explanation": "SECRET", "step": 2, "error_type": "method"}, "fr")
        self.assertNotIn("SECRET", line)
        self.assertIn("méthode", line)
