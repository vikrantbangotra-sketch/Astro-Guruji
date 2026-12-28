-- 002_acharya_platform.sql
-- Acharya Console, Admin approvals, weekly availability scheduler, and scoped consultations.
-- Compatible with both PostgreSQL 15+ and SQLite 3.35+.

CREATE TABLE IF NOT EXISTS acharya_profiles (
    user_id TEXT PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    display_name TEXT NOT NULL,
    bio TEXT NOT NULL DEFAULT '',
    specialties_json TEXT NOT NULL DEFAULT '[]',
    languages_json TEXT NOT NULL DEFAULT '["English","Hindi"]',
    experience_yrs INTEGER NOT NULL DEFAULT 0,
    verification_status TEXT NOT NULL DEFAULT 'pending',
    availability_status TEXT NOT NULL DEFAULT 'offline',
    slot_duration_min INTEGER NOT NULL DEFAULT 15,
    last_seen_at TEXT,
    fcm_token TEXT,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS acharya_availability (
    id TEXT PRIMARY KEY,
    acharya_user_id TEXT NOT NULL REFERENCES acharya_profiles(user_id) ON DELETE CASCADE,
    day_of_week INTEGER NOT NULL,
    start_time TEXT NOT NULL,
    end_time TEXT NOT NULL,
    enabled INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS consultations (
    id TEXT PRIMARY KEY,
    seeker_user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    assigned_acharya_id TEXT REFERENCES acharya_profiles(user_id) ON DELETE SET NULL,
    routing_mode TEXT NOT NULL DEFAULT 'queue',
    channel TEXT NOT NULL DEFAULT 'question',
    status TEXT NOT NULL DEFAULT 'open',
    slot_start_utc TEXT,
    slot_end_utc TEXT,
    question_text TEXT NOT NULL,
    consent_json TEXT NOT NULL,
    shared_snapshot_json TEXT NOT NULL,
    ai_draft_json TEXT,
    acharya_reply TEXT,
    livekit_room TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    closed_at TEXT
);

CREATE INDEX IF NOT EXISTS idx_acharya_avail_user ON acharya_availability(acharya_user_id);
CREATE INDEX IF NOT EXISTS idx_consult_seeker ON consultations(seeker_user_id);
CREATE INDEX IF NOT EXISTS idx_consult_acharya ON consultations(assigned_acharya_id);
CREATE INDEX IF NOT EXISTS idx_consult_status ON consultations(status);
CREATE UNIQUE INDEX IF NOT EXISTS idx_consult_slot_lock
    ON consultations(assigned_acharya_id, slot_start_utc)
    WHERE assigned_acharya_id IS NOT NULL
      AND slot_start_utc IS NOT NULL
      AND status IN ('scheduled', 'in_call');
