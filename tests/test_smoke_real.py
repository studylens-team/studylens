"""scripts/smoke_real.py with a fake OpenAI client: no network, no SDK, no real key.

Run from the repo root: python -m unittest discover -s tests -v
"""

import importlib.util
import io
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from backend.tools import _openai
from tests.test_tools_real import FakeClient

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "smoke_real.py"
spec = importlib.util.spec_from_file_location("smoke_real", SCRIPT)
smoke = importlib.util.module_from_spec(spec)
spec.loader.exec_module(smoke)


class SmokeRealTest(unittest.TestCase):
    def run_main(self, env):
        out = io.StringIO()
        with mock.patch.dict(os.environ, env, clear=False), redirect_stdout(out):
            code = smoke.main()
        return code, out.getvalue()

    def test_without_key_calls_nothing(self):
        with mock.patch.object(smoke, "load_env"), mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("OPENAI_API_KEY", None)
            out = io.StringIO()
            with redirect_stdout(out):
                code = smoke.main()
        self.assertEqual(code, 2)
        self.assertIn("nothing was called", out.getvalue())

    def test_runs_every_tool_and_never_prints_the_key(self):
        client = FakeClient('{"concept": "derivatives", "mistake": "product rule forgotten", "step": 2, '
                            '"correct": false, "explanation": "e", "hint": "Which rule fits a product?", '
                            '"exercise": "Differentiate x^3 * cos(x).", "expected_answer": "a"}')
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(_openai, "get_client", return_value=client), \
                mock.patch.object(smoke, "load_env"):
            code, out = self.run_main({"OPENAI_API_KEY": "sk-test-secret", "AUDIO_DIR": tmp})
        self.assertEqual(code, 0, out)
        for name in ("check_work", "write_hint", "new_exercise", "speak"):
            self.assertIn(f"OK    {name}", out)
        self.assertNotIn("sk-test-secret", out)

    def test_one_failing_tool_is_reported_and_the_rest_still_run(self):
        client = FakeClient("no json here")
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(_openai, "get_client", return_value=client), \
                mock.patch.object(smoke, "load_env"):
            code, out = self.run_main({"OPENAI_API_KEY": "sk-test", "AUDIO_DIR": tmp})
        self.assertEqual(code, 1)
        self.assertIn("FAIL  check_work", out)
        self.assertIn("OK    speak", out)

    def test_blank_results_count_as_failures(self):
        client = FakeClient('{"concept": "derivatives", "mistake": "product rule forgotten", "step": 2, '
                            '"correct": false, "explanation": "e", "hint": "  ", "exercise": ""}')
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(_openai, "get_client", return_value=client), \
                mock.patch.object(smoke, "load_env"):
            code, out = self.run_main({"OPENAI_API_KEY": "sk-test", "AUDIO_DIR": tmp})
        self.assertEqual(code, 1)
        self.assertIn("EMPTY new_exercise", out)
        self.assertIn("OK    check_work", out)

    def test_uses_the_equation_scenario_and_shows_error_type(self):
        seen = []
        client = FakeClient('{"concept": "linear equations", "mistake": "slip", "step": "2", "correct": false, '
                            '"explanation": "e", "error_type": "inattention", "hint": "h", '
                            '"exercise": "Solve 2(x + 1) = 8.", "expected_answer": "3"}')
        create = client.responses.create
        client.responses.create = lambda **kw: (seen.append(kw["input"]), create(**kw))[1]
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(_openai, "get_client", return_value=client), \
                mock.patch.object(smoke, "load_env"):
            code, out = self.run_main({"OPENAI_API_KEY": "sk-test", "AUDIO_DIR": tmp})
        self.assertEqual(code, 0, out)
        self.assertIn("3(x - 4) + 2 = 5x - 6", seen[0])
        self.assertIn("error_type: inattention", out)

    def test_load_env_keeps_shell_values_and_skips_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            env_file = Path(tmp) / ".env"
            env_file.write_text("# c\nSMOKE_A=from_file\nSMOKE_B=\nSMOKE_C='quoted'\n", encoding="utf-8")
            with mock.patch.dict(os.environ, {"SMOKE_A": "from_shell"}, clear=False):
                smoke.load_env(env_file)
                self.assertEqual(os.environ["SMOKE_A"], "from_shell")
                self.assertNotIn("SMOKE_B", os.environ)
                self.assertEqual(os.environ["SMOKE_C"], "quoted")
