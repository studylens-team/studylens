"""Check that a POST /ask response matches contracts/ask.json.

Standard library only, no server needed. Run from the repo root:

    python -m unittest discover -s tests -v

`check_response(data)` is meant to be reused later on a real /ask reply
(for example with USE_MOCKS=1). It covers the JSON Schema keywords the
contract uses today: type, required, properties and enum.
"""

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONTRACT = ROOT / "contracts" / "ask.json"
EXAMPLE = ROOT / "tests" / "examples" / "ask_response.json"

_TYPES = {
    "string": lambda v: isinstance(v, str),
    "boolean": lambda v: isinstance(v, bool),
    "object": lambda v: isinstance(v, dict),
    "array": lambda v: isinstance(v, list),
    "null": lambda v: v is None,
    "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
    "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
}


def response_schema():
    with open(CONTRACT, encoding="utf-8") as f:
        return json.load(f)["response"]


def _errors(value, schema, path):
    errors = []
    expected = schema.get("type")
    if expected is not None:
        allowed = expected if isinstance(expected, list) else [expected]
        if not any(_TYPES[t](value) for t in allowed):
            errors.append(f"{path}: expected {' or '.join(allowed)}, got {type(value).__name__}")
            return errors
    if "enum" in schema and value not in schema["enum"]:
        errors.append(f"{path}: {value!r} not in {schema['enum']}")
    if isinstance(value, dict):
        for key in schema.get("required", []):
            if key not in value:
                errors.append(f"{path}: missing required field '{key}'")
        for key, sub in schema.get("properties", {}).items():
            if key in value:
                errors.extend(_errors(value[key], sub, f"{path}.{key}"))
    return errors


def check_response(data):
    """Return a list of problems; an empty list means the response fits the contract."""
    return _errors(data, response_schema(), "response")


class AskContractTest(unittest.TestCase):
    def setUp(self):
        with open(EXAMPLE, encoding="utf-8") as f:
            self.example = json.load(f)

    def test_example_response_matches_contract(self):
        self.assertEqual(check_response(self.example), [])

    def test_fallback_response_with_error_matches_contract(self):
        fallback = dict(self.example, reply_audio_url=None, memory_updated=False,
                        detected={"concept": None, "mistake": None, "step": None},
                        reply_text="I couldn't see the page clearly, can you hold it closer?",
                        error="vision_timeout")
        self.assertEqual(check_response(fallback), [])

    def test_missing_field_is_caught(self):
        broken = dict(self.example)
        del broken["reply_text"]
        self.assertTrue(check_response(broken))

    def test_wrong_type_is_caught(self):
        broken = dict(self.example, memory_updated="yes")
        self.assertTrue(check_response(broken))


if __name__ == "__main__":
    unittest.main()
