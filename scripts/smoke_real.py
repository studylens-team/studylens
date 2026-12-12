"""Run each real tool once on the demo inputs and print what came back.

For the morning, once there's an OpenAI key in .env:

    python scripts/smoke_real.py

It reads .env (values already set in the shell win), never prints the key, and keeps going
when one tool fails or answers with nothing, so one run shows which tools work and which model names need changing.
It runs the equation the pitch shows (DEMO.md, fixtures/demo/scenario.json): 3(x - 4) + 2 = 5x - 6.
The photo and the question come from fixtures/demo/inputs/ (photo.jpg, question.m4a) when
they're there; otherwise vision and speech-to-text are skipped and the scenario's text is used.
It also prints whether check_work gave an error_type, which the tutor's error grid uses.

Before filming the pitch video, check its moments against the real models:

    python scripts/smoke_real.py --video

It sends the sheet as it stands in shots 3, 4 and 5 of the video script (the wrong distribution,
the sign mistake 3x - 5x = -6 - 10, the correct answer) to check_work and write_hint, and says
for each whether the answer matches what the shot needs. For shot 7 it reads fixtures/demo/inputs/blurry.jpg when
it's there (a photo of the sheet taken far away or in low light) and expects it to come back
unreadable.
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


EQUATION = "Exercise: solve 3(x - 4) + 2 = 5x - 6\n"

# The sheet in each video shot, what the student says, and what the shot needs back
# (script in PITCH.md, 17:01 version: shot 4 is a new sign mistake the tutor raises on its own).
VIDEO_MOMENTS = [
    ("shot 3, wrong distribution", EQUATION + "Step 1: 3x - 4 + 2 = 5x - 6", "I'm stuck.",
     {"correct": False, "error_type": "method"}),
    ("shot 4, new mistake after a silence", EQUATION + "Step 1: 3x - 12 + 2 = 5x - 6\n"
     "Step 2: 3x - 10 = 5x - 6\nStep 3: 3x - 5x = -6 - 10", "",
     {"correct": False}),
    ("shot 5, solved", EQUATION + "Step 1: 3x - 12 + 2 = 5x - 6\nStep 2: 3x - 10 = 5x - 6\n"
     "Step 3: 3x - 5x = -6 + 10\nStep 4: -2x = 4\nStep 5: x = -2", "Is that right?",
     {"correct": True}),
]


def check_moment(real, name, page, question, wanted) -> bool:
    """One video moment: check_work, then a hint when there's a mistake. True when it fits the shot."""
    print(f"\n== {name}")
    found = step("check_work", real.check_work, page, question)
    if not found:
        return False
    got = {"correct": bool(found.get("correct")), "error_type": found.get("error_type")}
    misses = [f"{k} is {got[k]!r}, the shot needs {v!r}" for k, v in wanted.items() if got[k] != v]
    if not got["correct"]:
        print("      error_type: " + (got["error_type"] or "none (the server falls back on its word list)"))
        detected = {k: found.get(k) for k in ("concept", "mistake", "step")}
        if step("write_hint", real.write_hint, page, question, detected) is None:
            misses.append("no hint came back")
    print("FITS  the shot" if not misses else "DIFF  " + "; ".join(misses))
    return not misses


def video(real) -> int:
    """Run the video moments. Returns how many don't fit their shot."""
    misses = sum(not check_moment(real, *m) for m in VIDEO_MOMENTS)
    print("\n== shot 7, unreadable sheet")
    blurry = INPUTS / "blurry.jpg"
    if not blurry.exists():
        print("SKIP  no fixtures/demo/inputs/blurry.jpg yet (a photo of the sheet, far away or dim)")
    else:
        try:
            text = real.read_photo(blurry.read_bytes())
        except ValueError:
            print("FITS  the shot: vision said it can't read the page, so the tutor asks for a sharp photo")
        except Exception as e:
            print(f"FAIL  read_photo: {type(e).__name__}: {e}")
            misses += 1
        else:
            print("DIFF  vision read the page, so the tutor won't ask for a sharp photo. Take it blurrier.")
            print("      " + json.dumps(text, ensure_ascii=False)[:200])
            misses += 1
    print(f"\n{misses} moment(s) don't fit the script yet." if misses else "\nEvery moment fits the script.")
    return 1 if misses else 0


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    load_env(ROOT / ".env")
    if not os.getenv("OPENAI_API_KEY"):
        print("No OPENAI_API_KEY in the shell or in .env, so nothing was called.")
        return 2
    sys.path.insert(0, str(ROOT))
    os.environ.setdefault("AUDIO_DIR", str(ROOT / "audio_out"))
    from backend.tools import _openai, real  # after .env, since model names are read on import

    print("Models: vision {}, stt {}, codex {}, tts {} ({})".format(
        _openai.VISION_MODEL, _openai.STT_MODEL, _openai.CODEX_MODEL, _openai.TTS_MODEL, _openai.TTS_VOICE))
    if "--video" in argv:
        return video(real)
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
