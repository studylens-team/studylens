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

    def test_one_shared_client_with_the_timeout_and_no_retries(self):
        with mock.patch.dict(os.environ, {"TOOL_TIMEOUT_S": "5", "OPENAI_API_KEY": "sk-test-not-real"}):
            importlib.reload(_openai)
            client = _openai.get_client()
        self.assertIs(_openai.get_client(), client)
        self.assertEqual(client.timeout, 5.0)
        self.assertEqual(client.max_retries, 0)

    def test_blank_model_names_use_the_defaults(self):
        with mock.patch.dict(os.environ, {"OPENAI_VISION_MODEL": " ", "OPENAI_CODEX_MODEL": ""}):
            importlib.reload(_openai)
        self.assertEqual(_openai.VISION_MODEL, "gpt-4o-mini")
        self.assertEqual(_openai.CODEX_MODEL, "gpt-5.3-codex")


if __name__ == "__main__":
    unittest.main()
