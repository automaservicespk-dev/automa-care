"""Version 8 adds encrypted, explicitly reviewed synthetic reports."""
REPORT_SCHEMA = (
    """CREATE TABLE reports (
        id TEXT PRIMARY KEY, profile_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
        nonce BLOB NOT NULL, ciphertext BLOB NOT NULL, created_at TEXT NOT NULL)""",
    """CREATE TABLE report_consent (
        id TEXT PRIMARY KEY, owner TEXT NOT NULL REFERENCES accounts(id), profile_id TEXT NOT NULL,
        report_id TEXT NOT NULL, action TEXT NOT NULL CHECK(action IN ('grant','revoke')),
        version TEXT NOT NULL, recorded_at TEXT NOT NULL)""",
    "PRAGMA user_version=8",
)
