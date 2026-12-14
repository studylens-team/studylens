"""scripts/seed_demo.py reads DATABASE_PATH from .env, and a shell value wins."""

import os
import sqlite3
from contextlib import closing
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import seed_demo  # noqa: E402


def _rows(db: Path) -> int:
    with closing(sqlite3.connect(db)) as con:
        return con.execute("SELECT COUNT(*) FROM mistakes").fetchone()[0]


class SeedDemoEnvTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.env = {k: v for k, v in os.environ.items() if k != "DATABASE_PATH"}

    def test_database_path_from_env_file(self):
        db = self.tmp / "from_env.db"
        env_file = self.tmp / ".env"
        env_file.write_text(f"# demo\nDATABASE_PATH={db}\nOPENAI_API_KEY=\n", encoding="utf-8")
        with mock.patch.dict(os.environ, self.env, clear=True):
            seed_demo.main(env_file)
        self.assertGreater(_rows(db), 0)

    def test_shell_value_wins(self):
        shell_db, file_db = self.tmp / "shell.db", self.tmp / "file.db"
        env_file = self.tmp / ".env"
        env_file.write_text(f"DATABASE_PATH={file_db}\n", encoding="utf-8")
        with mock.patch.dict(os.environ, {**self.env, "DATABASE_PATH": str(shell_db)}, clear=True):
            seed_demo.main(env_file)
        self.assertGreater(_rows(shell_db), 0)
        self.assertFalse(file_db.exists())


if __name__ == "__main__":
    unittest.main()
