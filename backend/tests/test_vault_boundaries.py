from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from app.profile_vault import ProfileVault


class VaultBoundaryTests(unittest.TestCase):
    def test_foreign_database_with_same_version_is_rejected(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "foreign.db"
            with closing(sqlite3.connect(path)) as con, con:
                con.execute("CREATE TABLE unrelated (value TEXT)")
                con.execute("DROP TABLE IF EXISTS circle_notification_consent")
                con.execute("DROP TABLE IF EXISTS circle_notification_schedules")
                con.execute("DROP TABLE IF EXISTS notification_consent")
                con.execute("DROP TABLE IF EXISTS notification_receipts")
                con.execute("DROP TABLE IF EXISTS notification_preferences")
                con.execute("DROP TABLE IF EXISTS wellness_checkins")
                con.execute("DROP TABLE IF EXISTS wellness_consent")
                con.execute("PRAGMA user_version=1")
            with self.assertRaises(ValueError):
                ProfileVault(path)
            with closing(sqlite3.connect(path)) as con:
                self.assertIsNotNone(con.execute("SELECT name FROM sqlite_master WHERE name='unrelated'").fetchone())

    def test_relative_paths_are_rejected(self):
        with self.assertRaises(ValueError):
            ProfileVault(Path("relative.db"))
