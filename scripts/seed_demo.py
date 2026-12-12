"""Pre-load "yesterday's" mistake before the demo.

Run from the repo root (uses DATABASE_PATH, default studylens.db):
    python scripts/seed_demo.py            # the habit part of the demo (fixtures/demo/memory_seed.json)
    python scripts/seed_demo.py --recall   # also one past mistake in French for the "Rappel : ..."
                                           # at the start of a live session (fixtures/demo/recall_seed.json,
                                           # DEMO ONLY: never for a real student)

Reads .env first, like backend/main.py and scripts/smoke_real.py, so a DATABASE_PATH set there
is the same file the server uses. A value already set in the shell wins.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from smoke_real import load_env  # noqa: E402


def main(env_file: Path = ROOT / ".env", recall: bool = False) -> int:
    load_env(env_file)
    from backend.harness import memory  # after .env, so DATABASE_PATH is set

    count = 0
    for name in ("memory_seed.json", "recall_seed.json") if recall else ("memory_seed.json",):
        with open(ROOT / "fixtures" / "demo" / name, encoding="utf-8") as f:
            data = json.load(f)
        added = memory.seed(data)
        print(f"Seeded {added} record(s) for student {data['student_id']} ({name}).")
        count += added
    return count


if __name__ == "__main__":
    main(recall="--recall" in sys.argv[1:])
