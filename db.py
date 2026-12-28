#!/usr/bin/env python3
"""
db.py - Dual-driver pooled persistence, versioned SQL migrations, authentication,
multi-profile sync, and Acharya consultation platform data layer for Gajkesari.

Supports:
  - PostgreSQL (via psycopg_pool + psycopg v3) when DATABASE_URL is postgres:// or postgresql://
  - SQLite WAL (data/gajkesari.db or GAJKESARI_DB_PATH) when DATABASE_URL is unset

Security model:
  - Passwords hashed with stdlib PBKDF2-HMAC-SHA256 (260,000 iterations, 16-byte random salt)
  - Session tokens generated with secrets.token_urlsafe(32), stored only as SHA-256 hashes
  - Strict user_id / role scoping on every query
  - Palm Memory & Consultation snapshots NEVER store raw palm images
  - Scoped consultation snapshots auto-wipe (`{}`) when a session is closed (DPDP Act 2023)
"""

import contextlib
import datetime as dt
import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
import threading
import uuid

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
MIGRATIONS_DIR = os.path.join(ROOT_DIR, "migrations")
PBKDF2_ITERATIONS = 260000
SESSION_TTL_DAYS = 30
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_RAW_IMAGE_KEYS = {"image", "data_url", "enhanced_preview", "raw_image", "photo", "base64"}

_init_lock = threading.Lock()
_initialized_target = None
_pg_pool = None
_pg_pool_url = None


def _now_iso():
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()


def _expires_iso(days=SESSION_TTL_DAYS):
    return (dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=days)).replace(microsecond=0).isoformat()


def _database_url():
    return (os.environ.get("DATABASE_URL") or "").strip()


def _is_production():
    return (os.environ.get("APP_ENV") or "").strip().lower() == "production"


def _is_postgres():
    url = _database_url().lower()
    return url.startswith("postgres://") or url.startswith("postgresql://")


def _normalize_pg_url(url):
    if url.startswith("postgres://"):
        return "postgresql://" + url[len("postgres://"):]
    return url


def _sqlite_path():
    return os.environ.get("GAJKESARI_DB_PATH") or os.path.join(ROOT_DIR, "data", "gajkesari.db")


def get_backend_name():
    return "postgres" if _is_postgres() else "sqlite"


def get_pool_status():
    return "active" if (_pg_pool is not None and _is_postgres()) else "direct"


def _target_signature():
    if _is_postgres():
        return "pg:" + _database_url()
    return "sqlite:" + _sqlite_path()


def _adapt_sql(sql):
    if _is_postgres():
        return sql.replace("?", "%s")
    return sql


def _admin_email_set():
    raw = os.environ.get("ADMIN_EMAILS") or ""
    return {x.strip().lower() for x in raw.split(",") if x.strip()}


def is_admin_email(email):
    return str(email or "").strip().lower() in _admin_email_set()


def _get_pg_pool(url):
    global _pg_pool, _pg_pool_url
    norm = _normalize_pg_url(url)
    if _pg_pool is not None and _pg_pool_url == norm:
        return _pg_pool
    try:
        from psycopg_pool import ConnectionPool
        from psycopg.rows import dict_row
        _pg_pool = ConnectionPool(
            conninfo=norm,
            min_size=1,
            max_size=int(os.environ.get("DB_POOL_MAX", "10")),
            timeout=10.0,
            max_lifetime=1800.0,
            max_idle=300.0,
            kwargs={"row_factory": dict_row},
            open=True,
        )
        _pg_pool_url = norm
        return _pg_pool
    except Exception:
        return None


def close_pool():
    """Gracefully close the PostgreSQL connection pool during server shutdown."""
    global _pg_pool, _pg_pool_url
    if _pg_pool is not None:
        try:
            _pg_pool.close()
        except Exception:
            pass
        _pg_pool = None
        _pg_pool_url = None


def check_db_ready():
    """Lightweight readiness probe executing SELECT 1 against active DB."""
    _ensure_ready()
    with _db_conn() as conn:
        row = _exec(conn, "SELECT 1 AS ok").fetchone()
    return row is not None


@contextlib.contextmanager
def _db_conn():
    if _is_postgres():
        url = _database_url()
        pool = _get_pg_pool(url)
        if pool is not None:
            with pool.connection() as conn:
                try:
                    yield conn
                except Exception:
                    try:
                        conn.rollback()
                    except Exception:
                        pass
                    raise
            return
        import psycopg
        from psycopg.rows import dict_row
        conn = psycopg.connect(_normalize_pg_url(url), row_factory=dict_row)
        try:
            yield conn
        except Exception:
            try:
                conn.rollback()
            except Exception:
                pass
            raise
        finally:
            conn.close()
        return

    if _is_production():
        raise RuntimeError(
            "DATABASE_URL (PostgreSQL) is required when APP_ENV=production; refusing container-local SQLite fallback."
        )

    db_path = _sqlite_path()
    os.makedirs(os.path.dirname(os.path.abspath(db_path)), exist_ok=True)
    conn = sqlite3.connect(db_path, timeout=15.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout = 15000")
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        conn.execute("PRAGMA journal_mode = WAL")
    except sqlite3.OperationalError:
        pass
    try:
        yield conn
    except Exception:
        try:
            conn.rollback()
        except Exception:
            pass
        raise
    finally:
        conn.close()


def _exec(conn, sql, params=()):
    return conn.execute(_adapt_sql(sql), params)


def _row_to_dict(row):
    if row is None:
        return None
    return dict(row)


def _hash_password(password):
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt.hex()}${digest.hex()}"


def _verify_password(password, stored_hash):
    try:
        scheme, iter_s, salt_hex, digest_hex = str(stored_hash).split("$", 3)
        if scheme != "pbkdf2_sha256":
            return False
        iterations = int(iter_s)
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(digest_hex)
    except Exception:
        return False
    actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return hmac.compare_digest(actual, expected)


def _hash_token(raw_token):
    return hashlib.sha256(str(raw_token).encode("utf-8")).hexdigest()


def _validate_email(email):
    e = str(email or "").strip().lower()
    if not e or len(e) > 254 or not _EMAIL_RE.match(e):
        raise ValueError("Please provide a valid email address.")
    return e


def _safe_json_loads(raw, default):
    if isinstance(raw, (list, dict)):
        return raw
    try:
        return json.loads(raw) if raw else default
    except Exception:
        return default


_IMAGE_DATA_RE = re.compile(r"data\s*:\s*image/", re.I)
_IMAGE_B64_PREFIXES = ("/9j/", "iVBORw0KGgo", "UklGR", "R0lGOD")


def _strip_raw_images(obj):
    if isinstance(obj, dict):
        return {k: _strip_raw_images(v) for k, v in obj.items() if str(k).lower() not in _RAW_IMAGE_KEYS}
    if isinstance(obj, list):
        return [_strip_raw_images(item) for item in obj]
    if isinstance(obj, str):
        s = obj.strip()
        if _IMAGE_DATA_RE.search(s) or (len(s) > 120 and s.startswith(_IMAGE_B64_PREFIXES)):
            return ""
    return obj


def _has_raw_image(obj):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if str(k).lower() in _RAW_IMAGE_KEYS and v:
                return True
            if _has_raw_image(v):
                return True
    elif isinstance(obj, list):
        for item in obj:
            if _has_raw_image(item):
                return True
    elif isinstance(obj, str):
        s = obj.strip()
        if _IMAGE_DATA_RE.search(s):
            return True
        if len(s) > 120 and s.startswith(_IMAGE_B64_PREFIXES):
            return True
    return False


def _split_sql_statements(sql_text):
    """Split a migration SQL script into executable statements, ignoring line comments."""
    lines = [ln for ln in sql_text.splitlines() if not ln.strip().startswith("--")]
    cleaned = "\n".join(lines)
    return [stmt.strip() for stmt in cleaned.split(";") if stmt.strip()]


def _ensure_users_role_column(conn):
    if _is_postgres():
        _exec(conn, "ALTER TABLE users ADD COLUMN IF NOT EXISTS role TEXT NOT NULL DEFAULT 'seeker'")
    else:
        cols = [r["name"] for r in conn.execute("PRAGMA table_info(users)").fetchall()]
        if "role" not in cols:
            conn.execute("ALTER TABLE users ADD COLUMN role TEXT NOT NULL DEFAULT 'seeker'")


def _ensure_users_security_columns(conn):
    if _is_postgres():
        _exec(conn, "ALTER TABLE users ADD COLUMN IF NOT EXISTS email_verified INTEGER NOT NULL DEFAULT 0")
        _exec(conn, "ALTER TABLE users ADD COLUMN IF NOT EXISTS cred_version INTEGER NOT NULL DEFAULT 1")
    else:
        cols = [r["name"] for r in conn.execute("PRAGMA table_info(users)").fetchall()]
        if "email_verified" not in cols:
            conn.execute("ALTER TABLE users ADD COLUMN email_verified INTEGER NOT NULL DEFAULT 0")
        if "cred_version" not in cols:
            conn.execute("ALTER TABLE users ADD COLUMN cred_version INTEGER NOT NULL DEFAULT 1")


_MIGRATION_LOCK_KEY = 742918273


def init_db(force=False):
    global _initialized_target
    target = _target_signature()
    if not force and _initialized_target == target:
        return
    with _init_lock:
        if not force and _initialized_target == target:
            return
        with _db_conn() as conn:
            if _is_postgres():
                _exec(conn, "SET LOCAL lock_timeout = '10s'")
                _exec(conn, f"SELECT pg_advisory_xact_lock({_MIGRATION_LOCK_KEY})")
            _exec(
                conn,
                """
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    version TEXT PRIMARY KEY,
                    applied_at TEXT NOT NULL
                )
                """,
            )
            if not _is_postgres():
                conn.commit()
            applied_rows = _exec(conn, "SELECT version FROM schema_migrations").fetchall()
            applied = {_row_to_dict(r)["version"] for r in applied_rows}

            if os.path.isdir(MIGRATIONS_DIR):
                for fname in sorted(os.listdir(MIGRATIONS_DIR)):
                    if not fname.endswith(".sql"):
                        continue
                    version = fname[:-4]
                    if version in applied:
                        continue
                    fpath = os.path.join(MIGRATIONS_DIR, fname)
                    with open(fpath, "r", encoding="utf-8") as fp:
                        sql_text = fp.read()
                    for stmt in _split_sql_statements(sql_text):
                        _exec(conn, stmt)
                    _ensure_users_role_column(conn)
                    _exec(
                        conn,
                        "INSERT INTO schema_migrations (version, applied_at) VALUES (?, ?) ON CONFLICT(version) DO NOTHING",
                        (version, _now_iso()),
                    )
                    if not _is_postgres():
                        conn.commit()
            else:
                raise RuntimeError(f"Migrations directory missing: {MIGRATIONS_DIR}")
            # Double check security columns on legacy databases
            _ensure_users_role_column(conn)
            _ensure_users_security_columns(conn)
            conn.commit()
        _initialized_target = target


def list_applied_migrations():
    _ensure_ready()
    with _db_conn() as conn:
        rows = _exec(conn, "SELECT version, applied_at FROM schema_migrations ORDER BY version ASC").fetchall()
    return [_row_to_dict(r) for r in rows]


def _ensure_ready():
    if _initialized_target != _target_signature():
        init_db()


def _public_user(row):
    d = _row_to_dict(row)
    if not d:
        return None
    role = str(d.get("role") or "seeker").lower()
    email = d["email"]
    adm = role == "admin"
    return {
        "id": d["id"],
        "email": email,
        "display_name": d["display_name"],
        "role": role,
        "is_admin": adm,
        "email_verified": bool(d.get("email_verified", 0)),
        "created_at": d["created_at"],
    }


def create_user(email, password, display_name="", role="seeker"):
    _ensure_ready()
    norm_email = _validate_email(email)
    pwd = str(password or "")
    if len(pwd) < 8:
        raise ValueError("Password must be at least 8 characters long.")
    if len(pwd) > 200:
        raise ValueError("Password is too long.")
    if role not in ("seeker", "acharya", "admin"):
        role = "seeker"
    name = (str(display_name or "").strip() or norm_email.split("@")[0])[:80]
    uid = "usr_" + uuid.uuid4().hex
    now = _now_iso()
    pwd_hash = _hash_password(pwd)

    with _db_conn() as conn:
        existing = _exec(conn, "SELECT id FROM users WHERE email = ?", (norm_email,)).fetchone()
        if existing:
            raise ValueError("An account with this email already exists.")
        _exec(
            conn,
            "INSERT INTO users (id, email, password_hash, display_name, role, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (uid, norm_email, pwd_hash, name, role, now),
        )
        conn.commit()
    return _public_user({"id": uid, "email": norm_email, "display_name": name, "role": role, "created_at": now})


def authenticate_user(email, password):
    _ensure_ready()
    try:
        norm_email = _validate_email(email)
    except ValueError:
        return None
    pwd = str(password or "")
    if not pwd:
        return None
    with _db_conn() as conn:
        row = _exec(conn, "SELECT * FROM users WHERE email = ?", (norm_email,)).fetchone()
    d = _row_to_dict(row)
    if not d or not _verify_password(pwd, d["password_hash"]):
        return None
    return _public_user(d)


def authenticate_and_create_session(email, password):
    """
    Atomically verify credentials and mint a session only if cred_version and password_hash
    did not change between PBKDF2 verification and session insertion (eliminates TOCTOU race
    against concurrent OAuth pre-hijack invalidation or password/role revocation).
    Returns (public_user, raw_token, expires_at) or (None, None, None).
    """
    _ensure_ready()
    try:
        norm_email = _validate_email(email)
    except ValueError:
        return None, None, None
    pwd = str(password or "")
    if not pwd:
        return None, None, None
    with _db_conn() as conn:
        row = _exec(conn, "SELECT * FROM users WHERE email = ?", (norm_email,)).fetchone()
    d = _row_to_dict(row)
    if not d or not _verify_password(pwd, d["password_hash"]):
        return None, None, None

    expected_ver = int(d.get("cred_version") or 1)
    expected_hash = d["password_hash"]
    raw_token = secrets.token_urlsafe(32)
    t_hash = _hash_token(raw_token)
    now = _now_iso()
    exp = _expires_iso(SESSION_TTL_DAYS)

    with _db_conn() as conn:
        if _is_postgres():
            fresh = _exec(
                conn,
                "SELECT * FROM users WHERE id = ? FOR SHARE",
                (d["id"],),
            ).fetchone()
        else:
            conn.execute("BEGIN IMMEDIATE")
            fresh = _exec(conn, "SELECT * FROM users WHERE id = ?", (d["id"],)).fetchone()
        fd = _row_to_dict(fresh)
        if not fd or int(fd.get("cred_version") or 1) != expected_ver or fd["password_hash"] != expected_hash:
            conn.rollback()
            return None, None, None
        _exec(conn, "DELETE FROM sessions WHERE expires_at < ?", (now,))
        _exec(
            conn,
            "INSERT INTO sessions (token_hash, user_id, expires_at, created_at) VALUES (?, ?, ?, ?)",
            (t_hash, fd["id"], exp, now),
        )
        conn.commit()
    return _public_user(fd), raw_token, exp


def upsert_oauth_user(provider, provider_sub, email, display_name="", avatar_url=""):
    """Sign in or safely link/create a user from a verified external OAuth identity (e.g. Google)."""
    _ensure_ready()
    prov = str(provider or "").strip().lower()
    sub = str(provider_sub or "").strip()
    if prov not in ("google", "apple") or not sub or len(sub) > 255:
        raise ValueError("Invalid OAuth identity.")
    norm_email = _validate_email(email)
    name = (str(display_name or "").strip() or norm_email.split("@")[0])[:80]
    avatar = str(avatar_url or "").strip()[:500]
    if avatar and not (avatar.startswith("https://") or avatar.startswith("http://")):
        avatar = ""
    now = _now_iso()

    def _invalidate_unverified_password(conn, user_dict):
        """Prevent OAuth pre-hijack: invalidate any unverified password and revoke all prior sessions."""
        uid_inner = user_dict["id"]
        is_verified = bool(user_dict.get("email_verified", 0))
        pwd_hash = str(user_dict.get("password_hash") or "")
        if not is_verified:
            new_unusable = f"oauth_only${secrets.token_hex(32)}" if pwd_hash.startswith("pbkdf2_sha256$") else pwd_hash
            _exec(
                conn,
                "UPDATE users SET password_hash = ?, email_verified = 1, cred_version = cred_version + 1 WHERE id = ?",
                (new_unusable, uid_inner),
            )
            if pwd_hash.startswith("pbkdf2_sha256$"):
                _exec(conn, "DELETE FROM sessions WHERE user_id = ?", (uid_inner,))
            user_dict["email_verified"] = 1
            user_dict["password_hash"] = new_unusable

    with _db_conn() as conn:
        ident = _exec(
            conn,
            "SELECT user_id FROM oauth_identities WHERE provider = ? AND provider_sub = ?",
            (prov, sub),
        ).fetchone()
        if ident:
            uid = _row_to_dict(ident)["user_id"]
            if avatar:
                _exec(
                    conn,
                    "UPDATE oauth_identities SET email = ?, avatar_url = ? WHERE provider = ? AND provider_sub = ?",
                    (norm_email, avatar, prov, sub),
                )
            u_row = _exec(conn, "SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
            if u_row:
                u_dict = _row_to_dict(u_row)
                _invalidate_unverified_password(conn, u_dict)
                conn.commit()
                return _public_user(u_dict)
            conn.commit()

        existing = _exec(conn, "SELECT * FROM users WHERE email = ?", (norm_email,)).fetchone()
        if existing:
            u_dict = _row_to_dict(existing)
            uid = u_dict["id"]
            # Immutable ownership: never reassign an existing (provider, provider_sub) to a different user_id
            _exec(
                conn,
                """
                INSERT INTO oauth_identities (provider, provider_sub, user_id, email, avatar_url, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(provider, provider_sub) DO NOTHING
                """,
                (prov, sub, uid, norm_email, avatar, now),
            )
            owner_check = _exec(
                conn,
                "SELECT user_id FROM oauth_identities WHERE provider = ? AND provider_sub = ?",
                (prov, sub),
            ).fetchone()
            if not owner_check or _row_to_dict(owner_check)["user_id"] != uid:
                conn.rollback()
                raise ValueError("This OAuth identity is already linked to a different account.")
            _invalidate_unverified_password(conn, u_dict)
            conn.commit()
            return _public_user(u_dict)

        uid = "usr_" + uuid.uuid4().hex
        unusable_pwd_hash = f"oauth_only${secrets.token_hex(32)}"
        _exec(
            conn,
            "INSERT INTO users (id, email, password_hash, display_name, role, email_verified, cred_version, created_at) VALUES (?, ?, ?, ?, ?, 1, 1, ?)",
            (uid, norm_email, unusable_pwd_hash, name, "seeker", now),
        )
        _exec(
            conn,
            "INSERT INTO oauth_identities (provider, provider_sub, user_id, email, avatar_url, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (prov, sub, uid, norm_email, avatar, now),
        )
        conn.commit()
    return _public_user({"id": uid, "email": norm_email, "display_name": name, "role": "seeker", "email_verified": 1, "created_at": now})


def list_oauth_identities(user_id):
    _ensure_ready()
    with _db_conn() as conn:
        rows = _exec(
            conn,
            "SELECT provider, email, created_at FROM oauth_identities WHERE user_id = ? ORDER BY created_at ASC",
            (user_id,),
        ).fetchall()
    return [_row_to_dict(r) for r in rows]


def create_session(user_id):
    _ensure_ready()
    raw_token = secrets.token_urlsafe(32)
    t_hash = _hash_token(raw_token)
    now = _now_iso()
    exp = _expires_iso(SESSION_TTL_DAYS)
    with _db_conn() as conn:
        _exec(conn, "DELETE FROM sessions WHERE expires_at < ?", (now,))
        _exec(
            conn,
            "INSERT INTO sessions (token_hash, user_id, expires_at, created_at) VALUES (?, ?, ?, ?)",
            (t_hash, user_id, exp, now),
        )
        conn.commit()
    return raw_token, exp


def get_user_by_session(raw_token):
    _ensure_ready()
    if not raw_token:
        return None
    t_hash = _hash_token(raw_token)
    now = _now_iso()
    with _db_conn() as conn:
        row = _exec(
            conn,
            """
            SELECT u.id, u.email, u.display_name, u.role, u.email_verified, u.created_at, s.expires_at
            FROM sessions s
            JOIN users u ON u.id = s.user_id
            WHERE s.token_hash = ?
            """,
            (t_hash,),
        ).fetchone()
        d = _row_to_dict(row)
        if not d:
            return None
        if str(d["expires_at"]) < now:
            _exec(conn, "DELETE FROM sessions WHERE token_hash = ?", (t_hash,))
            conn.commit()
            return None
    return _public_user(d)


def revoke_session(raw_token):
    _ensure_ready()
    if not raw_token:
        return
    t_hash = _hash_token(raw_token)
    with _db_conn() as conn:
        _exec(conn, "DELETE FROM sessions WHERE token_hash = ?", (t_hash,))
        conn.commit()


# ----------------------------- Profiles CRUD -----------------------------

def _format_profile(row):
    d = _row_to_dict(row)
    return {
        "id": d["id"],
        "name": d["name"],
        "relation": d["relation"],
        "date": d["birth_date"],
        "time": d["birth_time"],
        "city": d["city"],
        "tz": float(d["tz"]),
        "lat": float(d["lat"]) if d["lat"] is not None else None,
        "lon": float(d["lon"]) if d["lon"] is not None else None,
        "ayanamsa": d["ayanamsa"],
        "register_pref": d["register_pref"],
        "focus_pref": d["focus_pref"],
        "is_default": bool(d["is_default"]),
        "updated_at": d["updated_at"],
    }


def list_profiles(user_id):
    _ensure_ready()
    with _db_conn() as conn:
        rows = _exec(
            conn,
            "SELECT * FROM profiles WHERE user_id = ? ORDER BY is_default DESC, updated_at DESC",
            (user_id,),
        ).fetchall()
    return [_format_profile(r) for r in rows]


def upsert_profile(user_id, payload):
    _ensure_ready()
    if not isinstance(payload, dict):
        raise ValueError("Profile payload must be an object.")
    birth_date = str(payload.get("date") or payload.get("birth_date") or "").strip()
    birth_time = str(payload.get("time") or payload.get("birth_time") or "").strip()
    if not birth_date or not birth_time:
        raise ValueError("Birth date and birth time are required.")
    name = (str(payload.get("name") or "Seeker").strip() or "Seeker")[:80]
    relation = (str(payload.get("relation") or "self").strip().lower() or "self")[:32]
    city = (str(payload.get("city") or "Delhi").strip() or "Delhi")[:80]
    try:
        tz = float(payload.get("tz", 5.5))
    except (TypeError, ValueError):
        tz = 5.5
    lat = payload.get("lat")
    lon = payload.get("lon")
    lat_val = float(lat) if lat not in (None, "") else None
    lon_val = float(lon) if lon not in (None, "") else None
    ayanamsa = str(payload.get("ayanamsa") or "lahiri").strip().lower()[:24] or "lahiri"
    register_pref = str(payload.get("register_pref") or payload.get("register") or "saral").strip().lower()[:16] or "saral"
    focus_pref = str(payload.get("focus_pref") or payload.get("focus") or "today").strip().lower()[:24] or "today"
    is_default = 1 if payload.get("is_default") else 0
    pid = str(payload.get("id") or "").strip()
    if not pid or len(pid) > 64:
        pid = "prf_" + uuid.uuid4().hex[:16]
    now = _now_iso()

    with _db_conn() as conn:
        owner_row = _exec(conn, "SELECT user_id FROM profiles WHERE id = ?", (pid,)).fetchone()
        if owner_row and _row_to_dict(owner_row)["user_id"] != user_id:
            pid = "prf_" + uuid.uuid4().hex[:16]

        count_row = _exec(conn, "SELECT COUNT(*) AS cnt FROM profiles WHERE user_id = ?", (user_id,)).fetchone()
        if _row_to_dict(count_row)["cnt"] == 0:
            is_default = 1
        if is_default:
            _exec(conn, "UPDATE profiles SET is_default = 0 WHERE user_id = ?", (user_id,))

        _exec(
            conn,
            """
            INSERT INTO profiles (
                id, user_id, name, relation, birth_date, birth_time, city,
                tz, lat, lon, ayanamsa, register_pref, focus_pref, is_default, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                name = excluded.name,
                relation = excluded.relation,
                birth_date = excluded.birth_date,
                birth_time = excluded.birth_time,
                city = excluded.city,
                tz = excluded.tz,
                lat = excluded.lat,
                lon = excluded.lon,
                ayanamsa = excluded.ayanamsa,
                register_pref = excluded.register_pref,
                focus_pref = excluded.focus_pref,
                is_default = excluded.is_default,
                updated_at = excluded.updated_at
            """,
            (
                pid, user_id, name, relation, birth_date, birth_time, city,
                tz, lat_val, lon_val, ayanamsa, register_pref, focus_pref, is_default, now,
            ),
        )
        row = _exec(conn, "SELECT * FROM profiles WHERE id = ? AND user_id = ?", (pid, user_id)).fetchone()
        conn.commit()
    return _format_profile(row)


def delete_profile(user_id, profile_id):
    _ensure_ready()
    with _db_conn() as conn:
        cur = _exec(conn, "DELETE FROM profiles WHERE id = ? AND user_id = ?", (profile_id, user_id))
        deleted = cur.rowcount > 0
        if deleted:
            rem = _exec(
                conn,
                "SELECT id FROM profiles WHERE user_id = ? ORDER BY is_default DESC, updated_at DESC LIMIT 1",
                (user_id,),
            ).fetchone()
            if rem:
                _exec(conn, "UPDATE profiles SET is_default = 1 WHERE id = ? AND user_id = ?", (_row_to_dict(rem)["id"], user_id))
        conn.commit()
    return deleted


# ----------------------------- Palm Records CRUD -----------------------------

def _format_palm(row):
    d = _row_to_dict(row)
    return {
        "id": d["id"],
        "profile_id": d["profile_id"],
        "palm_id": d["palm_id"],
        "label": d["label"],
        "side": d["side"],
        "dominant_hand": d["dominant_hand"],
        "consent_granted": bool(d["consent_granted"]),
        "descriptor": _safe_json_loads(d["descriptor_json"], []),
        "features": _safe_json_loads(d["features_json"], {}),
        "history": _safe_json_loads(d["history_json"], []),
        "updated_at": d["updated_at"],
    }


def list_palm_records(user_id):
    _ensure_ready()
    with _db_conn() as conn:
        rows = _exec(conn, "SELECT * FROM palm_records WHERE user_id = ? ORDER BY updated_at DESC", (user_id,)).fetchall()
    return [_format_palm(r) for r in rows]


def upsert_palm_record(user_id, payload):
    _ensure_ready()
    if not isinstance(payload, dict):
        raise ValueError("Palm record payload must be an object.")
    if _has_raw_image(payload):
        raise ValueError("Raw palm images are never stored on the server. Send only non-reversible descriptors.")
    palm_id = (str(payload.get("palm_id") or payload.get("signature_hash") or "").strip())[:64]
    if not palm_id:
        raise ValueError("palm_id is required.")
    label = (str(payload.get("label") or palm_id).strip() or palm_id)[:80]
    side = (str(payload.get("side") or "unknown").strip().lower() or "unknown")[:16]
    dominant_hand = (str(payload.get("dominant_hand") or "right").strip().lower() or "right")[:16]
    if payload.get("consent_granted") is not True:
        raise ValueError("Explicit affirmative consent (consent_granted: true) is required to store Palm Memory.")
    consent_granted = 1
    profile_id = str(payload.get("profile_id") or "").strip()[:64] or None
    descriptor = payload.get("descriptor") if isinstance(payload.get("descriptor"), list) else []
    features = _strip_raw_images(payload.get("features") or payload.get("summary") or {})
    history = _strip_raw_images(payload.get("history") if isinstance(payload.get("history"), list) else [])

    rec_id = str(payload.get("id") or "").strip()
    if not rec_id or len(rec_id) > 64:
        rec_id = "plm_" + hashlib.sha256(f"{user_id}:{palm_id}".encode("utf-8")).hexdigest()[:16]
    now = _now_iso()

    with _db_conn() as conn:
        owner_row = _exec(conn, "SELECT user_id FROM palm_records WHERE id = ?", (rec_id,)).fetchone()
        if owner_row and _row_to_dict(owner_row)["user_id"] != user_id:
            rec_id = "plm_" + uuid.uuid4().hex[:16]
        _exec(
            conn,
            """
            INSERT INTO palm_records (
                id, user_id, profile_id, palm_id, label, side, dominant_hand,
                consent_granted, descriptor_json, features_json, history_json, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                profile_id = excluded.profile_id,
                palm_id = excluded.palm_id,
                label = excluded.label,
                side = excluded.side,
                dominant_hand = excluded.dominant_hand,
                consent_granted = excluded.consent_granted,
                descriptor_json = excluded.descriptor_json,
                features_json = excluded.features_json,
                history_json = excluded.history_json,
                updated_at = excluded.updated_at
            """,
            (
                rec_id, user_id, profile_id, palm_id, label, side, dominant_hand,
                consent_granted, json.dumps(descriptor), json.dumps(features), json.dumps(history), now,
            ),
        )
        row = _exec(conn, "SELECT * FROM palm_records WHERE id = ? AND user_id = ?", (rec_id, user_id)).fetchone()
        conn.commit()
    return _format_palm(row)


def delete_palm_record(user_id, record_id):
    _ensure_ready()
    with _db_conn() as conn:
        cur = _exec(conn, "DELETE FROM palm_records WHERE (id = ? OR palm_id = ?) AND user_id = ?", (record_id, record_id, user_id))
        conn.commit()
        return cur.rowcount > 0


# ----------------------------- Vastu Maps CRUD -----------------------------

def _format_vastu_map(row):
    d = _row_to_dict(row)
    return {
        "id": d["id"],
        "property_name": d["property_name"],
        "property_type": d["property_type"],
        "floor_label": d["floor_label"],
        "north_offset": float(d["north_offset"]),
        "items": _safe_json_loads(d["items_json"], []),
        "updated_at": d["updated_at"],
    }


def list_vastu_maps(user_id):
    _ensure_ready()
    with _db_conn() as conn:
        rows = _exec(conn, "SELECT * FROM vastu_maps WHERE user_id = ? ORDER BY updated_at DESC", (user_id,)).fetchall()
    return [_format_vastu_map(r) for r in rows]


def upsert_vastu_map(user_id, payload):
    _ensure_ready()
    if not isinstance(payload, dict):
        raise ValueError("Vastu map payload must be an object.")
    prop_type = (str(payload.get("property_type") or "Home").strip() or "Home")[:40]
    floor_label = (str(payload.get("floor_label") or "Ground Floor").strip() or "Ground Floor")[:40]
    prop_name = (str(payload.get("property_name") or f"{prop_type} · {floor_label}").strip())[:80]
    try:
        north_offset = float(payload.get("north_offset", 0.0))
    except (TypeError, ValueError):
        north_offset = 0.0
    items = payload.get("items") if isinstance(payload.get("items"), list) else []

    map_id = str(payload.get("id") or "").strip()
    if not map_id or len(map_id) > 64:
        slug = re.sub(r"[^a-z0-9]+", "_", f"{prop_type}_{floor_label}".lower()).strip("_") or "home"
        map_id = "vst_" + hashlib.sha256(f"{user_id}:{slug}".encode("utf-8")).hexdigest()[:16]
    now = _now_iso()

    with _db_conn() as conn:
        owner_row = _exec(conn, "SELECT user_id FROM vastu_maps WHERE id = ?", (map_id,)).fetchone()
        if owner_row and _row_to_dict(owner_row)["user_id"] != user_id:
            map_id = "vst_" + uuid.uuid4().hex[:16]
        _exec(
            conn,
            """
            INSERT INTO vastu_maps (
                id, user_id, property_name, property_type, floor_label, north_offset, items_json, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                property_name = excluded.property_name,
                property_type = excluded.property_type,
                floor_label = excluded.floor_label,
                north_offset = excluded.north_offset,
                items_json = excluded.items_json,
                updated_at = excluded.updated_at
            """,
            (map_id, user_id, prop_name, prop_type, floor_label, north_offset, json.dumps(items), now),
        )
        row = _exec(conn, "SELECT * FROM vastu_maps WHERE id = ? AND user_id = ?", (map_id, user_id)).fetchone()
        conn.commit()
    return _format_vastu_map(row)


def delete_vastu_map(user_id, map_id):
    _ensure_ready()
    with _db_conn() as conn:
        cur = _exec(conn, "DELETE FROM vastu_maps WHERE id = ? AND user_id = ?", (map_id, user_id))
        conn.commit()
        return cur.rowcount > 0


# ----------------------------- Acharya Profiles, Scheduler & Consultations -----------------------------

def _format_acharya(row):
    d = _row_to_dict(row)
    if not d:
        return None
    return {
        "user_id": d["user_id"],
        "display_name": d["display_name"],
        "email": d.get("email"),
        "bio": d.get("bio") or "",
        "specialties": _safe_json_loads(d.get("specialties_json"), []),
        "languages": _safe_json_loads(d.get("languages_json"), ["English", "Hindi"]),
        "experience_yrs": int(d.get("experience_yrs") or 0),
        "verification_status": d["verification_status"],
        "availability_status": d["availability_status"],
        "slot_duration_min": int(d.get("slot_duration_min") or 15),
        "last_seen_at": d.get("last_seen_at"),
        "fcm_token": d.get("fcm_token"),
        "updated_at": d["updated_at"],
    }


def apply_acharya(user_id, payload):
    _ensure_ready()
    display_name = (str(payload.get("display_name") or "Acharya").strip() or "Acharya")[:80]
    bio = (str(payload.get("bio") or "").strip())[:600]
    specs = payload.get("specialties") or []
    if isinstance(specs, str):
        specs = [x.strip() for x in specs.split(",") if x.strip()]
    langs = payload.get("languages") or ["English", "Hindi"]
    if isinstance(langs, str):
        langs = [x.strip() for x in langs.split(",") if x.strip()]
    try:
        exp = max(0, min(80, int(payload.get("experience_yrs", 0))))
    except (TypeError, ValueError):
        exp = 0
    slot_min = 30 if int(payload.get("slot_duration_min") or 15) >= 30 else 15
    now = _now_iso()

    with _db_conn() as conn:
        _exec(conn, "UPDATE users SET role = 'acharya' WHERE id = ? AND role = 'seeker'", (user_id,))
        existing = _exec(conn, "SELECT verification_status FROM acharya_profiles WHERE user_id = ?", (user_id,)).fetchone()
        if existing:
            _exec(
                conn,
                """
                UPDATE acharya_profiles
                SET display_name = ?, bio = ?, specialties_json = ?, languages_json = ?,
                    experience_yrs = ?, slot_duration_min = ?, updated_at = ?
                WHERE user_id = ?
                """,
                (display_name, bio, json.dumps(specs), json.dumps(langs), exp, slot_min, now, user_id),
            )
        else:
            _exec(
                conn,
                """
                INSERT INTO acharya_profiles (
                    user_id, display_name, bio, specialties_json, languages_json,
                    experience_yrs, verification_status, availability_status, slot_duration_min, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, 'pending', 'offline', ?, ?)
                """,
                (user_id, display_name, bio, json.dumps(specs), json.dumps(langs), exp, slot_min, now),
            )
        row = _exec(
            conn,
            "SELECT a.*, u.email FROM acharya_profiles a JOIN users u ON u.id = a.user_id WHERE a.user_id = ?",
            (user_id,),
        ).fetchone()
        conn.commit()
    return _format_acharya(row)


def get_acharya_profile(user_id):
    _ensure_ready()
    with _db_conn() as conn:
        row = _exec(
            conn,
            "SELECT a.*, u.email FROM acharya_profiles a JOIN users u ON u.id = a.user_id WHERE a.user_id = ?",
            (user_id,),
        ).fetchone()
    return _format_acharya(row)


def list_all_acharyas_admin():
    _ensure_ready()
    with _db_conn() as conn:
        rows = _exec(
            conn,
            "SELECT a.*, u.email FROM acharya_profiles a JOIN users u ON u.id = a.user_id ORDER BY a.updated_at DESC",
        ).fetchall()
    return [_format_acharya(r) for r in rows]


def set_acharya_verification(acharya_user_id, status):
    _ensure_ready()
    if status not in ("pending", "approved", "suspended"):
        raise ValueError("Invalid verification status.")
    now = _now_iso()
    with _db_conn() as conn:
        _exec(
            conn,
            "UPDATE acharya_profiles SET verification_status = ?, updated_at = ? WHERE user_id = ?",
            (status, now, acharya_user_id),
        )
        if status == "suspended":
            _exec(
                conn,
                "UPDATE acharya_profiles SET availability_status = 'offline' WHERE user_id = ?",
                (acharya_user_id,),
            )
        row = _exec(
            conn,
            "SELECT a.*, u.email FROM acharya_profiles a JOIN users u ON u.id = a.user_id WHERE a.user_id = ?",
            (acharya_user_id,),
        ).fetchone()
        conn.commit()
    return _format_acharya(row)


def heartbeat_acharya(acharya_user_id, availability_status="online", fcm_token=None):
    _ensure_ready()
    if availability_status not in ("online", "busy", "offline"):
        availability_status = "online"
    now = _now_iso()
    with _db_conn() as conn:
        if fcm_token:
            _exec(
                conn,
                """
                UPDATE acharya_profiles
                SET availability_status = ?, last_seen_at = ?, fcm_token = ?, updated_at = ?
                WHERE user_id = ?
                """,
                (availability_status, now, str(fcm_token)[:512], now, acharya_user_id),
            )
        else:
            _exec(
                conn,
                """
                UPDATE acharya_profiles
                SET availability_status = ?, last_seen_at = ?, updated_at = ?
                WHERE user_id = ?
                """,
                (availability_status, now, now, acharya_user_id),
            )
        row = _exec(
            conn,
            "SELECT a.*, u.email FROM acharya_profiles a JOIN users u ON u.id = a.user_id WHERE a.user_id = ?",
            (acharya_user_id,),
        ).fetchone()
        conn.commit()
    return _format_acharya(row)


def get_public_acharyas():
    _ensure_ready()
    import acharya_service as acs
    with _db_conn() as conn:
        rows = _exec(
            conn,
            "SELECT a.* FROM acharya_profiles a WHERE a.verification_status = 'approved' ORDER BY a.experience_yrs DESC, a.display_name ASC",
        ).fetchall()
    out = []
    online_count = 0
    for r in rows:
        item = _format_acharya(r)
        is_on = acs.is_acharya_online(item)
        if is_on:
            online_count += 1
        out.append({
            "user_id": item["user_id"],
            "display_name": item["display_name"],
            "bio": item["bio"],
            "specialties": item["specialties"],
            "languages": item["languages"],
            "experience_yrs": item["experience_yrs"],
            "slot_duration_min": item["slot_duration_min"],
            "status": "online" if is_on else (item["availability_status"] if item["availability_status"] == "busy" else "offline"),
        })
    return {"acharyas": out, "online_count": online_count}


def get_acharya_schedule(acharya_user_id):
    _ensure_ready()
    with _db_conn() as conn:
        rows = _exec(
            conn,
            "SELECT * FROM acharya_availability WHERE acharya_user_id = ? ORDER BY day_of_week ASC, start_time ASC",
            (acharya_user_id,),
        ).fetchall()
        prof = _exec(conn, "SELECT slot_duration_min FROM acharya_profiles WHERE user_id = ?", (acharya_user_id,)).fetchone()
    slot_min = int(_row_to_dict(prof)["slot_duration_min"]) if prof else 15
    rules = [
        {
            "id": _row_to_dict(r)["id"],
            "day_of_week": int(_row_to_dict(r)["day_of_week"]),
            "start_time": _row_to_dict(r)["start_time"],
            "end_time": _row_to_dict(r)["end_time"],
            "enabled": bool(_row_to_dict(r)["enabled"]),
        }
        for r in rows
    ]
    return {"slot_duration_min": slot_min, "rules": rules}


_HHMM_RE = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")


def save_acharya_schedule(acharya_user_id, slot_duration_min, rules):
    _ensure_ready()
    slot_min = 30 if int(slot_duration_min or 15) >= 30 else 15
    validated_rules = []
    for r in rules or []:
        if not isinstance(r, dict):
            raise ValueError("Each schedule rule must be an object.")
        try:
            dow = int(r.get("day_of_week", -1))
        except (TypeError, ValueError):
            raise ValueError("Invalid day_of_week in schedule rule.")
        if not (0 <= dow <= 6):
            continue
        st = str(r.get("start_time") or "").strip()[:5]
        et = str(r.get("end_time") or "").strip()[:5]
        if not _HHMM_RE.match(st) or not _HHMM_RE.match(et):
            raise ValueError(f"Invalid HH:MM time in schedule rule: {st} to {et}.")
        if st >= et:
            raise ValueError(f"Schedule start_time ({st}) must be earlier than end_time ({et}).")
        en = 1 if r.get("enabled", True) is True else 0
        validated_rules.append((dow, st, et, en))
    now = _now_iso()
    with _db_conn() as conn:
        _exec(conn, "UPDATE acharya_profiles SET slot_duration_min = ?, updated_at = ? WHERE user_id = ?", (slot_min, now, acharya_user_id))
        _exec(conn, "DELETE FROM acharya_availability WHERE acharya_user_id = ?", (acharya_user_id,))
        for dow, st, et, en in validated_rules:
            _exec(
                conn,
                "INSERT INTO acharya_availability (id, acharya_user_id, day_of_week, start_time, end_time, enabled) VALUES (?, ?, ?, ?, ?, ?)",
                ("avl_" + uuid.uuid4().hex[:14], acharya_user_id, dow, st, et, en),
            )
        conn.commit()
    return get_acharya_schedule(acharya_user_id)


def get_booked_slot_starts(acharya_user_id):
    _ensure_ready()
    with _db_conn() as conn:
        rows = _exec(
            conn,
            "SELECT slot_start_utc FROM consultations WHERE assigned_acharya_id = ? AND slot_start_utc IS NOT NULL AND status IN ('scheduled', 'in_call')",
            (acharya_user_id,),
        ).fetchall()
    return [_row_to_dict(r)["slot_start_utc"] for r in rows]


def _format_consultation(row, include_ai_draft=False):
    d = _row_to_dict(row)
    if not d:
        return None
    closed = d["status"] in ("closed", "cancelled")
    out = {
        "id": d["id"],
        "seeker_user_id": d["seeker_user_id"],
        "seeker_name": d.get("seeker_name"),
        "assigned_acharya_id": d.get("assigned_acharya_id"),
        "acharya_name": d.get("acharya_name"),
        "routing_mode": d["routing_mode"],
        "channel": d["channel"],
        "status": d["status"],
        "slot_start_utc": d.get("slot_start_utc"),
        "slot_end_utc": d.get("slot_end_utc"),
        "question_text": d["question_text"],
        "consent": _safe_json_loads(d.get("consent_json"), {}),
        "shared_snapshot": {} if closed else _safe_json_loads(d.get("shared_snapshot_json"), {}),
        "acharya_reply": d.get("acharya_reply"),
        "livekit_room": d.get("livekit_room"),
        "created_at": d["created_at"],
        "updated_at": d["updated_at"],
        "closed_at": d.get("closed_at"),
    }
    if include_ai_draft:
        out["ai_draft"] = _safe_json_loads(d.get("ai_draft_json"), None)
    return out


_VALID_GRAHAS = {"Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn", "Rahu", "Ketu"}
_IST_TZ = dt.timezone(dt.timedelta(hours=5, minutes=30))


def _parse_utc_iso(raw_ts):
    s = str(raw_ts or "").strip()
    if not s:
        raise ValueError("slot_start_utc is required for scheduled consultations.")
    if s.endswith("Z") or s.endswith("z"):
        s = s[:-1] + "+00:00"
    try:
        parsed = dt.datetime.fromisoformat(s)
    except ValueError as exc:
        raise ValueError("slot_start_utc must be a valid ISO-8601 timestamp with timezone.") from exc
    if parsed.tzinfo is None:
        raise ValueError("slot_start_utc must include an explicit UTC or timezone offset.")
    return parsed.astimezone(dt.timezone.utc).replace(microsecond=0)


def _sanitize_chart_snapshot(raw_chart):
    """Strictly whitelist chart fields stored on consultations to prevent XSS or bloat."""
    if not isinstance(raw_chart, dict):
        return None
    out = {}
    raw_lagna = raw_chart.get("lagna")
    if isinstance(raw_lagna, dict):
        try:
            s_idx = int(raw_lagna.get("sign_idx", 0))
        except (TypeError, ValueError):
            s_idx = 0
        out["lagna"] = {
            "sign": str(raw_lagna.get("sign") or "")[:32],
            "sign_idx": max(0, min(11, s_idx)),
            "lord": str(raw_lagna.get("lord") or "")[:20],
        }
    raw_planets = raw_chart.get("planets")
    if isinstance(raw_planets, list):
        safe_pl = []
        for p in raw_planets[:12]:
            if not isinstance(p, dict):
                continue
            body = p.get("body")
            if not isinstance(body, str) or body not in _VALID_GRAHAS:
                continue
            try:
                house = int(p.get("house", 0))
            except (TypeError, ValueError):
                continue
            if not (1 <= house <= 12):
                continue
            try:
                deg = round(float(p.get("deg", 0.0)), 2)
            except (TypeError, ValueError):
                deg = 0.0
            safe_pl.append({
                "body": body,
                "house": house,
                "sign": str(p.get("sign") or "")[:32],
                "deg": deg,
            })
        if safe_pl:
            out["planets"] = safe_pl
    raw_dasa = raw_chart.get("active_dasa")
    if isinstance(raw_dasa, dict):
        safe_dasa = {}
        for k in ("mahadasa", "antardasa", "pratyantardasa"):
            v = raw_dasa.get(k)
            if isinstance(v, dict):
                safe_dasa[k] = str(v.get("lord") or v.get("name") or "")[:24]
            elif isinstance(v, str):
                safe_dasa[k] = v[:24]
        if safe_dasa:
            out["active_dasa"] = safe_dasa
    raw_inp = raw_chart.get("input")
    if isinstance(raw_inp, dict):
        out["input"] = {
            "name": str(raw_inp.get("name") or "Seeker")[:80],
            "date": str(raw_inp.get("date") or "")[:16],
            "time": str(raw_inp.get("time") or "")[:16],
            "city": str(raw_inp.get("city") or "Delhi")[:64],
        }
    return out if out else None


def _clean_text(val, max_len=120):
    return re.sub(r"[<>]", "", str(val or "").strip())[:max_len]


def _sanitize_palm_snapshot(raw_palm):
    """Strict whitelist sanitizer for consented palm snapshots shared with an Acharya (P0-1)."""
    if not isinstance(raw_palm, dict):
        return None
    out = {}
    side = str(raw_palm.get("side") or "unknown").strip().lower()
    if side in ("left", "right", "unknown"):
        out["side"] = side
    quality = str(raw_palm.get("quality") or "").strip().lower()
    if quality in ("ok", "partial", "retake"):
        out["quality"] = quality
    if isinstance(raw_palm.get("summary"), str) and raw_palm["summary"].strip():
        out["summary"] = _clean_text(raw_palm["summary"], 400)
    findings = raw_palm.get("findings")
    if isinstance(findings, list):
        safe_f = []
        for item in findings[:16]:
            if isinstance(item, dict):
                safe_f.append({
                    "line": _clean_text(item.get("line") or item.get("name"), 40),
                    "text": _clean_text(item.get("text") or item.get("observation"), 240),
                })
            elif isinstance(item, str) and item.strip():
                safe_f.append({"line": "observation", "text": _clean_text(item, 240)})
        if safe_f:
            out["findings"] = safe_f
    return out if out else None


def _sanitize_vastu_snapshot(raw_vastu):
    """Strict whitelist sanitizer for consented Vastu snapshots shared with an Acharya (P0-1)."""
    if isinstance(raw_vastu, list):
        raw_vastu = {"items": raw_vastu}
    if not isinstance(raw_vastu, dict):
        return None
    out = {}
    if raw_vastu.get("property_name"):
        out["property_name"] = _clean_text(raw_vastu["property_name"], 80)
    if raw_vastu.get("property_type"):
        out["property_type"] = _clean_text(raw_vastu["property_type"], 40)
    if raw_vastu.get("floor_label"):
        out["floor_label"] = _clean_text(raw_vastu["floor_label"], 40)
    items = raw_vastu.get("items")
    if isinstance(items, list):
        safe_items = []
        for it in items[:40]:
            if not isinstance(it, dict):
                continue
            try:
                heading = round(float(it.get("heading", 0.0)) % 360.0, 1)
            except (TypeError, ValueError):
                heading = 0.0
            safe_items.append({
                "item": _clean_text(it.get("item") or it.get("key"), 40),
                "heading": heading,
                "zone": _clean_text(it.get("zone") or it.get("zone_code"), 24),
                "status": _clean_text(it.get("status"), 24),
            })
        if safe_items:
            out["items"] = safe_items
    return out if out else None


def _slot_matches_availability(start_utc_dt, end_utc_dt, slot_min, avail_rows):
    """Verify requested slot falls inside an enabled availability window in IST on the slot grid."""
    start_ist = start_utc_dt.astimezone(_IST_TZ)
    end_ist = end_utc_dt.astimezone(_IST_TZ)
    if start_ist.date() != end_ist.date():
        return False
    dow = start_ist.weekday()
    st_mins = start_ist.hour * 60 + start_ist.minute
    en_mins = end_ist.hour * 60 + end_ist.minute
    if start_ist.second != 0:
        return False
    for r in avail_rows:
        d = _row_to_dict(r)
        if not d.get("enabled") or int(d["day_of_week"]) != dow:
            continue
        try:
            rsh, rsm = [int(x) for x in str(d["start_time"]).split(":")[:2]]
            reh, rem = [int(x) for x in str(d["end_time"]).split(":")[:2]]
        except Exception:
            continue
        win_start = rsh * 60 + rsm
        win_end = reh * 60 + rem
        if st_mins >= win_start and en_mins <= win_end and ((st_mins - win_start) % slot_min == 0):
            return True
    return False


def create_consultation(seeker_user_id, payload):
    _ensure_ready()
    q_txt = (str(payload.get("question_text") or payload.get("question") or "").strip())[:2000]
    if not q_txt:
        raise ValueError("Please enter your question.")
    routing_mode = "direct" if payload.get("routing_mode") == "direct" else "queue"
    channel = str(payload.get("channel") or "question").lower()
    if channel not in ("question", "voice", "video"):
        channel = "question"
    assigned = str(payload.get("acharya_user_id") or "").strip() or None
    if assigned:
        routing_mode = "direct"

    raw_slot_start = str(payload.get("slot_start_utc") or "").strip() or None
    slot_start = None
    slot_end = None
    start_utc_dt = None
    if raw_slot_start:
        if not assigned:
            raise ValueError("Select an approved Acharya to book a scheduled slot.")
        start_utc_dt = _parse_utc_iso(raw_slot_start)
        now_utc = dt.datetime.now(dt.timezone.utc)
        if start_utc_dt < now_utc - dt.timedelta(minutes=2):
            raise ValueError("Cannot book a slot in the past.")
        slot_start = start_utc_dt.isoformat()
    status = "scheduled" if slot_start else "open"

    consent = payload.get("consent") if isinstance(payload.get("consent"), dict) else {}
    safe_consent = {
        "kundali": consent.get("kundali") is True,
        "palm": consent.get("palm") is True,
        "vastu": consent.get("vastu") is True,
    }
    raw_snap = payload.get("shared_snapshot") if isinstance(payload.get("shared_snapshot"), dict) else {}
    if _has_raw_image(raw_snap):
        raise ValueError("Raw palm photos are never shared or stored on consultations.")
    filtered_snap = {}
    if safe_consent["kundali"] and raw_snap.get("chart"):
        clean_chart = _sanitize_chart_snapshot(raw_snap["chart"])
        if clean_chart:
            filtered_snap["chart"] = clean_chart
    if safe_consent["palm"] and raw_snap.get("palm"):
        clean_palm = _sanitize_palm_snapshot(raw_snap["palm"])
        if clean_palm:
            filtered_snap["palm"] = clean_palm
    if safe_consent["vastu"] and raw_snap.get("vastu"):
        clean_vastu = _sanitize_vastu_snapshot(raw_snap["vastu"])
        if clean_vastu:
            filtered_snap["vastu"] = clean_vastu

    cid = "cns_" + uuid.uuid4().hex[:16]
    room = f"gk-{cid}"
    now = _now_iso()

    with _db_conn() as conn:
        if assigned:
            chk = _exec(
                conn,
                "SELECT verification_status, slot_duration_min FROM acharya_profiles WHERE user_id = ?",
                (assigned,),
            ).fetchone()
            chk_d = _row_to_dict(chk)
            if not chk_d or chk_d["verification_status"] != "approved":
                raise ValueError("Selected Acharya is not currently available.")
            if start_utc_dt is not None:
                slot_min = 30 if int(chk_d.get("slot_duration_min") or 15) >= 30 else 15
                end_utc_dt = start_utc_dt + dt.timedelta(minutes=slot_min)
                slot_end = end_utc_dt.isoformat()
                avail_rows = _exec(
                    conn,
                    "SELECT day_of_week, start_time, end_time, enabled FROM acharya_availability WHERE acharya_user_id = ? AND enabled = 1",
                    (assigned,),
                ).fetchall()
                if not _slot_matches_availability(start_utc_dt, end_utc_dt, slot_min, avail_rows):
                    raise ValueError("Selected time does not match a published availability slot for this Acharya.")
                overlap = _exec(
                    conn,
                    """
                    SELECT id FROM consultations
                    WHERE assigned_acharya_id = ?
                      AND status IN ('scheduled', 'in_call')
                      AND slot_start_utc IS NOT NULL
                      AND slot_end_utc IS NOT NULL
                      AND slot_start_utc < ?
                      AND slot_end_utc > ?
                    LIMIT 1
                    """,
                    (assigned, slot_end, slot_start),
                ).fetchone()
                if overlap:
                    raise FileExistsError("That slot overlaps an existing booking. Please choose a different time.")
        try:
            _exec(
                conn,
                """
                INSERT INTO consultations (
                    id, seeker_user_id, assigned_acharya_id, routing_mode, channel, status,
                    slot_start_utc, slot_end_utc, question_text, consent_json, shared_snapshot_json,
                    livekit_room, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    cid, seeker_user_id, assigned, routing_mode, channel, status,
                    slot_start, slot_end, q_txt, json.dumps(safe_consent), json.dumps(filtered_snap),
                    room, now, now,
                ),
            )
            conn.commit()
        except Exception as exc:
            err_s = str(exc).lower()
            if "unique" in err_s or "duplicate" in err_s or "constraint" in err_s:
                raise FileExistsError("That slot was just booked by another seeker. Please choose a different time.") from exc
            raise
    return get_consultation_by_id(cid, include_ai_draft=True)


def set_consultation_ai_draft(consultation_id, draft_dict):
    _ensure_ready()
    with _db_conn() as conn:
        cur = _exec(
            conn,
            "UPDATE consultations SET ai_draft_json = ?, updated_at = ? WHERE id = ? AND status NOT IN ('closed', 'cancelled')",
            (json.dumps(draft_dict), _now_iso(), consultation_id),
        )
        conn.commit()
        return cur.rowcount > 0


def get_consultation_by_id(consultation_id, include_ai_draft=False):
    _ensure_ready()
    with _db_conn() as conn:
        row = _exec(
            conn,
            """
            SELECT c.*, su.display_name AS seeker_name, ap.display_name AS acharya_name
            FROM consultations c
            JOIN users su ON su.id = c.seeker_user_id
            LEFT JOIN acharya_profiles ap ON ap.user_id = c.assigned_acharya_id
            WHERE c.id = ?
            """,
            (consultation_id,),
        ).fetchone()
    return _format_consultation(row, include_ai_draft=include_ai_draft)


def list_seeker_consultations(seeker_user_id):
    _ensure_ready()
    with _db_conn() as conn:
        rows = _exec(
            conn,
            """
            SELECT c.*, su.display_name AS seeker_name, ap.display_name AS acharya_name
            FROM consultations c
            JOIN users su ON su.id = c.seeker_user_id
            LEFT JOIN acharya_profiles ap ON ap.user_id = c.assigned_acharya_id
            WHERE c.seeker_user_id = ?
            ORDER BY c.created_at DESC
            """,
            (seeker_user_id,),
        ).fetchall()
    return [_format_consultation(r, include_ai_draft=False) for r in rows]


def expire_stale_consultations(ttl_hours=72):
    """DPDP retention sweeper: close and wipe unanswered open consultations older than ttl_hours."""
    _ensure_ready()
    cutoff = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=float(ttl_hours))).replace(microsecond=0).isoformat()
    now = _now_iso()
    with _db_conn() as conn:
        cur = _exec(
            conn,
            """
            UPDATE consultations
            SET status = 'closed', shared_snapshot_json = '{}', ai_draft_json = NULL, closed_at = ?, updated_at = ?
            WHERE status = 'open' AND assigned_acharya_id IS NULL AND created_at <= ?
            """,
            (now, now, cutoff),
        )
        conn.commit()
        return cur.rowcount


def list_acharya_queue(acharya_user_id, limit=60, offset=0):
    _ensure_ready()
    lim = max(1, min(100, int(limit or 60)))
    off = max(0, int(offset or 0))
    try:
        expire_stale_consultations(ttl_hours=72)
    except Exception:
        pass
    with _db_conn() as conn:
        rows = _exec(
            conn,
            """
            SELECT c.*, su.display_name AS seeker_name, ap.display_name AS acharya_name
            FROM consultations c
            JOIN users su ON su.id = c.seeker_user_id
            LEFT JOIN acharya_profiles ap ON ap.user_id = c.assigned_acharya_id
            WHERE (c.routing_mode = 'queue' AND c.status = 'open' AND c.assigned_acharya_id IS NULL)
               OR (c.assigned_acharya_id = ? AND c.status NOT IN ('closed', 'cancelled'))
            ORDER BY c.created_at ASC
            LIMIT ? OFFSET ?
            """,
            (acharya_user_id, lim, off),
        ).fetchall()
    out = []
    for r in rows:
        d = _row_to_dict(r)
        is_assigned_to_me = (d.get("assigned_acharya_id") == acharya_user_id)
        item = _format_consultation(r, include_ai_draft=is_assigned_to_me)
        if not is_assigned_to_me:
            # DPDP minimisation: mask seeker identity and hide full snapshot/question until Acharya claims ticket
            item["seeker_name"] = "Seeker"
            item["shared_snapshot"] = {}
            item["ai_draft"] = None
            item["question_preview"] = (item.get("question_text") or "")[:160]
            item["question_text"] = item["question_preview"]
            item["is_preview"] = True
        else:
            item["is_preview"] = False
        out.append(item)
    return out


def claim_consultation(acharya_user_id, consultation_id):
    _ensure_ready()
    now = _now_iso()
    with _db_conn() as conn:
        cur = _exec(
            conn,
            """
            UPDATE consultations
            SET assigned_acharya_id = ?, status = 'claimed', updated_at = ?
            WHERE id = ? AND status = 'open' AND (assigned_acharya_id IS NULL OR assigned_acharya_id = ?)
            """,
            (acharya_user_id, now, consultation_id, acharya_user_id),
        )
        conn.commit()
        if cur.rowcount == 0:
            return None
    return get_consultation_by_id(consultation_id, include_ai_draft=True)


def reply_consultation(acharya_user_id, consultation_id, reply_text, close_session=True):
    _ensure_ready()
    reply_clean = (str(reply_text or "").strip())[:4000]
    if not reply_clean:
        raise ValueError("Reply cannot be empty.")
    now = _now_iso()
    new_status = "closed" if close_session else "answered"
    with _db_conn() as conn:
        if close_session:
            # DPDP consent expiry: automatically wipe shared seeker snapshot and private AI draft when session closes
            cur = _exec(
                conn,
                """
                UPDATE consultations
                SET acharya_reply = ?, status = ?, shared_snapshot_json = '{}', ai_draft_json = NULL, closed_at = ?, updated_at = ?
                WHERE id = ? AND assigned_acharya_id = ? AND status NOT IN ('closed', 'cancelled')
                """,
                (reply_clean, new_status, now, now, consultation_id, acharya_user_id),
            )
        else:
            cur = _exec(
                conn,
                """
                UPDATE consultations
                SET acharya_reply = ?, status = ?, updated_at = ?
                WHERE id = ? AND assigned_acharya_id = ? AND status NOT IN ('closed', 'cancelled')
                """,
                (reply_clean, new_status, now, consultation_id, acharya_user_id),
            )
        conn.commit()
        if cur.rowcount == 0:
            return None
    return get_consultation_by_id(consultation_id, include_ai_draft=True)


def close_consultation(consultation_id, final_status="closed"):
    """Unified DPDP close helper wiping shared seeker snapshot and AI draft on any terminal state."""
    _ensure_ready()
    st = "cancelled" if final_status == "cancelled" else "closed"
    now = _now_iso()
    with _db_conn() as conn:
        cur = _exec(
            conn,
            """
            UPDATE consultations
            SET status = ?, shared_snapshot_json = '{}', ai_draft_json = NULL, closed_at = ?, updated_at = ?
            WHERE id = ? AND status NOT IN ('closed', 'cancelled')
            """,
            (st, now, now, consultation_id),
        )
        conn.commit()
        return cur.rowcount > 0


# ----------------------------- Guest Import / Export / Account Deletion -----------------------------

def import_guest_bundle(user_id, bundle):
    """
    Idempotently import consented guest profiles, palms, and Vastu maps.
    Skips unconsented or raw-image palms cleanly without aborting valid profiles or Vastu maps.
    """
    if not isinstance(bundle, dict):
        return {"profiles": 0, "palms": 0, "vastu_maps": 0, "skipped_palms": 0}
    imported = {"profiles": 0, "palms": 0, "vastu_maps": 0, "skipped_palms": 0}

    existing_profiles = list_profiles(user_id)
    seen_prof_sigs = {
        (p["name"].strip().lower(), p["date"], p["time"], p["city"].strip().lower())
        for p in existing_profiles
    }

    def _try_import_profile(p_obj, mark_default=False):
        if not isinstance(p_obj, dict) or not p_obj.get("date") or not p_obj.get("time"):
            return
        sig = (
            str(p_obj.get("name") or "Seeker").strip().lower(),
            str(p_obj.get("date") or p_obj.get("birth_date") or "").strip(),
            str(p_obj.get("time") or p_obj.get("birth_time") or "").strip(),
            str(p_obj.get("city") or "Delhi").strip().lower(),
        )
        if sig in seen_prof_sigs:
            return
        payload = {**p_obj, "is_default": True} if mark_default else dict(p_obj)
        upsert_profile(user_id, payload)
        seen_prof_sigs.add(sig)
        imported["profiles"] += 1

    _try_import_profile(bundle.get("profile"), mark_default=True)
    for p in bundle.get("profiles") or []:
        _try_import_profile(p, mark_default=False)

    for palm in bundle.get("palms") or bundle.get("palm_records") or []:
        if not isinstance(palm, dict) or not (palm.get("palm_id") or palm.get("signature_hash")):
            continue
        if palm.get("consent_granted") is not True or _has_raw_image(palm):
            imported["skipped_palms"] += 1
            continue
        try:
            upsert_palm_record(user_id, palm)
            imported["palms"] += 1
        except ValueError:
            imported["skipped_palms"] += 1

    raw_maps = bundle.get("vastu_maps") or []
    if isinstance(raw_maps, list):
        for vm in raw_maps:
            if isinstance(vm, dict) and isinstance(vm.get("items"), list) and vm["items"]:
                try:
                    upsert_vastu_map(user_id, vm)
                    imported["vastu_maps"] += 1
                except ValueError:
                    pass
    elif isinstance(raw_maps, dict):
        for key, items in raw_maps.items():
            if isinstance(items, list) and items:
                parts = str(key).split("::", 1)
                ptype = parts[0] or "Home"
                flr = parts[1] if len(parts) > 1 else "Ground Floor"
                try:
                    upsert_vastu_map(user_id, {"property_type": ptype, "floor_label": flr, "property_name": f"{ptype} · {flr}", "items": items})
                    imported["vastu_maps"] += 1
                except ValueError:
                    pass
    return imported


def get_full_user_state(user_id):
    _ensure_ready()
    with _db_conn() as conn:
        u_row = _exec(conn, "SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    user = _public_user(u_row)
    if not user:
        return None
    return {
        "authenticated": True,
        "user": user,
        "profiles": list_profiles(user_id),
        "palm_records": list_palm_records(user_id),
        "vastu_maps": list_vastu_maps(user_id),
    }


def export_user_data(user_id):
    state = get_full_user_state(user_id)
    if not state:
        return None
    return {
        "exported_at": _now_iso(),
        "domain": os.environ.get("APP_DOMAIN", "https://thegajakesari.com"),
        "user": state["user"],
        "linked_accounts": list_oauth_identities(user_id),
        "profiles": state["profiles"],
        "palm_records": state["palm_records"],
        "vastu_maps": state["vastu_maps"],
        "consultations": list_seeker_consultations(user_id),
    }


def delete_user_account(user_id):
    _ensure_ready()
    with _db_conn() as conn:
        _exec(conn, "DELETE FROM sessions WHERE user_id = ?", (user_id,))
        _exec(conn, "DELETE FROM oauth_identities WHERE user_id = ?", (user_id,))
        _exec(conn, "DELETE FROM profiles WHERE user_id = ?", (user_id,))
        _exec(conn, "DELETE FROM palm_records WHERE user_id = ?", (user_id,))
        _exec(conn, "DELETE FROM vastu_maps WHERE user_id = ?", (user_id,))
        _exec(conn, "DELETE FROM consultations WHERE seeker_user_id = ?", (user_id,))
        _exec(conn, "DELETE FROM acharya_profiles WHERE user_id = ?", (user_id,))
        cur = _exec(conn, "DELETE FROM users WHERE id = ?", (user_id,))
        conn.commit()
        return cur.rowcount > 0
