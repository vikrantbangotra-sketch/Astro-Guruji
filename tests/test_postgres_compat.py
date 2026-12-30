"""PostgreSQL compatibility checks.

The rest of the suite runs on SQLite. These tests cover the PostgreSQL path:
  1. A driver-level check (needs only the psycopg package) that every migration
     statement survives psycopg placeholder parsing the way db._exec sends it.
  2. A live check (needs GK_TEST_DATABASE_URL, set in CI) that runs all migrations
     twice against a real PostgreSQL server and exercises register/login/OAuth.
"""

import os
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import db  # noqa: E402


class _RecordingConn:
    def __init__(self):
        self.calls = []

    def execute(self, *args):
        self.calls.append(args)


def test_exec_sends_no_params_for_parameterless_sql():
    conn = _RecordingConn()
    db._exec(conn, "SELECT 1 WHERE 'a' LIKE 'a%'")
    assert len(conn.calls[0]) == 1, "parameterless SQL must be executed without a params argument"
    db._exec(conn, "SELECT ?", (1,))
    assert conn.calls[1][1] == (1,)


def test_every_migration_statement_parses_under_psycopg():
    psycopg = pytest.importorskip("psycopg")
    from psycopg._queries import PostgresQuery

    mig_dir = db.MIGRATIONS_DIR
    checked = 0
    for fname in sorted(os.listdir(mig_dir)):
        if not fname.endswith(".sql"):
            continue
        with open(os.path.join(mig_dir, fname), encoding="utf-8") as fp:
            for stmt in db._split_sql_statements(fp.read()):
                conn = _RecordingConn()
                db._exec(conn, stmt)
                args = conn.calls[0]
                params = args[1] if len(args) > 1 else None
                query = PostgresQuery(psycopg.adapt.Transformer())
                query.convert(args[0].replace("?", "%s"), params)
                checked += 1
    assert checked > 0


_LIVE_SCRIPT = r"""
import os, sys
sys.path.insert(0, os.environ["GK_ROOT"])
import db
db.init_db(force=True)
db._initialized_target = None
db.init_db(force=True)  # second run must be a no-op
applied = [m["version"] for m in db.list_applied_migrations()]
assert "004_email_verified_and_cred_version" in applied, applied
assert db.get_backend_name() == "postgres", db.get_backend_name()
email = "pgcheck_%s@example.com" % os.getpid()
user = db.create_user(email, "Str0ng-Passw0rd!", "PG Check")
ok_user, ok_token, _ = db.authenticate_and_create_session(email, "Str0ng-Passw0rd!")
assert ok_user and ok_token, "password login failed on PostgreSQL"
assert db.get_user_by_session(ok_token), "session not readable on PostgreSQL"
assert db.authenticate_and_create_session(email, "wrong-password")[0] is None
linked = db.upsert_oauth_user("google", "sub-%s" % os.getpid(), email, "PG Check")
assert linked and linked.get("id") == user["id"], linked
assert db.authenticate_and_create_session(email, "Str0ng-Passw0rd!")[0] is None, "password must be invalidated after OAuth link"
assert db.get_user_by_session(ok_token) is None, "pre-link session must be revoked"
db.close_pool()
print("PG_LIVE_OK", applied)
"""


def test_migrations_and_auth_on_live_postgres():
    url = (os.environ.get("GK_TEST_DATABASE_URL") or "").strip()
    if not url:
        pytest.skip("GK_TEST_DATABASE_URL not set; live PostgreSQL check runs in CI")
    env = dict(os.environ, DATABASE_URL=url, GK_ROOT=ROOT)
    env.pop("GAJKESARI_DB_PATH", None)
    proc = subprocess.run([sys.executable, "-c", _LIVE_SCRIPT], env=env, capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0 and "PG_LIVE_OK" in proc.stdout, proc.stdout + proc.stderr
