-- 001_core_schema.sql
-- Core user accounts, sessions, birth profiles, Palm Memory descriptors, and Home Vastu maps.
-- Compatible with both PostgreSQL 15+ and SQLite 3.35+.

CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    display_name TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'seeker',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    expires_at TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS profiles (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    relation TEXT NOT NULL DEFAULT 'self',
    birth_date TEXT NOT NULL,
    birth_time TEXT NOT NULL,
    city TEXT NOT NULL,
    tz REAL NOT NULL DEFAULT 5.5,
    lat REAL,
    lon REAL,
    ayanamsa TEXT NOT NULL DEFAULT 'lahiri',
    register_pref TEXT NOT NULL DEFAULT 'saral',
    focus_pref TEXT NOT NULL DEFAULT 'today',
    is_default INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS palm_records (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    profile_id TEXT,
    palm_id TEXT NOT NULL,
    label TEXT NOT NULL,
    side TEXT NOT NULL,
    dominant_hand TEXT NOT NULL DEFAULT 'right',
    consent_granted INTEGER NOT NULL DEFAULT 1,
    descriptor_json TEXT NOT NULL,
    features_json TEXT NOT NULL,
    history_json TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS vastu_maps (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    property_name TEXT NOT NULL,
    property_type TEXT NOT NULL DEFAULT 'Home',
    floor_label TEXT NOT NULL DEFAULT 'Ground Floor',
    north_offset REAL NOT NULL DEFAULT 0.0,
    items_json TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_sessions_user_id ON sessions(user_id);
CREATE INDEX IF NOT EXISTS idx_profiles_user_id ON profiles(user_id);
CREATE INDEX IF NOT EXISTS idx_palm_records_user_id ON palm_records(user_id);
CREATE INDEX IF NOT EXISTS idx_vastu_maps_user_id ON vastu_maps(user_id);
