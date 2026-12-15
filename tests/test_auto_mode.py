"""Mode "auto": the pedagogical controller chooses hint, check or exercise (backend/harness/controller.py).

Run: USE_MOCKS=1 python -m pytest -q tests/test_auto_mode.py
"""

import os as _os

_os.environ.setdefault("TUTOR_LANGUAGE", "English")  # what tests/conftest.py does, for python -m unittest too

import json
from pathlib import Path
from unittest import mock

from backend.harness import controller, memory
from backend.tools import mocks
from tests.test_tutor_rules import FILES, TempDb

ROOT = Path(__file__).resolve().parent.parent


class ChooseTest(TempDb):
    def test_what_the_student_says_picks_the_mode(self):
        cases = {
            "Is this right?": "check",
            "c'est juste ?": "check",
            "واش هاد التمرين صحيح؟": "check",
            "is this exercise right?": "check",
            "give me an exercise": "exercise",
            "donne-moi un autre exercice": "exercise",
            "عطيني تمرين": "exercise",
            "I'm stuck, help": "hint",
            "je suis bloqué": "hint",
            "كيفاش نبدا؟": "hint",
            "give me a hint": "hint",
            "another problem please": "exercise",
            "donne-moi un nouveau problème": "exercise",
            "je me suis trompé ?": "check",
            "I'm lost": "hint",
            "I don't get it": "hint",
            "je comprends pas": "hint",
            "what's the next step?": "hint",
            "c'est quoi la prochaine étape ?": "hint",
            "je veux m'entraîner": "exercise",
            "entraîne-moi sur les dérivées": "exercise",
            "3tini tamrin akhor": "exercise",
            "wach hadi s7i7a?": "check",
            "wach mzyan?": "check",
            "3awni afak": "hint",
            "kifach nbda?": "hint",
            "ma fhemtch": "hint",
            "je me suis entraîné hier, c'est juste ?": "check",
            "one more exercise please": "exercise",
            "does this look ok?": "check",
            "I'm done": "check",
            "I finished": "check",
            "j'ai fini": "check",
            "salit": "check",
            "okay, I'm stuck": "hint",
            "un autre indice": "hint",
        }
        for question, mode in cases.items():
            self.assertEqual(controller.choose(question)[0], mode, question)

    def test_with_no_clear_ask_the_page_decides(self):
        self.assertEqual(controller.choose("hmm", "Step 2: f'(x) = 2x * cos(x)")[0], "check")
        self.assertEqual(controller.choose("hmm", "f(x) = x^2 * sin(x)\nf'(x)")[0], "hint")
        self.assertEqual(controller.choose("", "")[0], "hint")
        # being lost wins over a page that ends on a result
        self.assertEqual(controller.choose("je suis perdu", "2x = 4")[0], "hint")

    def test_nudge_only_when_it_keeps_coming_back(self):
        self.assertEqual(controller.practice_nudge(2), "")
        self.assertIn("exercise", controller.practice_nudge(3))


class AutoOverHttpTest(TempDb):
    def auto(self, said, session="s-1"):
        with mock.patch.object(mocks, "transcribe", return_value=said):
            r = self.client.post("/ask", files=FILES,
                                 data={"student_id": "s1", "session_id": session, "mode": "auto"})
        self.assertEqual(r.status_code, 200)
        return r.json()

    def last_turn(self):
        return memory.get_traces("s1")[0]

    def test_a_check_request_is_checked_and_the_choice_is_shown(self):
        body = self.auto("Is my answer right?")
        self.assertEqual(body["mode"], "check")
        self.assertTrue(body["memory_updated"])  # the demo mistake was saved
        turn = self.last_turn()
        self.assertEqual(turn["mode"], "auto: check")
        step = next(s for s in turn["steps"] if s["tool"] == "controller")
        self.assertIn('heard "right"', step["summary"])

    def test_a_request_for_help_gets_a_hint(self):
        body = self.auto("I'm stuck, can you help?")
        self.assertEqual(body["mode"], "hint")
        self.assertFalse(body["memory_updated"])
        self.assertIn("hint", self.last_turn()["decision"])

    def test_a_request_for_practice_gets_an_exercise_on_the_weak_spot(self):
        self.auto("is it right?")
        body = self.auto("give me another exercise", session="s-2")
        self.assertEqual(body["mode"], "exercise")
        self.assertIn("product rule forgotten", body["reply_text"])
        tools = [s["tool"] for s in self.last_turn()["steps"]]
        self.assertNotIn("read_photo", tools)  # no need to read the page for practice
        expected = json.loads((ROOT / "fixtures/demo/codex_exercise.json").read_text())["expected_answer"]
        self.assertNotIn(str(expected), body["reply_text"])

    def test_the_same_mistake_a_third_time_offers_practice(self):
        memory.record_mistake("s1", "derivatives", "product rule forgotten")
        memory.record_mistake("s1", "derivatives", "product rule forgotten")
        body = self.auto("did I get it right?", session="s-3")
        self.assertIn('Say "exercise"', body["reply_text"])
        self.assertIn("offer a practice exercise", self.last_turn()["decision"])

    def test_first_time_no_practice_offer(self):
        body = self.auto("did I get it right?")
        self.assertNotIn('Say "exercise"', body["reply_text"])

    def test_the_three_modes_are_unchanged_and_have_no_mode_field(self):
        for mode in ("hint", "check", "exercise"):
            self.assertNotIn("mode", self.ask(mode))

    def test_the_contract_allows_auto(self):
        contract = json.loads((ROOT / "contracts" / "ask.json").read_text())
        self.assertIn("auto", contract["request"]["fields"]["mode"]["enum"])
        self.assertIn("mode", contract["response"]["properties"])
