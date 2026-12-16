"""Version 7 tracks successful local adapter calls per profile and UTC day."""
PROVIDER_SCHEMA = (
    """CREATE TABLE ma_provider_usage (
        profile_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
        day TEXT NOT NULL, provider TEXT NOT NULL CHECK(provider IN ('local-template','local-brief')),
        calls INTEGER NOT NULL CHECK(calls >= 0), PRIMARY KEY(profile_id, day, provider))""",
    """INSERT INTO ma_provider_usage SELECT profile_id, day, 'local-template', calls FROM ma_daily_usage""",
    "PRAGMA user_version=7",
)
