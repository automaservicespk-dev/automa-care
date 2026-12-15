"""Version 3 adds persistent per-profile UTC usage limits."""
USAGE_SCHEMA = (
    """CREATE TABLE ma_daily_usage (
        profile_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
        day TEXT NOT NULL, calls INTEGER NOT NULL CHECK(calls >= 0),
        PRIMARY KEY(profile_id, day))""",
    "PRAGMA user_version=3",
)
