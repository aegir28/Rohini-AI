"""Launch preflight: is this deployment ready to run with GPT-6 Luna on synthetic data?

    cd backend && uv run python scripts/preflight.py

Run it where the backend's environment variables are set (or export them first). It prints PASS / FAIL / SKIP per check
and a final line. It NEVER prints a value: only the names of variables and a yes/no. The OpenAI key is used for one tiny
synthetic request (the word "ping") and is never shown, logged or written; an error prints the HTTP status only.

Checks
  1. required environment variable NAMES are present (a yes/no each)
  2. switches: provider is openai, data mode is synthetic_only, the synthetic-only opt-in is on, docs are off, payments state
  3. CORS: explicit https origins, no wildcard, no trailing slash; optionally a live OPTIONS request per origin
     (set ROHINI_API_BASE_URL to enable it)
  4. migrations: every file in supabase/migrations is recorded as applied (set ROHINI_PREFLIGHT_DATABASE_URL to a
     postgres URL that can read supabase_migrations.schema_migrations; otherwise SKIP)
  5. one tiny synthetic call to the model proves the key works

Exit code 0 only when nothing FAILED (a SKIP is not a pass: it is printed so you can see it).
"""

import asyncio
import os
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

import asyncpg
import httpx
import yaml

ROOT = Path(__file__).resolve().parents[2]

REQUIRED = (
    "ADVISORAI_DATABASE_URL",
    "ADVISORAI_SYSTEM_DATABASE_URL",
    "ADVISORAI_SUPABASE_URL",
    "ADVISORAI_SUPABASE_JWKS_URL",
    "ADVISORAI_SUPABASE_JWT_ISSUER",
    "ADVISORAI_SUPABASE_SERVICE_ROLE_KEY",
    "ADVISORAI_AUDIT_IP_HMAC_SECRET",
    "ADVISORAI_CORS_ORIGINS",
)


def truthy(value: str | None) -> bool:
    return (value or "").strip().lower() in {"1", "true", "yes", "on"}


def check_names(env: dict[str, str]) -> list[tuple[str, bool]]:
    return [(name, bool(env.get(name, "").strip())) for name in REQUIRED]


def check_switches(env: dict[str, str]) -> list[tuple[str, bool, str]]:
    """(label, ok, note). Values are compared, never shown."""
    payments = truthy(env.get("ADVISORAI_PAYMENTS_ENABLED"))
    return [
        ("AI provider is openai", env.get("ADVISORAI_AI_PROVIDER", "").strip() == "openai", ""),
        (
            "data mode is synthetic_only",
            env.get("ADVISORAI_DATA_MODE", "synthetic_only").strip() == "synthetic_only",
            "",
        ),
        ("OpenAI synthetic-only opt-in is on", truthy(env.get("ADVISORAI_OPENAI_SYNTHETIC_ONLY")), ""),
        ("API docs are off", not truthy(env.get("ADVISORAI_DOCS_ENABLED", "true")), ""),
        ("environment is production", env.get("ADVISORAI_ENVIRONMENT", "").strip() == "production", ""),
        ("payments switch (informational)", True, "ON" if payments else "OFF"),
    ]


def check_cors(raw: str) -> list[tuple[str, bool]]:
    origins = [o.strip() for o in raw.split(",") if o.strip()]
    out: list[tuple[str, bool]] = [("at least one origin is listed", bool(origins))]
    out.append(("no wildcard", "*" not in raw))
    out.append(("no trailing slash", not any(o.endswith("/") for o in origins)))
    bad = [
        o
        for o in origins
        if urlparse(o).scheme != "https" and urlparse(o).hostname not in {"localhost", "127.0.0.1"}
    ]
    out.append(("every origin is https (localhost excepted)", not bad))
    out.append(
        (
            "no localhost origin in production",
            not any(urlparse(o).hostname in {"localhost", "127.0.0.1"} for o in origins),
        )
    )
    return out


def migration_versions() -> list[str]:
    return sorted(
        re.match(r"(\d+)_", p.name).group(1)
        for p in (ROOT / "supabase" / "migrations").glob("*.sql")
        if re.match(r"\d+_", p.name)
    )  # type: ignore[union-attr]


def luna_model() -> str:
    registry = yaml.safe_load((ROOT / "registry" / "models.yaml").read_text(encoding="utf-8"))
    return str(registry["routes"]["openai"][1])


class Report:
    def __init__(self) -> None:
        self.failed = 0

    def line(self, status: str, label: str, note: str = "") -> None:
        print(f"{status:<5} {label}" + (f"  [{note}]" if note else ""))
        if status == "FAIL":
            self.failed += 1


async def applied_versions(url: str) -> set[str]:
    dsn = url.replace("postgresql+asyncpg://", "postgresql://")
    connection = await asyncpg.connect(dsn, timeout=20)
    try:
        rows = await connection.fetch("select version from supabase_migrations.schema_migrations")
    finally:
        await connection.close()
    return {str(r["version"]) for r in rows}


async def model_call() -> tuple[str, str, str]:
    """(status, label, note). Uses the backend's own Settings (which read the provider key) and provider adapter; the key
    is never read here by name, shown, logged or written, and an error shows only a short code."""
    from pydantic import ValidationError

    from app.ai.providers.openai import OpenAIChatProvider, OpenAIProvider
    from app.ai.types import AIError, ChatMessage, ModelRequest
    from app.core.config import Settings

    label = "the key works for the Luna model"
    try:
        settings = Settings(_env_file=None)
    except ValidationError as exc:
        fields = sorted({".".join(str(p) for p in e["loc"]) for e in exc.errors()})
        return "FAIL", "the backend settings load", "invalid: " + ", ".join(fields)[:120]
    if settings.openai_api_key is None:
        return "FAIL", label, "no key"
    provider_cls = (
        OpenAIChatProvider if getattr(settings, "openai_api", "responses") == "chat" else OpenAIProvider
    )
    provider = provider_cls(settings.openai_api_key)
    request = ModelRequest(
        model=luna_model(),
        messages=(ChatMessage("user", "Reply with the single word: ping"),),
        max_output_tokens=64,
        timeout_s=60.0,
    )
    try:
        answer = await provider.complete(request)
    except AIError as exc:
        return "FAIL", label, f"code {exc.code}"
    return (
        ("PASS", label, "")
        if answer.finish_reason in {"stop", "length"}
        else ("FAIL", label, "no usable answer")
    )


def main() -> int:
    env = dict(os.environ)
    r = Report()

    print("1. Environment variable names")
    for name, present in check_names(env):
        r.line("PASS" if present else "FAIL", name, "set" if present else "MISSING")

    print("2. Switches")
    for label, ok, note in check_switches(env):
        r.line("PASS" if ok else "FAIL", label, note)

    print("3. CORS")
    raw = env.get("ADVISORAI_CORS_ORIGINS", "")
    for label, ok in check_cors(raw):
        r.line("PASS" if ok else "FAIL", label)
    base = env.get("ROHINI_API_BASE_URL", "").rstrip("/")
    if base:
        for origin in [o.strip() for o in raw.split(",") if o.strip()]:
            try:
                resp = httpx.options(
                    f"{base}/me",
                    headers={
                        "Origin": origin,
                        "Access-Control-Request-Method": "GET",
                        "Access-Control-Request-Headers": "authorization",
                    },
                    timeout=20,
                )
                ok = resp.headers.get("access-control-allow-origin") == origin
            except httpx.HTTPError:
                ok = False
            r.line("PASS" if ok else "FAIL", "live CORS preflight accepted for an origin")
    else:
        r.line("SKIP", "live CORS preflight", "set ROHINI_API_BASE_URL to enable")

    print("4. Migrations")
    db = env.get("ROHINI_PREFLIGHT_DATABASE_URL", "")
    if db:
        try:
            applied = asyncio.run(applied_versions(db))
            missing = [v for v in migration_versions() if v not in applied]
            r.line(
                "PASS" if not missing else "FAIL",
                "every migration file is recorded as applied",
                f"{len(missing)} missing" if missing else "",
            )
        except (
            OSError,
            ValueError,
            TimeoutError,
            asyncpg.PostgresError,
        ):  # a FAIL line, never a stack trace that might echo the URL
            r.line("FAIL", "could not read the applied migrations", "connection failed")
    else:
        r.line("SKIP", "applied migrations", "set ROHINI_PREFLIGHT_DATABASE_URL to enable")

    print("5. One tiny synthetic call to the model (through the app's own settings and provider adapter)")
    r.line(*asyncio.run(model_call()))

    print("RESULT: " + ("PASS" if not r.failed else f"FAIL ({r.failed} check(s))"))
    return 1 if r.failed else 0


if __name__ == "__main__":
    sys.exit(main())
