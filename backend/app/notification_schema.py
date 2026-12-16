NOTIFICATION_SCHEMA = (
    """CREATE TABLE notification_preferences (
        profile_id TEXT PRIMARY KEY REFERENCES profiles(id) ON DELETE CASCADE,
        nonce BLOB NOT NULL, ciphertext BLOB NOT NULL)""",
    """CREATE TABLE notification_receipts (
        profile_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
        event_id TEXT NOT NULL, PRIMARY KEY(profile_id, event_id))""",
    """CREATE TABLE notification_consent (
        id TEXT PRIMARY KEY, owner TEXT NOT NULL REFERENCES accounts(id), profile_id TEXT NOT NULL,
        action TEXT NOT NULL CHECK(action IN ('grant','revoke')), recorded_at TEXT NOT NULL)""",
    """CREATE TABLE circle_notification_schedules (
        share_id TEXT PRIMARY KEY REFERENCES circle_shares(id) ON DELETE CASCADE,
        time_utc TEXT NOT NULL, recipient_enabled INTEGER NOT NULL CHECK(recipient_enabled IN (0,1)),
        last_ack_day TEXT)""",
    """CREATE TABLE circle_notification_consent (
        id TEXT PRIMARY KEY, share_id TEXT NOT NULL, actor TEXT NOT NULL REFERENCES accounts(id),
        action TEXT NOT NULL CHECK(action IN ('grant','revoke')), recorded_at TEXT NOT NULL)""",
    "PRAGMA user_version=10",
)
