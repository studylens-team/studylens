"""Pre-load "yesterday's" mistake before the demo.

Run from the repo root (uses DATABASE_PATH, default studylens.db):
    python scripts/seed_demo.py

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


def main(env_file: Path = ROOT / ".env") -> int:
    load_env(env_file)
    from backend.harness import memory  # after .env, so DATABASE_PATH is set

    with open(ROOT / "fixtures" / "demo" / "memory_seed.json", encoding="utf-8") as f:
        data = json.load(f)
    count = memory.seed(data)
    print(f"Seeded {count} record(s) for student {data['student_id']}.")
    return count


if __name__ == "__main__":
    main()
