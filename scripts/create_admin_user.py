#!/usr/bin/env python3
"""Utility: create an admin user record with an API key.

Usage:
  python3 scripts/create_admin_user.py --id admin --name "Admin User"

This will print the created api_key; store it securely and set BACKEND_API_KEY in the Next.js env.
"""
import argparse
import secrets
import sys

from mku_agents.tools import shared_tools


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--id", required=True, help="admin_user_id value to store")
    p.add_argument("--name", required=False, default=None, help="display name")
    args = p.parse_args()

    api_key = secrets.token_urlsafe(32)

    try:
        with shared_tools._connect_db() as conn:
            conn.execute(
                "INSERT INTO admin_users (admin_user_id, api_key, display_name) VALUES (%s, %s, %s)",
                (args.id, api_key, args.name),
            )
            conn.commit()
        print("Created admin user:")
        print("  admin_user_id:", args.id)
        print("  display_name:", args.name)
        print("  api_key:", api_key)
    except Exception as e:
        print("Failed to create admin user:", e, file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()
