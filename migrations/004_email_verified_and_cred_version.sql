-- 004_email_verified_and_cred_version.sql
-- Tracks email verification state and credential version to prevent OAuth pre-hijacking
-- and eliminate authentication TOCTOU races. Compatible with PostgreSQL 15+ and SQLite 3.35+.

ALTER TABLE users ADD COLUMN email_verified INTEGER NOT NULL DEFAULT 0;
ALTER TABLE users ADD COLUMN cred_version INTEGER NOT NULL DEFAULT 1;

-- Retroactive pre-hijack cleanup: any existing account already linked to OAuth whose
-- email was never verified has its pre-existing password invalidated and sessions revoked.
DELETE FROM sessions
WHERE user_id IN (
    SELECT u.id
    FROM users u
    JOIN oauth_identities oi ON oi.user_id = u.id
    WHERE u.email_verified = 0 AND u.password_hash LIKE 'pbkdf2_sha256$%'
);

UPDATE users
SET password_hash = 'oauth_only$migrated_' || id,
    email_verified = 1,
    cred_version = cred_version + 1
WHERE id IN (SELECT user_id FROM oauth_identities)
  AND email_verified = 0
  AND password_hash LIKE 'pbkdf2_sha256$%';

UPDATE users
SET email_verified = 1
WHERE id IN (SELECT user_id FROM oauth_identities)
  AND email_verified = 0;
