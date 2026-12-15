"""The step checker reads student lines as data. These are the lines it must refuse to read:
too long, odd characters, broken syntax, huge or symbolic powers, floor division, too many
"or" branches. A refused line is skipped (parsed: False), never evaluated and never an error."""

import pytest

from backend.tools.math_check import MAX_INPUT_LENGTH, _equation_difference, _InvalidStep, check_steps


@pytest.mark.parametrize("line,reason", [
    (" = 2", "vide ou trop longue"),
    ("x = " + "1" * MAX_INPUT_LENGTH, "vide ou trop longue"),
    ("__import__('os') = 1", "caractère non pris en charge"),
    ("x = 2 % 3", "caractère non pris en charge"),
    ("2x = (", "syntaxe invalide"),
    ("x^100 = 1", "exposant non pris en charge"),
    ("x^x = 1", "exposant non pris en charge"),
    ("x^(1/2) = 3", "exposant non pris en charge"),
    ("x // 2 = 1", "opération non prise en charge"),
    ("x = 1 ou x = 2 ou x = 3 ou x = 4 ou x = 5", "trop d'alternatives"),
    ("x = 1 = 1", "un seul signe ="),
    ("2x + 1", "un seul signe ="),
])
def test_lines_it_refuses_to_read(line, reason):
    with pytest.raises(_InvalidStep, match=reason):
        _equation_difference(line)


def test_refused_lines_are_skipped_and_the_rest_still_checked():
    result = check_steps(["2x = 4", "x^100 = 1", "x // 2 = 1", "x = 2"])
    assert [step["parsed"] for step in result["steps"]] == [True, False, False, True]
    assert result["ok"] is True


def test_a_page_with_nothing_readable_says_so():
    result = check_steps(["x^x = 1", "%%%"])
    assert result["ok"] is False
    assert result["reason"] == "No readable equations were found."
    assert check_steps([])["reason"] == "No steps were provided."
    assert check_steps("2x = 4")["reason"] == "No steps were provided."


def test_number_only_lines_follow_the_equation_they_come_from():
    # x + 1 = x + 6 has no solution, so "1 = 6" is a correct next line; 2x = 2x holds for every x.
    assert check_steps(["x + 1 = x + 6", "1 = 6"])["ok"] is True
    assert check_steps(["2x = 2x", "0 = 0"])["ok"] is True
    wrong = check_steps(["2x = 2x", "0 = 1"])
    assert wrong["ok"] is False and wrong["first_wrong"] == 1


def test_dividing_by_zero_reads_as_a_line_with_no_real_solution():
    # sympy turns x/0 into complex infinity rather than raising: the line is read, and it does
    # not keep the solutions of the line before it, so it is flagged instead of crashing.
    result = check_steps(["2x = 4", "x/0 = 2"])
    assert result["ok"] is False
    assert result["first_wrong"] == 1
