-- ClimateGuard AI Migration 001 (SQLite): Persistent Notification Storage

CREATE TABLE IF NOT EXISTS schema_migrations (
    version TEXT PRIMARY KEY,
    applied_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS notification_preferences (
    user_id TEXT PRIMARY KEY,
    hazard_types TEXT NOT NULL,
    districts TEXT NOT NULL,
    dsds TEXT NOT NULL,
    river_basins TEXT NOT NULL,
    preferred_language TEXT NOT NULL CHECK (preferred_language IN ('en', 'si', 'ta')),
    enabled_channels TEXT NOT NULL,
    explicit_external_opt_in INTEGER NOT NULL DEFAULT 0 CHECK (explicit_external_opt_in IN (0, 1)),
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS notification_subscriptions (
    subscription_id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    channel TEXT NOT NULL CHECK (channel IN ('in_app', 'email', 'web_push', 'whatsapp')),
    hazard_types TEXT NOT NULL,
    districts TEXT NOT NULL,
    river_basins TEXT NOT NULL,
    explicit_opt_in INTEGER NOT NULL DEFAULT 0 CHECK (explicit_opt_in IN (0, 1)),
    active INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0, 1)),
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
    warning_level TEXT,
    affected_areas TEXT NOT NULL,
    issued_timestamp TEXT NOT NULL,
    valid_until_timestamp TEXT,
    original_language TEXT NOT NULL,
    original_text TEXT,
    original_bulletin_url TEXT NOT NULL,
    retrieval_timestamp TEXT NOT NULL,
    source_provenance TEXT NOT NULL,
    verification_status TEXT NOT NULL,
    warning_status TEXT NOT NULL,
    material_hash TEXT NOT NULL,
    created_at TEXT NOT NULL,
    read INTEGER NOT NULL DEFAULT 0 CHECK (read IN (0, 1)),
    read_at TEXT,
    is_sample_fixture INTEGER NOT NULL DEFAULT 0 CHECK (is_sample_fixture IN (0, 1)),
    emergency_hotline TEXT NOT NULL,
    delivery_records TEXT NOT NULL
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
