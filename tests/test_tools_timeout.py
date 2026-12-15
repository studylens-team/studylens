"""A blank or mistyped TOOL_TIMEOUT_S falls back to the default instead of breaking the tools on import."""

import os as _os

_os.environ.setdefault("TUTOR_LANGUAGE", "English")  # what tests/conftest.py does, for python -m unittest too

import importlib
import os
import unittest
from unittest import mock

from backend.tools import _openai


class ToolTimeoutTest(unittest.TestCase):
    def tearDown(self):
        importlib.reload(_openai)

    def test_blank_value_uses_default(self):
        with mock.patch.dict(os.environ, {"TOOL_TIMEOUT_S": "  "}):
            importlib.reload(_openai)
        self.assertEqual(_openai.TIMEOUT_S, 8.0)

    def test_set_value_is_used(self):
        with mock.patch.dict(os.environ, {"TOOL_TIMEOUT_S": "12.5"}):
            importlib.reload(_openai)
        self.assertEqual(_openai.TIMEOUT_S, 12.5)

    def test_a_typo_uses_the_default(self):
        for value in ("eight", "-3", "0", "nan", "inf", "1e9"):
            with mock.patch.dict(os.environ, {"TOOL_TIMEOUT_S": value}):
                importlib.reload(_openai)
            self.assertEqual(_openai.TIMEOUT_S, 8.0, value)

    def test_common_spellings_are_read(self):
        for value, expected in (("8s", 8.0), ("12,5", 12.5), (" 5 ", 5.0)):
            with mock.patch.dict(os.environ, {"TOOL_TIMEOUT_S": value}):
                importlib.reload(_openai)
            self.assertEqual(_openai.TIMEOUT_S, expected, value)


if __name__ == "__main__":
    unittest.main()
