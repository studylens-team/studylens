"""The symbolic step checker (backend/tools/math_check.py), by Mouad's Codex agent.

Codex's tests (Slack DM, Dec 12 18:44), written as unittest cases so both runners collect them.
Run: USE_MOCKS=1 python -m pytest -q tests/test_math_check.py
"""

import unittest

from backend.tools.math_check import check_steps


class CheckStepsTest(unittest.TestCase):
    def test_demo_equation_steps_are_equivalent(self):
        result = check_steps([
            "3(x-4)+2 = 5x-6",
            "3x-10 = 5x-6",
            "-2x = 4",
            "x = -2",
        ])
        self.assertIs(result["ok"], True)
        self.assertIsNone(result["first_wrong"])

    def test_reports_first_incorrect_transition(self):
        result = check_steps(["3(x-4)+2=5x-6", "3x-10=5x-6", "x=2"])
        self.assertIs(result["ok"], False)
        self.assertEqual(result["first_wrong"], 2)

    def test_implicit_multiplication_and_caret_are_supported(self):
        self.assertIs(check_steps(["2(x+1)=6", "2x+2=6", "x=2"])["ok"], True)
        self.assertIs(check_steps(["x^1=2", "x=2"])["ok"], True)

    def test_equivalent_scaling_is_accepted(self):
        self.assertIs(check_steps(["x+2=0", "2x+4=0"])["ok"], True)

    def test_malformed_or_unsafe_lines_return_failure_without_raising(self):
        for line in ["", "x<2", "x=2=3", "__import__('os')=0", "x=2; open('x')"]:
            with self.subTest(line=line):
                result = check_steps(["x=2", line])
                self.assertIs(result["ok"], True)
                self.assertIs(result["steps"][1]["parsed"], False)

    def test_empty_sequence_returns_failure(self):
        result = check_steps([])
        self.assertIs(result["ok"], False)
        self.assertIsNone(result["first_wrong"])

    def test_two_impossible_constant_equations_are_equivalent(self):
        self.assertIs(check_steps(["0=1", "2=3"])["ok"], True)

    def test_the_classic_distribution_slip_is_caught(self):
        # 3(x-4) written as 3x-4: the slip the demo is built around (added by Adam's agent)
        result = check_steps(["3(x-4)+2 = 5x-6", "3x-4+2 = 5x-6", "x = -2"])
        self.assertEqual(result["first_wrong"], 1)

    def test_function_notation_is_skipped_not_flagged(self):
        # a derivative page: f(x) reads as f*x, two unknowns, so the checker leaves it alone
        result = check_steps(["f(x) = x^2+1", "f'(x) = 2x", "g(x) = 3x"])
        self.assertIsNone(result["first_wrong"])
        self.assertFalse(any(step["parsed"] for step in result["steps"]))

    def test_typographic_signs_from_the_vision_model_are_read(self):
        # the page as the replay and the vision model write it: true minus, ×, ÷, superscripts
        demo = ["3(x − 1) + 2 = 3 + 5x", "3x − 3 + 2 = 3 + 5x", "−2x = 4", "x = −2"]
        self.assertIs(check_steps(demo)["ok"], True)
        self.assertTrue(all(step["parsed"] for step in check_steps(demo)["steps"]))
        self.assertEqual(check_steps(["3(x − 1) + 2 = 3 + 5x", "3x + 3 + 2 = 3 + 5x"])["first_wrong"], 1)
        self.assertIs(check_steps(["2×x = 4", "x = 2"])["ok"], True)
        self.assertIs(check_steps(["x ÷ 2 = 1", "x = 2"])["ok"], True)
        self.assertIs(check_steps(["x² = 4", "x² − 4 = 0"])["ok"], True)
        self.assertEqual(check_steps(["x² = 4", "x = 2"])["first_wrong"], 1)  # loses x = −2

    def test_french_decimal_comma(self):
        self.assertIs(check_steps(["2x = 5", "x = 2,5"])["ok"], True)
        self.assertEqual(check_steps(["2x = 5", "x = 2,6"])["first_wrong"], 1)
        self.assertFalse(check_steps(["x = 1, 2"])["steps"][0]["parsed"])  # a list, not a number

    def test_words_and_arrows_around_the_equation(self):
        page = ["2x + 3 = 7", "⇔ 2x = 4", "donc x = 2."]
        self.assertTrue(all(step["parsed"] for step in check_steps(page)["steps"]))
        self.assertIs(check_steps(page)["ok"], True)
        self.assertEqual(check_steps(["2x + 3 = 7", "<=> 2x = 10", "d'où x = 5 ;"])["first_wrong"], 1)
        self.assertIs(check_steps(["3x - 6 = 0", "=> 3x = 6", "So x = 2"])["ok"], True)
        self.assertEqual(check_steps(["⇔ 2x = 4"])["steps"][0]["line"], "⇔ 2x = 4")  # the line is kept as written
        self.assertFalse(check_steps(["donc"])["steps"][0]["parsed"])

    def test_numbered_steps(self):
        page = ["1) 2x + 3 = 7", "2) 2x = 4", "3) x = 2"]
        self.assertTrue(all(step["parsed"] for step in check_steps(page)["steps"]))
        self.assertIs(check_steps(page)["ok"], True)
        self.assertEqual(check_steps(["1. 2x + 3 = 7", "2. 2x = 10", "3. x = 5"])["first_wrong"], 1)
        self.assertIs(check_steps(["Étape 1 : 3x - 6 = 0", "Étape 2 : 3x = 6", "Step 3: donc x = 2"])["ok"], True)
        self.assertIs(check_steps(["(1) x + 1 = 3", "(2) x = 2"])["ok"], True)
        self.assertIs(check_steps(["a) 4x = 8", "b) x = 2"])["ok"], True)

    def test_two_solutions_joined_by_or(self):
        self.assertIs(check_steps(["x^2 = 4", "x = 2 ou x = -2"])["ok"], True)
        self.assertIs(check_steps(["x² - 9 = 0", "(x - 3)(x + 3) = 0", "donc x = 3 or x = -3."])["ok"], True)
        wrong = check_steps(["x^2 = 4", "x = 2 ou x = 3"])
        self.assertEqual(wrong["first_wrong"], 1)
        self.assertTrue(wrong["steps"][1]["parsed"])
        self.assertEqual(check_steps(["x^2 = 4", "x = 2"])["first_wrong"], 1)  # a solution was lost
        self.assertFalse(check_steps(["x = 2 ou -2"])["steps"][0]["parsed"])  # not two equations: skipped
        self.assertFalse(check_steps(["x = 1 ou x = 2 ou x = 3 ou x = 4 ou x = 5"])["steps"][0]["parsed"])

    def test_labels_do_not_eat_the_maths(self):
        self.assertEqual(check_steps(["1.5x = 3", "x = 3"])["first_wrong"], 1)  # 1.5 is a number, not step 1
        self.assertIs(check_steps(["2(x + 1) = 6", "x + 1 = 3", "x = 2"])["ok"], True)
        self.assertIs(check_steps(["(x - 1)(x + 1) = 0", "x^2 - 1 = 0"])["ok"], True)


if __name__ == "__main__":
    unittest.main()
