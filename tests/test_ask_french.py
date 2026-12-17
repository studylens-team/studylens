"""/ask and POST /exercises speak French when French is set (the default until Dec 17), in backend/harness/wording.py.

Run: USE_MOCKS=1 python -m pytest -q tests/test_ask_french.py
"""

import os as _os

_os.environ.setdefault("TUTOR_LANGUAGE", "English")  # what tests/conftest.py does, for python -m unittest too

import types
from unittest import mock

from backend.harness import flow, memory, wording
from backend.tools import mocks
from tests.test_tutor_rules import TempDb

REAL = {"concept": "équations", "mistake": "le 3 ne multiplie que le x : 3x - 4.", "step": "Step 2"}


class FrenchByDefaultTest(TempDb):
    def setUp(self):
        super().setUp()
        french = mock.patch.dict(memory.DEFAULT_SETTINGS, {"language": "French"})  # as a parent sets it on /settings
        french.start()
        self.addCleanup(french.stop)

    def test_third_hint_then_solution_in_french(self):
        replies = [self.ask("hint")["reply_text"] for _ in range(4)]
        self.assertIn("C'était ton troisième indice", replies[2])
        self.assertTrue(replies[3].startswith("Tu as eu trois indices, alors faisons-le ensemble."))

    def test_codex_is_told_to_write_in_french(self):
        with mock.patch.object(mocks, "write_hint", wraps=mocks.write_hint) as hint:
            self.ask("hint")
        self.assertIn("in French", hint.call_args.args[1])

    def test_check_and_exercise_in_french(self):
        first = self.ask("check")["reply_text"]
        self.assertTrue(first.startswith("Arrêtons-nous sur l'étape 2 :"), first)
        self.assertIn("Puis refais cette étape.", first)
        exercise = self.ask("exercise")["reply_text"]
        self.assertTrue(exercise.startswith("Voici un exercice pour travailler product rule forgotten :"))
        r = self.client.post("/exercises", json={"student_id": "nobody"})
        self.assertEqual(r.status_code, 200)
        self.assertIn("Pas encore de point faible", r.json()["reply_text"])

    def test_the_error_grid_in_french(self):
        tools = types.SimpleNamespace(write_hint=lambda page, q, detected: "Que multiplie le 3 ?")
        token = wording.LANG.set("fr")
        try:
            slip = flow._diagnosis(tools, "inattention", "p", "q", REAL, "s1")
            habit = flow._diagnosis(tools, "habit", "p", "q", REAL, "s1", {"count": 1, "last_seen": None})
            pause = flow._diagnosis(tools, "method", "p", "q", dict(REAL, step=None), "s1")
        finally:
            wording.LANG.reset(token)
        self.assertEqual(slip, "Petite erreur d'inattention à l'étape 2 : le 3 ne multiplie que le x : 3x - 4. "
                               "Corrige et continue.")
        self.assertIn("même piège que la dernière fois", habit)
        self.assertIn("Ça fait 2 fois", habit)
        self.assertTrue(pause.startswith("Arrêtons-nous sur ta dernière étape"))

    def test_a_tool_error_gets_the_french_fallback(self):
        broken = types.SimpleNamespace(transcribe=mock.Mock(side_effect=RuntimeError("boom")))
        with mock.patch.object(flow, "_tools", return_value=broken), self.assertLogs("studylens.ask", "ERROR"):
            reply = flow.handle_ask(b"p", b"a", "s1", "s-1", "check", False)
        self.assertEqual(reply["reply_text"], "Je n'ai pas bien vu la page, tu peux la rapprocher ?")

    def test_english_when_a_parent_sets_it_and_live_unchanged(self):
        memory.save_settings("s1", {"language": "English"})
        self.assertNotIn("C'était", "".join(self.ask("hint")["reply_text"] for _ in range(3)))
        memory.save_settings("s1", {"language": "French"})
        live = flow.live_turn("check", b"photo", "is it right?", "s1", "live-1", True)
        self.assertNotIn("Arrêtons", live["reply_text"])  # the Realtime model says it in French itself
        self.assertEqual(wording.LANG.get(), "en")  # nothing leaks out of a turn
