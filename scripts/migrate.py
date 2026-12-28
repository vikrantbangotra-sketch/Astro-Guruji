#!/usr/bin/env python3
"""
scripts/migrate.py - Standalone idempotent database migration runner for Gajkesari.

Run during Render/AWS release phase before web workers start so concurrent workers
do not race schema initialization. Uses PostgreSQL advisory locking via db.init_db().
"""

import os
import sys

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

import db  # noqa: E402


def main():
    db.init_db(force=True)
    applied = db.list_applied_migrations()
    print(f"Database ready ({db.get_backend_name()}). Applied migrations ({len(applied)}):")
    for m in applied:
        print(f"  - {m['version']} ({m['applied_at']})")
    db.close_pool()


if __name__ == "__main__":
    main()
