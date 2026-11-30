#!/usr/bin/env python3
"""Print a DEV access token (HS256) for the LOCAL backend, for the app's debug-only "Dev login".

Usage:  SUPABASE_JWT_SECRET=<same throwaway secret the local backend runs with> python dev_token.py [user-uuid] [ttl_hours]

The secret is read ONLY from the environment (never from a file, never printed, never committed). The token has the
claims the backend requires (rohini/auth.py): sub (UUID), aud "authenticated", exp, role "authenticated".
Never use this against the live service: the live project has a different, real secret.
Needs PyJWT (installed with the backend: `pip install -e v2/backend`).
"""
from __future__ import annotations

import os
import sys
import time
import uuid

import jwt

DEFAULT_USER = "00000000-0000-4000-8000-0000000000a1"  # fake user, fixed so cases survive between runs


def make_token(secret: str, sub: str = DEFAULT_USER, ttl_hours: float = 24.0, now: int | None = None) -> str:
    sub = str(uuid.UUID(sub))  # validates the UUID
    now = int(time.time()) if now is None else now
    payload = {"sub": sub, "aud": "authenticated", "role": "authenticated", "iat": now, "exp": now + int(ttl_hours * 3600)}
    return jwt.encode(payload, secret, algorithm="HS256")


def main(argv: list[str]) -> int:
    secret = os.environ.get("SUPABASE_JWT_SECRET", "")
    if not secret:
        print("error: set env SUPABASE_JWT_SECRET (same throwaway value the local backend uses)", file=sys.stderr)
        return 2
    sub = argv[1] if len(argv) > 1 else DEFAULT_USER
    ttl = float(argv[2]) if len(argv) > 2 else 24.0
    print(make_token(secret, sub, ttl))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
