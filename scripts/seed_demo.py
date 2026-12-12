"""Pre-load "yesterday's" mistake before the demo.

Run from the repo root (uses DATABASE_PATH, default studylens.db):
    python scripts/seed_demo.py
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend.harness import memory  # noqa: E402

with open(ROOT / "fixtures" / "demo" / "memory_seed.json", encoding="utf-8") as f:
    data = json.load(f)
print(f"Seeded {memory.seed(data)} record(s) for student {data['student_id']}.")
