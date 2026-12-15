"""Version 4 adds explicitly consented, encrypted synthetic snapshots."""
CIRCLE_SCHEMA = (
    """CREATE TABLE circle_shares (
        id TEXT PRIMARY KEY, profile_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
        owner TEXT NOT NULL REFERENCES accounts(id), recipient TEXT NOT NULL REFERENCES accounts(id),
        status TEXT NOT NULL CHECK(status IN ('pending','active','declined','revoked','expired')),
        nonce BLOB, ciphertext BLOB, key_hash BLOB, created_at TEXT NOT NULL, expires INTEGER NOT NULL)""",
    "CREATE INDEX circle_recipient ON circle_shares(recipient, status)",
    "CREATE INDEX circle_profile ON circle_shares(profile_id, owner)",
    """CREATE TABLE circle_events (
        id TEXT PRIMARY KEY, target TEXT NOT NULL REFERENCES accounts(id), share_id TEXT NOT NULL,
        kind TEXT NOT NULL CHECK(kind IN ('invited','accepted','declined','revoked','expired')),
        recorded_at TEXT NOT NULL)""",
    "CREATE INDEX circle_events_target ON circle_events(target, recorded_at)",
    """CREATE TABLE circle_audit (
        id TEXT PRIMARY KEY, owner TEXT NOT NULL REFERENCES accounts(id),
        recipient TEXT NOT NULL REFERENCES accounts(id), profile_id TEXT NOT NULL, share_id TEXT NOT NULL,
        action TEXT NOT NULL CHECK(action IN ('invited','accepted','declined','revoked','expired')),
        version TEXT NOT NULL, recorded_at TEXT NOT NULL)""",
    "CREATE INDEX circle_audit_owner ON circle_audit(owner, recorded_at)",
    "PRAGMA user_version=4",
)
