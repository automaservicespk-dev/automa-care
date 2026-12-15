"""Version 6 adds local synthetic appointment notes."""
APPOINTMENT_SCHEMA = (
    """CREATE TABLE appointments (
        id TEXT PRIMARY KEY, profile_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
        nonce BLOB NOT NULL, ciphertext BLOB NOT NULL)""",
    "CREATE INDEX appointments_profile ON appointments(profile_id)",
    """CREATE TABLE appointment_consent (
        id TEXT PRIMARY KEY, owner TEXT NOT NULL REFERENCES accounts(id), profile_id TEXT NOT NULL,
        appointment_id TEXT NOT NULL, action TEXT NOT NULL CHECK(action IN ('grant','revoke')),
        version TEXT NOT NULL, recorded_at TEXT NOT NULL)""",
    "PRAGMA user_version=6",
)
