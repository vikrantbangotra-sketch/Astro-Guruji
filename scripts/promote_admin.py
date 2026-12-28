#!/usr/bin/env python3
"""
scripts/promote_admin.py - Explicit, auditable administrator bootstrap CLI.

Promotes an existing verified account to role='admin' by its immutable user_id
and immediately revokes all active sessions for that user so they re-authenticate
freshly. Replaces insecure unverified email-matching auto-elevation.

Usage:
  python scripts/promote_admin.py --list
  python scripts/promote_admin.py --user-id usr_xxxxxxxxxxxx --confirm
"""

import argparse
import os
import sys

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

import db  # noqa: E402


def list_users():
    db.init_db()
    with db._db_conn() as conn:
        rows = db._exec(
            conn,
            "SELECT id, email, display_name, role, email_verified, created_at FROM users ORDER BY created_at ASC",
        ).fetchall()
    if not rows:
        print("No users found in database.")
        return
    print(f"{'USER_ID':<22} {'ROLE':<10} {'VERIFIED':<9} {'EMAIL':<35} {'CREATED_AT'}")
    print("-" * 102)
    for r in rows:
        d = db._row_to_dict(r)
        ver = "yes" if d.get("email_verified") else "no"
        print(f"{d['id']:<22} {d['role']:<10} {ver:<9} {d['email']:<35} {d['created_at']}")


def promote_by_user_id(user_id, verify_email=False):
    db.init_db()
    uid = str(user_id or "").strip()
    if not uid:
        raise ValueError("Provide a non-empty --user-id.")
    with db._db_conn() as conn:
        row = db._exec(
            conn,
            "SELECT id, email, role, email_verified FROM users WHERE id = ?",
            (uid,),
        ).fetchone()
        if not row:
            raise ValueError(f"User ID '{uid}' not found.")
        u = db._row_to_dict(row)
        if not u.get("email_verified") and not verify_email:
            raise ValueError(
                f"Refusing to promote unverified account '{uid}'. Verify ownership via Google OAuth or pass --verify-email."
            )
        if verify_email and not u.get("email_verified"):
            db._exec(
                conn,
                "UPDATE users SET role = 'admin', email_verified = 1, cred_version = cred_version + 1 WHERE id = ?",
                (uid,),
            )
        else:
            db._exec(
                conn,
                "UPDATE users SET role = 'admin', cred_version = cred_version + 1 WHERE id = ?",
                (uid,),
            )
        revoked = db._exec(conn, "DELETE FROM sessions WHERE user_id = ?", (uid,)).rowcount
        conn.commit()
    print(
        f"Promoted user_id={u['id']} ({u['email']}) from role='{u['role']}' to role='admin'. "
        f"Revoked {revoked} existing session(s)."
    )


def main():
    parser = argparse.ArgumentParser(description="Promote a verified Gajkesari user to admin by immutable user_id.")
    parser.add_argument("--list", action="store_true", help="List existing users with their immutable user_id and role.")
    parser.add_argument("--user-id", default="", help="Immutable users.id value to promote to admin.")
    parser.add_argument("--verify-email", action="store_true", help="Mark email as verified out-of-band during promotion.")
    parser.add_argument("--confirm", action="store_true", help="Required flag to apply the role change.")
    args = parser.parse_args()

    if args.list:
        list_users()
        return

    if not args.user_id:
        parser.error("Provide --list or --user-id <id> --confirm")
    if not args.confirm:
        parser.error("Pass --confirm to execute admin promotion and session revocation.")

    promote_by_user_id(args.user_id, verify_email=args.verify_email)


if __name__ == "__main__":
    main()
