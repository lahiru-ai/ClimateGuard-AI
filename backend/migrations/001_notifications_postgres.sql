-- ClimateGuard AI Migration 001 (PostgreSQL / Supabase): Persistent Notification Storage

CREATE TABLE IF NOT EXISTS schema_migrations (
    version TEXT PRIMARY KEY,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS notification_preferences (
    user_id TEXT PRIMARY KEY,
    hazard_types JSONB NOT NULL,
    districts JSONB NOT NULL,
    dsds JSONB NOT NULL,
    river_basins JSONB NOT NULL,
    preferred_language TEXT NOT NULL CHECK (preferred_language IN ('en', 'si', 'ta')),
    enabled_channels JSONB NOT NULL,
    explicit_external_opt_in BOOLEAN NOT NULL DEFAULT FALSE,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS notification_subscriptions (
    subscription_id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    channel TEXT NOT NULL CHECK (channel IN ('in_app', 'email', 'web_push', 'whatsapp')),
    hazard_types JSONB NOT NULL,
    districts JSONB NOT NULL,
    river_basins JSONB NOT NULL,
    explicit_opt_in BOOLEAN NOT NULL DEFAULT FALSE,
    active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_notif_subs_user
    ON notification_subscriptions (user_id, created_at DESC);

CREATE TABLE IF NOT EXISTS notification_events (
    notification_id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    idempotency_key TEXT NOT NULL UNIQUE,
    category TEXT NOT NULL,
    warning_id TEXT NOT NULL,
    issuing_authority TEXT NOT NULL,
    hazard_type TEXT NOT NULL,
    official_warning_title TEXT NOT NULL,
    warning_level TEXT NULL,
    affected_areas JSONB NOT NULL,
    issued_timestamp TEXT NOT NULL,
    valid_until_timestamp TEXT NULL,
    original_language TEXT NOT NULL,
    original_text TEXT NULL,
    original_bulletin_url TEXT NOT NULL,
    retrieval_timestamp TEXT NOT NULL,
    source_provenance TEXT NOT NULL,
    verification_status TEXT NOT NULL,
    warning_status TEXT NOT NULL,
    material_hash TEXT NOT NULL,
    created_at TEXT NOT NULL,
    read BOOLEAN NOT NULL DEFAULT FALSE,
    read_at TEXT NULL,
    is_sample_fixture BOOLEAN NOT NULL DEFAULT FALSE,
    emergency_hotline TEXT NOT NULL,
    delivery_records JSONB NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_notif_events_user_created
    ON notification_events (user_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_notif_events_user_read
    ON notification_events (user_id, read);

CREATE TABLE IF NOT EXISTS notification_warning_state (
    user_id TEXT NOT NULL,
    warning_id TEXT NOT NULL,
    last_material_hash TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (user_id, warning_id)
);
