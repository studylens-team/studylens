"""Run each real tool once on the demo inputs and print what came back.

For the morning, once there's an OpenAI key in .env:

    python scripts/smoke_real.py

It reads .env (values already set in the shell win), never prints the key, and keeps going
when one tool fails or answers with nothing, so one run shows which tools work and which model names need changing.
It runs the equation the pitch shows (DEMO.md, fixtures/demo/scenario.json): 3(x - 4) + 2 = 5x - 6.
The photo and the question come from fixtures/demo/inputs/ (photo.jpg, question.m4a) when
they're there; otherwise vision and speech-to-text are skipped and the scenario's text is used.
It also prints whether check_work gave an error_type, which the tutor's error grid uses.
"""

import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEMO = ROOT / "fixtures" / "demo"
INPUTS = DEMO / "inputs"


def load_env(path: Path) -> None:
    """Minimal .env reader: KEY=value lines, comments and blanks skipped, shell values kept."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key, value = key.strip(), value.strip().strip('"').strip("'")
        if value and key not in os.environ:
            os.environ[key] = value


def _is_empty(result) -> bool:
    """Blank text, or an exercise with no exercise text, counts as a failure (the harness agrees)."""
    if result is None or (isinstance(result, str) and not result.strip()):
        return True
    if isinstance(result, dict) and "exercise" in result:
        return not (isinstance(result["exercise"], str) and result["exercise"].strip())
    return False


def step(name, fn, *args):
    start = time.monotonic()
    try:
        result = fn(*args)
    except Exception as e:  # report and go on to the next tool
        print(f"FAIL  {name} ({time.monotonic() - start:.1f} s): {type(e).__name__}: {e}")
        return None
    if _is_empty(result):
        print(f"EMPTY {name} ({time.monotonic() - start:.1f} s): answered with nothing usable")
        return None
    print(f"OK    {name} ({time.monotonic() - start:.1f} s)")
    print("      " + json.dumps(result, ensure_ascii=False)[:400])
    return result


def main() -> int:
    load_env(ROOT / ".env")
    if not os.getenv("OPENAI_API_KEY"):
        print("No OPENAI_API_KEY in the shell or in .env, so nothing was called.")
        return 2
    sys.path.insert(0, str(ROOT))
    os.environ.setdefault("AUDIO_DIR", str(ROOT / "audio_out"))
    from backend.tools import _openai, real  # after .env, since model names are read on import

    print("Models: vision {}, stt {}, codex {}, tts {} ({})".format(
        _openai.VISION_MODEL, _openai.STT_MODEL, _openai.CODEX_MODEL, _openai.TTS_MODEL, _openai.TTS_VOICE))
    failures = 0

    scenario = json.loads((DEMO / "scenario.json").read_text(encoding="utf-8"))
    page, question = scenario["page"], scenario["transcript"]
    first = scenario["checks"][0]

    photo = INPUTS / "photo.jpg"
    if photo.exists():
        got = step("read_photo", real.read_photo, photo.read_bytes())
        failures += got is None
        page = got or page
    else:
        print("SKIP  read_photo: no fixtures/demo/inputs/photo.jpg yet, using the demo page text")

    audio = INPUTS / "question.m4a"
    if audio.exists():
        got = step("transcribe", real.transcribe, audio.read_bytes())
        failures += got is None
        question = got or question
    else:
        print("SKIP  transcribe: no fixtures/demo/inputs/question.m4a yet, using the demo question")

    found = step("check_work", real.check_work, page, question)
    failures += found is None
    if found:
        print("      error_type: " + (found.get("error_type") or "none (the server falls back on its word list)"))
    detected = {k: (found or {}).get(k) for k in ("concept", "mistake", "step")}
    hint = step("write_hint", real.write_hint, page, question, detected)
    failures += hint is None
    ex = step("new_exercise", real.new_exercise,
              detected["concept"] or first["concept"], detected["mistake"] or first["mistake"])
    failures += ex is None
    url = step("speak", real.speak, hint or scenario["hint"], "smoke")
    failures += url is None

    print(f"\n{failures} tool(s) failed." if failures else "\nAll tools answered.")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
