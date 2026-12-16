"""Version 9 admits the opt-in local inference provider to usage accounting."""
INFERENCE_SCHEMA = (
    "ALTER TABLE ma_provider_usage RENAME TO ma_provider_usage_v8",
    """CREATE TABLE ma_provider_usage (
        profile_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
        day TEXT NOT NULL, provider TEXT NOT NULL CHECK(provider IN ('local-template','local-brief','local-llama','local-llama-backup')),
        calls INTEGER NOT NULL CHECK(calls >= 0), PRIMARY KEY(profile_id, day, provider))""",
    "INSERT INTO ma_provider_usage SELECT * FROM ma_provider_usage_v8",
    "DROP TABLE ma_provider_usage_v8",
    "PRAGMA user_version=9",
)
