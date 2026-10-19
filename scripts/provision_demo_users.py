"""Create the five Agent Jenny demo users through the Supabase Auth Admin API. Owner-run, never part of the app.

    SUPABASE_URL=https://<ref>.supabase.co SUPABASE_SERVICE_ROLE_KEY=... \\
        python scripts/provision_demo_users.py --domain demo.example.org --out ~/demo-credentials.txt

Each user is an ordinary `authenticated` user (no admin flag, no custom role or claim), email
auto-confirmed, with a strong random password. Passwords are written ONLY to --out (created 0600,
outside the repository) and are never printed, logged or put in a URL. Existing users are left
untouched (idempotent): their password is not reset. The service-role key is read from the
environment only. Synthetic data only; never real patient information.
"""

import argparse
import os
import secrets
import stat
import sys
from pathlib import Path

import httpx

COUNT = 5
NAMES = [f"Agent Jenny Demo User {n:02d}" for n in range(1, COUNT + 1)]


def email_for(n: int, domain: str) -> str:
    return f"sevoai.demo{n:02d}@{domain}"


def new_password() -> str:
    return secrets.token_urlsafe(24)  # 32 chars, ~192 bits


def provision(client: httpx.Client, base: str, key: str, domain: str) -> list[tuple[str, str, str | None]]:
    """(name, email, password-or-None). None means the user already existed and was left untouched."""
    headers = {"apikey": key, "Authorization": f"Bearer {key}"}
    out: list[tuple[str, str, str | None]] = []
    for n, name in enumerate(NAMES, start=1):
        email, password = email_for(n, domain), new_password()
        r = client.post(
            f"{base}/auth/v1/admin/users",
            headers=headers,
            json={
                "email": email,
                "password": password,
                "email_confirm": True,
                "user_metadata": {"full_name": name},
            },
        )
        if r.status_code in (200, 201):
            out.append((name, email, password))
        elif r.status_code == 422 and "already" in r.text.lower():
            out.append((name, email, None))
        else:
            raise SystemExit(
                f"user {n:02d}: the Auth API answered {r.status_code}; nothing further was created"
            )
    return out


def write_credentials(path: Path, rows: list[tuple[str, str, str | None]]) -> None:
    repo = Path(__file__).resolve().parents[1]
    if repo in path.resolve().parents:
        raise SystemExit("--out must be outside the repository")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, stat.S_IRUSR | stat.S_IWUSR)
    with os.fdopen(fd, "w") as f:
        for name, email, password in rows:
            f.write(f"{name}\t{email}\t{password or '(already existed: password unchanged)'}\n")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--domain", required=True, help="a mailbox domain you control")
    ap.add_argument("--out", required=True, type=Path)
    args = ap.parse_args()
    base, key = (
        os.environ.get("SUPABASE_URL", "").rstrip("/"),
        os.environ.get("SUPABASE_SERVICE_ROLE_KEY", ""),
    )
    if not base.startswith("https://") or not key:
        sys.exit("SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY must be set in the environment")
    with httpx.Client(timeout=30) as client:
        rows = provision(client, base, key, args.domain)
    write_credentials(args.out, rows)
    created = sum(p is not None for _, _, p in rows)
    print(f"{created} created, {len(rows) - created} already existed; credentials written to {args.out}")


if __name__ == "__main__":
    main()
