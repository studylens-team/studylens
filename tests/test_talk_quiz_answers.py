"""Answering a running QCM by voice: a lone letter, or a letter after lead-in words, is an answer.
Ordinary words that start with a, b, c or d ("d'accord", "a bit lost") are not, so they can't
record a wrong answer on an official QCM. Plus two date edge cases that used to crash."""

from datetime import date

import pytest

from orchestrator.talk import _quiz_choice, parse_date

STATE = {"questions": [{"options": ["2x", "x^2", "2", "x"]}], "index": 0}


@pytest.mark.parametrize("text,expected", [
    ("b", 1), ("a.", 0), ("d)", 3), ("c!", 2),
    ("the answer is c", 2), ("my answer is a", 0), ("i think it's b", 1), ("option d", 3),
    ("reponse c", 2), ("la reponse est d", 3), ("c'est la b", 1), ("c est la b", 1),
    ("je pense que c", 2), ("je dis a", 0),
    ("x^2", 1), ("x", 3),  # the option's own words
])
def test_answers_are_read(text, expected):
    assert _quiz_choice(text, STATE) == expected


@pytest.mark.parametrize("text", [
    "d'accord", "a bit lost", "a derivative is a slope", "c'est quoi une derivee",
    "but why", "do it for me", "b and c",
])
def test_ordinary_sentences_are_not_answers(text):
    assert _quiz_choice(text, STATE) is None


@pytest.mark.parametrize("text,today,expected", [
    ("exam on february 29", date(2028, 3, 1), None),  # 2029 has no 29 February: no crash
    ("examen le 29 fevrier", date(2027, 3, 1), date(2028, 2, 29)),  # next year is a leap year
    ("exam 29/02", date(2026, 12, 15), None),  # neither 2026 nor 2027 has one
    ("exam 29/02", date(2027, 1, 10), date(2028, 2, 29)),
    ("exam 29/02", date(2028, 1, 10), date(2028, 2, 29)),
    ("exam 29/02/2028", date(2026, 12, 15), date(2028, 2, 29)),
    ("exam on january 5th", date(2026, 12, 15), date(2027, 1, 5)),
])
def test_29_february_never_crashes(text, today, expected):
    assert parse_date(text, today) == expected
