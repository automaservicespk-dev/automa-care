"""Preserve provider usage while admitting the opt-in Cloudflare selector."""
CLOUDFLARE_SCHEMA = (
    "ALTER TABLE ma_provider_usage RENAME TO ma_provider_usage_v11",
    """CREATE TABLE ma_provider_usage (
        profile_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
        day TEXT NOT NULL,
        provider TEXT NOT NULL CHECK(provider IN
            ('local-template','local-brief','local-llama','local-llama-backup','cloudflare-workers-ai')),
        calls INTEGER NOT NULL CHECK(calls >= 0), PRIMARY KEY(profile_id, day, provider))""",
    "INSERT INTO ma_provider_usage SELECT * FROM ma_provider_usage_v11",
    "DROP TABLE ma_provider_usage_v11",
    "PRAGMA user_version=12",
)
