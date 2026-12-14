#!/usr/bin/env python
"""Migrate a StudyForge SQLite database to the P0 schema.

Usage:
    python forge_scripts/migrate_db.py --db PATH --dry-run   # works on a temp copy only
    python forge_scripts/migrate_db.py --db PATH             # backup, then migrate in place

A real run first writes ``<db dir>/backups/<stem>-<UTC timestamp>.db`` using the
sqlite3 online backup API.  ``--dry-run`` never writes to PATH.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sqlite3
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import create_engine  # noqa: E402

from app.migrations import run_migrations_with_summary  # noqa: E402

WATCHED = {
    "quizzes": ("id", ["mode", "progress_claimed"]),
    "quiz_attempts": ("id", ["attempt_kind", "xp", "percentage"]),
    "generated_ds_blancs": ("id", ["mode", "progress_claimed"]),
    "ds_blanc_attempts": ("id", ["attempt_kind", "session_id", "xp", "percentage"]),
    "modules": ("id", ["mastery_score"]),
}


def snapshot(path: Path) -> dict[str, dict[int, dict]]:
    con = sqlite3.connect(path)
    try:
        result: dict[str, dict[int, dict]] = {}
        for table, (key, wanted) in WATCHED.items():
            existing = {row[1] for row in con.execute(f"PRAGMA table_info({table})")}
            if not existing:
                continue
            cols = [c for c in wanted if c in existing]
            rows = con.execute(f"SELECT {', '.join([key] + cols)} FROM {table} ORDER BY {key}").fetchall()
            result[table] = {r[0]: dict(zip(cols, r[1:])) for r in rows}
        return result
    finally:
        con.close()


def print_diff(before: dict, after: dict) -> None:
    for table, rows in after.items():
        changed = []
        for key, new in rows.items():
            old = before.get(table, {}).get(key, {})
            delta = {c: (old.get(c, "<absent>"), v) for c, v in new.items() if old.get(c, "<absent>") != v}
            if delta:
                changed.append((key, delta))
        print(f"  {table}: {len(changed)} of {len(rows)} rows changed")
        for key, delta in changed:
            print(f"    id={key}: " + ", ".join(f"{c}: {o!r} -> {n!r}" for c, (o, n) in delta.items()))


def migrate(path: Path) -> dict:
    engine = create_engine(f"sqlite:///{path}")
    try:
        applied, summaries = run_migrations_with_summary(engine)
    finally:
        engine.dispose()
    return {"applied": applied, "summaries": summaries}


def backup(path: Path) -> Path:
    target_dir = path.parent / "backups"
    target_dir.mkdir(exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    target = target_dir / f"{path.stem}-{stamp}.db"
    src = sqlite3.connect(path)
    dst = sqlite3.connect(target)
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()
    return target


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--db", required=True, type=Path, help="SQLite database file")
    parser.add_argument("--dry-run", action="store_true", help="migrate a temp copy; never write to --db")
    args = parser.parse_args()
    path: Path = args.db.resolve()
    if not path.is_file():
        print(f"Database not found: {path}", file=sys.stderr)
        return 2

    if args.dry_run:
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp) / path.name
            src = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
            dst = sqlite3.connect(copy)
            try:
                src.backup(dst)
            finally:
                dst.close()
                src.close()
            before = snapshot(copy)
            outcome = migrate(copy)
            after = snapshot(copy)
        print(f"DRY RUN on a temporary copy of {path} (original untouched)")
    else:
        backup_path = backup(path)
        print(f"Backup written: {backup_path}")
        before = snapshot(path)
        outcome = migrate(path)
        after = snapshot(path)
        print(f"Migrated: {path}")

    print("Applied migrations:", outcome["applied"] or "none (already up to date)")
    print(json.dumps(outcome["summaries"], indent=2, default=str))
    print("Affected rows (before -> after):")
    print_diff(before, after)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
