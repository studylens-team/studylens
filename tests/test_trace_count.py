"""Counts in the Harness trace read naturally: "1 line", "3 lines", "1 ligne lue", "0 ligne lue"."""

import pytest

from backend.harness import trace


@pytest.mark.parametrize("args,expected", [
    ((1, "line"), "1 line"),
    ((0, "line"), "0 lines"),
    ((3, "line"), "3 lines"),
    ((1, "ligne lue", True, "lignes lues"), "1 ligne lue"),
    ((0, "ligne lue", True, "lignes lues"), "0 ligne lue"),
    ((4, "ligne lue", True, "lignes lues"), "4 lignes lues"),
    ((2, "passage", True), "2 passages"),
])
def test_count(args, expected):
    assert trace.count(*args) == expected


def test_read_photo_summary():
    assert trace.summarize("read_photo", "2x + 3 = 7") == "read 1 line: 2x + 3 = 7"
    assert trace.summarize("read_photo", "2x + 3 = 7\n2x = 4", "fr") == "2 lignes lues : 2x + 3 = 7"
