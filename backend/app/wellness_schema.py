WELLNESS_SCHEMA = (
    """CREATE TABLE wellness_checkins (
        profile_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
        day TEXT NOT NULL, nonce BLOB NOT NULL, ciphertext BLOB NOT NULL, PRIMARY KEY(profile_id, day))""",
    """CREATE TABLE wellness_consent (
        id TEXT PRIMARY KEY, owner TEXT NOT NULL REFERENCES accounts(id), profile_id TEXT NOT NULL,
        day TEXT NOT NULL, action TEXT NOT NULL CHECK(action IN ('grant','revoke')), recorded_at TEXT NOT NULL)""",
    "PRAGMA user_version=11",
)
