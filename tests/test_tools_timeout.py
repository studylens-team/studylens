"""A blank TOOL_TIMEOUT_S falls back to the default instead of breaking the tools on import."""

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


if __name__ == "__main__":
    unittest.main()
