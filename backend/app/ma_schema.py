"""Version 2 additions to the local Care database."""

MA_SCHEMA = (
    """CREATE TABLE ma_threads (
        id TEXT PRIMARY KEY, profile_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
        nonce BLOB NOT NULL, ciphertext BLOB NOT NULL, created_at TEXT NOT NULL)""",
    "CREATE INDEX ma_threads_profile ON ma_threads(profile_id)",
    """CREATE TABLE ma_messages (
        id TEXT PRIMARY KEY, thread_id TEXT NOT NULL REFERENCES ma_threads(id) ON DELETE CASCADE,
        sequence INTEGER NOT NULL, role TEXT NOT NULL CHECK(role IN ('user','assistant')),
        nonce BLOB NOT NULL, ciphertext BLOB NOT NULL, UNIQUE(thread_id, sequence))""",
    """CREATE TABLE ma_memories (
        id TEXT PRIMARY KEY, profile_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
        nonce BLOB NOT NULL, ciphertext BLOB NOT NULL, created_at TEXT NOT NULL)""",
    "CREATE INDEX ma_memories_profile ON ma_memories(profile_id)",
    """CREATE TABLE ma_consent_events (
        id TEXT PRIMARY KEY, owner TEXT NOT NULL REFERENCES accounts(id), profile_id TEXT NOT NULL,
        item_id TEXT NOT NULL, kind TEXT NOT NULL CHECK(kind IN ('thread','memory')),
        action TEXT NOT NULL CHECK(action IN ('grant','revoke')), version TEXT NOT NULL,
        recorded_at TEXT NOT NULL)""",
    "CREATE INDEX ma_consent_scope ON ma_consent_events(owner, profile_id)",
    "PRAGMA user_version=2",
)
