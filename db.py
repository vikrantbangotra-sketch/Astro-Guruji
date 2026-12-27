#!/usr/bin/env python3
"""
db.py - Dual-driver persistence, authentication, and multi-profile sync for Gajkesari.

Supports:
  - PostgreSQL (via psycopg v3) when DATABASE_URL starts with postgres:// or postgresql://
  - SQLite WAL (data/gajkesari.db or GAJKESARI_DB_PATH) when DATABASE_URL is unset

Security model:
  - Passwords hashed with stdlib PBKDF2-HMAC-SHA256 (260,000 iterations, 16-byte random salt)
  - Session tokens generated with secrets.token_urlsafe(32), stored only as SHA-256 hashes
  - Strict user_id scoping on every profile, palm record, and Vastu map query
  - Palm Memory records store ONLY non-reversible numeric descriptors and metadata (never raw images)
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
PBKDF2_ITERATIONS = 260000
SESSION_TTL_DAYS = 30
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_RAW_IMAGE_KEYS = {"image", "data_url", "enhanced_preview", "raw_image", "photo", "base64"}

_init_lock = threading.Lock()
_initialized_target = None


def _now_iso():
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()


def _expires_iso(days=SESSION_TTL_DAYS):
    return (dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=days)).replace(microsecond=0).isoformat()


def _database_url():
    return (os.environ.get("DATABASE_URL") or "").strip()


def _is_postgres():
    url = _database_url().lower()
    return url.startswith("postgres://") or url.startswith("postgresql://")


def _sqlite_path():
    return os.environ.get("GAJKESARI_DB_PATH") or os.path.join(ROOT_DIR, "data", "gajkesari.db")


def get_backend_name():
    return "postgres" if _is_postgres() else "sqlite"


def _target_signature():
    if _is_postgres():
        return "pg:" + _database_url()
    return "sqlite:" + _sqlite_path()


def _adapt_sql(sql):
    if _is_postgres():
        return sql.replace("?", "%s")
    return sql


def _connect():
    if _is_postgres():
        try:
            import psycopg
            from psycopg.rows import dict_row
        except ImportError as exc:
            raise RuntimeError(
                "DATABASE_URL is set to PostgreSQL, but psycopg is not installed. "
                "Install it with: pip install 'psycopg[binary]'"
            ) from exc
        url = _database_url()
        if url.startswith("postgres://"):
            url = "postgresql://" + url[len("postgres://"):]
        return psycopg.connect(url, row_factory=dict_row)

    db_path = _sqlite_path()
    os.makedirs(os.path.dirname(os.path.abspath(db_path)), exist_ok=True)
    conn = sqlite3.connect(db_path, timeout=15.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


@contextlib.contextmanager
def _db_conn():
    conn = _connect()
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
    if isinstance(row, dict):
        return dict(row)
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
        val = json.loads(raw) if raw else default
        return val
    except Exception:
        return default


def _strip_raw_images(obj):
    if isinstance(obj, dict):
        cleaned = {}
        for k, v in obj.items():
            if str(k).lower() in _RAW_IMAGE_KEYS:
                continue
            cleaned[k] = _strip_raw_images(v)
        return cleaned
    if isinstance(obj, list):
        return [_strip_raw_images(item) for item in obj]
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
    return False


SCHEMA_STATEMENTS = [
    """
    CREATE TABLE IF NOT EXISTS users (
        id TEXT PRIMARY KEY,
        email TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        display_name TEXT NOT NULL,
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS sessions (
        token_hash TEXT PRIMARY KEY,
        user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        expires_at TEXT NOT NULL,
        created_at TEXT NOT NULL
    )
    """,
    """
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
    )
    """,
    """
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
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS vastu_maps (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        property_name TEXT NOT NULL,
        property_type TEXT NOT NULL DEFAULT 'Home',
        floor_label TEXT NOT NULL DEFAULT 'Ground Floor',
        north_offset REAL NOT NULL DEFAULT 0.0,
        items_json TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_sessions_user_id ON sessions(user_id)",
    "CREATE INDEX IF NOT EXISTS idx_profiles_user_id ON profiles(user_id)",
    "CREATE INDEX IF NOT EXISTS idx_palm_records_user_id ON palm_records(user_id)",
    "CREATE INDEX IF NOT EXISTS idx_vastu_maps_user_id ON vastu_maps(user_id)",
]


def init_db(force=False):
    global _initialized_target
    target = _target_signature()
    if not force and _initialized_target == target:
        return
    with _init_lock:
        if not force and _initialized_target == target:
            return
        with _db_conn() as conn:
            for stmt in SCHEMA_STATEMENTS:
                _exec(conn, stmt)
            conn.commit()
        _initialized_target = target


def _ensure_ready():
    if _initialized_target != _target_signature():
        init_db()


def _public_user(row):
    d = _row_to_dict(row)
    if not d:
        return None
    return {
        "id": d["id"],
        "email": d["email"],
        "display_name": d["display_name"],
        "created_at": d["created_at"],
    }


def create_user(email, password, display_name=""):
    _ensure_ready()
    norm_email = _validate_email(email)
    pwd = str(password or "")
    if len(pwd) < 8:
        raise ValueError("Password must be at least 8 characters long.")
    if len(pwd) > 200:
        raise ValueError("Password is too long.")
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
            "INSERT INTO users (id, email, password_hash, display_name, created_at) VALUES (?, ?, ?, ?, ?)",
            (uid, norm_email, pwd_hash, name, now),
        )
        conn.commit()
    return {"id": uid, "email": norm_email, "display_name": name, "created_at": now}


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
    if not d:
        return None
    if not _verify_password(pwd, d["password_hash"]):
        return None
    return _public_user(d)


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
            SELECT u.id, u.email, u.display_name, u.created_at, s.expires_at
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
    return {
        "id": d["id"],
        "email": d["email"],
        "display_name": d["display_name"],
        "created_at": d["created_at"],
    }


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
        # Check ownership if id exists
        owner_row = _exec(conn, "SELECT user_id FROM profiles WHERE id = ?", (pid,)).fetchone()
        if owner_row and _row_to_dict(owner_row)["user_id"] != user_id:
            pid = "prf_" + uuid.uuid4().hex[:16]

        count_row = _exec(conn, "SELECT COUNT(*) AS cnt FROM profiles WHERE user_id = ?", (user_id,)).fetchone()
        cnt = _row_to_dict(count_row)["cnt"]
        if cnt == 0:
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
                rem_id = _row_to_dict(rem)["id"]
                _exec(conn, "UPDATE profiles SET is_default = 1 WHERE id = ? AND user_id = ?", (rem_id, user_id))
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
        rows = _exec(
            conn,
            "SELECT * FROM palm_records WHERE user_id = ? ORDER BY updated_at DESC",
            (user_id,),
        ).fetchall()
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
    consent_granted = 1 if payload.get("consent_granted", True) else 0
    profile_id = str(payload.get("profile_id") or "").strip()[:64] or None
    descriptor = payload.get("descriptor") or []
    if not isinstance(descriptor, list):
        descriptor = []
    features = _strip_raw_images(payload.get("features") or payload.get("summary") or {})
    history = _strip_raw_images(payload.get("history") or [])
    if not isinstance(history, list):
        history = []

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
        cur = _exec(
            conn,
            "DELETE FROM palm_records WHERE (id = ? OR palm_id = ?) AND user_id = ?",
            (record_id, record_id, user_id),
        )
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
        rows = _exec(
            conn,
            "SELECT * FROM vastu_maps WHERE user_id = ? ORDER BY updated_at DESC",
            (user_id,),
        ).fetchall()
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
    items = payload.get("items") or []
    if not isinstance(items, list):
        items = []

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


# ----------------------------- Guest Import / Export / Account Deletion -----------------------------

def import_guest_bundle(user_id, bundle):
    """Idempotently imports guest profile, Palm Memory descriptors, and Home Vastu maps."""
    if not isinstance(bundle, dict):
        return {"profiles": 0, "palms": 0, "vastu_maps": 0}
    imported = {"profiles": 0, "palms": 0, "vastu_maps": 0}

    prof = bundle.get("profile")
    if isinstance(prof, dict) and prof.get("date") and prof.get("time"):
        upsert_profile(user_id, {**prof, "is_default": True})
        imported["profiles"] += 1

    for p in bundle.get("profiles") or []:
        if isinstance(p, dict) and p.get("date") and p.get("time"):
            upsert_profile(user_id, p)
            imported["profiles"] += 1

    for palm in bundle.get("palms") or bundle.get("palm_records") or []:
        if isinstance(palm, dict) and (palm.get("palm_id") or palm.get("signature_hash")):
            if not _has_raw_image(palm):
                upsert_palm_record(user_id, palm)
                imported["palms"] += 1

    raw_maps = bundle.get("vastu_maps") or []
    if isinstance(raw_maps, list):
        for vm in raw_maps:
            if isinstance(vm, dict) and isinstance(vm.get("items"), list) and vm["items"]:
                upsert_vastu_map(user_id, vm)
                imported["vastu_maps"] += 1
    elif isinstance(raw_maps, dict):
        for key, items in raw_maps.items():
            if isinstance(items, list) and items:
                parts = str(key).split("::", 1)
                ptype = parts[0] or "Home"
                flr = parts[1] if len(parts) > 1 else "Ground Floor"
                upsert_vastu_map(user_id, {
                    "property_type": ptype,
                    "floor_label": flr,
                    "property_name": f"{ptype} · {flr}",
                    "items": items,
                })
                imported["vastu_maps"] += 1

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
        "profiles": state["profiles"],
        "palm_records": state["palm_records"],
        "vastu_maps": state["vastu_maps"],
    }


def delete_user_account(user_id):
    _ensure_ready()
    with _db_conn() as conn:
        _exec(conn, "DELETE FROM sessions WHERE user_id = ?", (user_id,))
        _exec(conn, "DELETE FROM profiles WHERE user_id = ?", (user_id,))
        _exec(conn, "DELETE FROM palm_records WHERE user_id = ?", (user_id,))
        _exec(conn, "DELETE FROM vastu_maps WHERE user_id = ?", (user_id,))
        cur = _exec(conn, "DELETE FROM users WHERE id = ?", (user_id,))
        conn.commit()
        return cur.rowcount > 0
