"""The symbolic step check inside the Harness check (backend/harness/flow.py _math_check).

Run: USE_MOCKS=1 python -m pytest -q tests/test_math_check_wiring.py
"""

import os as _os

_os.environ.setdefault("TUTOR_LANGUAGE", "English")  # what tests/conftest.py does, for python -m unittest too

from unittest import mock

from backend.harness import flow, memory
from backend.tools import mocks
from tests.test_tutor_rules import TempDb

SLIP = "3(x-4)+2 = 5x-6\n3x-4+2 = 5x-6\n-2x = 4\nx = -2"
RIGHT = "3(x-4)+2 = 5x-6 → 3x-10 = 5x-6 → -2x = 4 → x = -2"


class MathCheckInTheHarnessTest(TempDb):
    def check_with_page(self, page):
        with mock.patch.object(mocks, "read_photo", return_value=page), \
                mock.patch.object(mocks, "check_work", wraps=mocks.check_work) as check:
            body = self.ask("check")
        return body, check.call_args.args[1]

    def steps(self):
        return {s["tool"]: s for s in memory.get_traces("s1")[0]["steps"]}

    def test_a_wrong_step_is_pointed_out_to_the_model(self):
        body, question = self.check_with_page(SLIP)
        self.assertIn("symbolic check", question)
        self.assertIn("3x-4+2 = 5x-6", question)
        self.assertIn("3(x-4)+2 = 5x-6", question)
        self.assertIn("changes the solutions", self.steps()["math_check"]["summary"])
        self.assertNotIn("symbolic check", body.get("transcript", ""))  # the app gets what was said
        self.assertNotIn("Context", body["reply_text"])

    def test_right_steps_add_nothing_but_show_in_the_trace(self):
        _, question = self.check_with_page(RIGHT)
        self.assertNotIn("symbolic check", question)
        self.assertIn("all 4 equation steps", self.steps()["math_check"]["summary"])

    def test_a_derivative_page_is_left_to_the_model(self):
        _, question = self.check_with_page("f(x) = x^2+1\nf'(x) = 2x")
        self.assertNotIn("symbolic check", question)
        self.assertNotIn("math_check", self.steps())

    def test_the_demo_page_still_works(self):
        body = self.ask("check")
        self.assertTrue(body["reply_text"])

    def test_a_broken_checker_never_breaks_the_turn(self):
        with mock.patch("backend.tools.math_check.check_steps", side_effect=RuntimeError("boom")):
            body, question = self.check_with_page(SLIP)
        self.assertNotIn("symbolic check", question)
        self.assertTrue(body["reply_text"])

    def test_page_steps_split_on_arrows_and_drop_labels(self):
        self.assertEqual(flow._page_steps("Étape 1 : 2x = 4\n2) x = 2 ⇒ x=2"), ["2x = 4", "x = 2", "x=2"])

    def test_page_steps_split_on_equivalences_semicolons_and_donc(self):
        three = ["2x + 3 = 7", "2x = 4", "x = 2"]
        for page in ("2x + 3 = 7 <=> 2x = 4 <=> x = 2", "2x + 3 = 7 ⇔ 2x = 4 ⇔ x = 2",
                     "2x + 3 = 7; 2x = 4; x = 2", "2x + 3 = 7 donc 2x = 4 d'où x = 2", "2x + 3 = 7 -> 2x = 4 -> x = 2"):
            self.assertEqual(flow._page_steps(page), three, page)
        # "ou" joins two solutions, it does not start a new step
        self.assertEqual(flow._page_steps("x^2 = 4 ⇔ x = 2 ou x = -2"), ["x^2 = 4", "x = 2 ou x = -2"])

    def test_live_turn_checks_the_steps_too(self):
        with mock.patch.object(mocks, "read_photo", return_value=SLIP), \
                mock.patch.object(mocks, "check_work", wraps=mocks.check_work) as check:
            flow.live_turn("check", b"photo", "is it right?", "s1", "live-1", True)
        self.assertIn("symbolic check", check.call_args.args[1])
