"""Version 5 adds encrypted, explicitly consented local reminder records."""

REMINDER_SCHEMA = (
    """CREATE TABLE reminders (
        id TEXT PRIMARY KEY, profile_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
        nonce BLOB NOT NULL, ciphertext BLOB NOT NULL)""",
    "CREATE INDEX reminders_profile ON reminders(profile_id)",
    """CREATE TABLE reminder_marks (
        reminder_id TEXT NOT NULL REFERENCES reminders(id) ON DELETE CASCADE,
        day TEXT NOT NULL, nonce BLOB NOT NULL, ciphertext BLOB NOT NULL,
        PRIMARY KEY(reminder_id, day))""",
    """CREATE TABLE reminder_consent (
        id TEXT PRIMARY KEY, owner TEXT NOT NULL REFERENCES accounts(id), profile_id TEXT NOT NULL,
        reminder_id TEXT NOT NULL, action TEXT NOT NULL CHECK(action IN ('grant','revoke')),
        version TEXT NOT NULL, recorded_at TEXT NOT NULL)""",
    "PRAGMA user_version=5",
)
