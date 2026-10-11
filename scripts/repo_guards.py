#!/usr/bin/env python3
"""Repository guards, run in CI (`.github/workflows/guards.yml`) and by
`backend/tests/unit/test_repo_guards.py`.

Standard library only. Exit code 1 and a list of findings when a rule is broken.

  naming     The project is SevoAI. The old blueprint's working title must not appear in tracked files.
  secrets    No private keys, service-role/secret keys, provider API keys or committed .env files.
  ai-boundary  The AI gateway (backend/app/ai) is the only door to a model provider, and it speaks plain
             HTTP. So: no provider SDK dependency or import anywhere, no bare provider key names (the key is
             OPENAI_API_KEY, read in settings only), no provider endpoint outside the adapter,
             config and tests, and no pgvector/vector column outside the one reviewed reference-evidence migration
             (a local deterministic embedder; no provider embeddings). This replaced
             the Phase 2 rule that forbade any AI code; the boundary is now "AI only through the gateway".
  cloud-deploy  The manual Supabase Cloud deployment workflow stays manual-only, forward-only, pinned to the
             AdvisorAI project, serialized, and reads its credentials only from GitHub secrets.
"""

import base64
import json
import re
import subprocess
import sys
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# The retired working title, spelled so this file does not trip its own rule.
_FORBIDDEN_NAME = re.compile("med" + r"[ _-]?" + "clarity", re.IGNORECASE)

_TEXT_SUFFIXES = {
    ".py",
    ".ts",
    ".tsx",
    ".mts",
    ".js",
    ".mjs",
    ".json",
    ".toml",
    ".yml",
    ".yaml",
    ".md",
    ".sql",
    ".txt",
    ".css",
    ".html",
    ".example",
    ".cfg",
    ".ini",
    ".lock",
    ".conf",
}
_SKIP_PARTS = {"node_modules", ".next", ".git", "uv.lock", "package-lock.json"}

_SECRET_PATTERNS: dict[str, re.Pattern[str]] = {
    "private key": re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA |ENCRYPTED )?PRIVATE KEY-----"),
    "Supabase secret key": re.compile(r"\bsb_secret_[A-Za-z0-9_-]{8,}"),
    "OpenAI-style key": re.compile(r"\bsk-[A-Za-z0-9_-]{20,}"),
    "Google API key": re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b"),
    "Google OAuth client secret": re.compile(r"\bGOCSPX-[A-Za-z0-9_-]{20,}"),
    "GitHub token": re.compile(r"\b(?:ghp|gho|ghs|ghu|github_pat)_[A-Za-z0-9_]{30,}"),
    "Supabase access token": re.compile(r"\bsbp_[A-Za-z0-9]{20,}"),
    "Slack token": re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}"),
    "AWS access key": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
}
_JWT = re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.(eyJ[A-Za-z0-9_-]{8,})\.[A-Za-z0-9_-]{8,}")

# ai-boundary: package names (dependency files), identifiers (code/config) and provider endpoints.
_AI_PACKAGES = re.compile(
    r"(?i)(?<![\w-])(openai|anthropic|@anthropic-ai/sdk|google-generativeai|google-genai|@google/generative-ai|"
    r"@google/genai|@ai-sdk/[\w-]+|litellm|langchain[\w-]*|llama[-_]index|cohere|mistralai|sentence-transformers|"
    r"pgvector|tiktoken|vertexai|google-cloud-aiplatform)(?![\w-])"
)
_AI_ENV_NAMES = re.compile(
    r"\b(OPENAI_API_KEY|ANTHROPIC_API_KEY|GEMINI_API_KEY|GOOGLE_API_KEY|AZURE_OPENAI\w*|COHERE_API_KEY|"
    r"MISTRAL_API_KEY|OPENROUTER_API_KEY|GROQ_API_KEY)\b"
)
_AI_ENDPOINTS = re.compile(
    r"(?i)api\.openai\.com|api\.anthropic\.com|generativelanguage\.googleapis\.com|api\.cohere\.(?:ai|com)"
)
# The only files that may name a provider endpoint: the adapter, the settings default, the tests of both.
_ENDPOINT_ALLOWLIST = {
    "backend/app/ai/providers/openai.py",
    "backend/app/ai/providers/gemini.py",
    "backend/app/core/config.py",
    "backend/tests/unit/test_ai_openai_adapter.py",
    "backend/tests/unit/test_luna_provider.py",
    "backend/tests/unit/test_gemini_provider.py",
    "backend/tests/unit/test_ai_config.py",
}
_AI_SQL = re.compile(r"(?i)\bcreate\s+extension\b[^;]*\bvector\b|\bvector\s*\(\s*\d+\s*\)")
# The single migration allowed to use pgvector: curated synthetic reference chunks (never patient data), embedded by
# the local deterministic embedder. Any other vector column is a new decision and a new entry here.
_VECTOR_SQL_ALLOWLIST = {
    "supabase/migrations/20261013000001_reference_chunks.sql",
    "supabase/tests/database/10_reference_chunks.test.sql",
}
_DEPENDENCY_FILES = {"pyproject.toml", "package.json", "requirements.txt", "requirements-dev.txt"}
# Files that may name provider env vars: the Supabase CLI's own Studio setting, and the guard + its tests.
_AI_ALLOWLIST = {
    "supabase/config.toml",
    "scripts/repo_guards.py",
    "backend/tests/unit/test_repo_guards.py",
}
# The variables the provider keys are read from (backend OPENAI_API_KEY and GEMINI_API_KEY). It may be NAMED only where the key is
# declared and documented: the settings that read it, the operator status text, the example env file, the Render blueprint and the tests
# that set it. Anywhere else
# (code reading os.environ, the frontend, n8n, other config) the bare name is still refused.
_KEY_NAME_ALLOWLIST = {
    "backend/app/core/config.py",
    "backend/app/ai/status.py",  # tells the operator which variable to set
    "backend/.env.example",
    "render.yaml",
    "backend/tests/smoke/conftest.py",
    "backend/tests/unit/test_ai_config.py",
    "backend/tests/unit/test_privacy_bypass.py",
    "backend/tests/unit/test_secret_leaks.py",
    "backend/tests/unit/test_luna_provider.py",
    "backend/tests/unit/test_gemini_provider.py",
}
# Docs may describe the future AI phase.
_DOC_SUFFIXES = {".md"}


CLOUD_DEPLOY_WORKFLOW = ".github/workflows/supabase-cloud-deploy.yml"
CLOUD_PROJECT_REF = "mutwtdtqohmhsrgrkvwd"
# Anything that could change or discard data, or replay history, is refused in the cloud workflow.
_CLOUD_FORBIDDEN = re.compile(
    r"(?i)\bdb\s+reset\b|\bdb\s+(?:push|pull|remote)\b[^\n]*--(?:include-all|include-roles|include-seed|force)\b"
    r"|\bmigration\s+(?:repair|squash)\b|\bdb\s+(?:execute|query)\b|\bpsql\b|\bdrop\s+(?:table|schema|database)\b"
    r"|\btruncate\b|\bsupabase\s+(?:projects\s+delete|branches\s+delete)\b"
)
_CLOUD_SECRET_NAMES = ("SUPABASE_ACCESS_TOKEN", "SUPABASE_DB_PASSWORD")


_ALLOWED_KEY_NAMES = {"OPENAI_API_KEY", "GEMINI_API_KEY"}


def _only_openai_key_name(line: str) -> bool:
    """True if every provider key name on the line is one the backend settings may read (OPENAI_API_KEY for the
    OpenAI adapter, GEMINI_API_KEY for the Gemini adapter)."""
    return {m.group(0) for m in _AI_ENV_NAMES.finditer(line)} <= _ALLOWED_KEY_NAMES


def check_cloud_deploy(text: str) -> list[str]:
    """Problems with the cloud deployment workflow's text (empty when it is as designed)."""
    problems: list[str] = []
    triggers = re.search(r"(?m)^on:\s*\n((?:[ \t]+.*\n|\n)+)", text)
    keys = re.findall(r"(?m)^  ([a-z_]+):", triggers.group(1)) if triggers else []
    if keys != ["workflow_dispatch"]:
        problems.append(f"must be workflow_dispatch only (found triggers: {keys or 'none'})")
    if not re.search(
        r"(?m)^concurrency:\s*\n\s+group: supabase-cloud-deploy\s*\n\s+cancel-in-progress: false", text
    ):
        problems.append("needs the serial concurrency guard (cancel-in-progress: false)")
    if f"SUPABASE_PROJECT_REF: {CLOUD_PROJECT_REF}" not in text:
        problems.append("SUPABASE_PROJECT_REF must be the AdvisorAI project")
    if re.search(r"--project-ref\s+(?!\"\$SUPABASE_PROJECT_REF\")", text):
        problems.append("link only to $SUPABASE_PROJECT_REF")
    if "supabase db push" not in text:
        problems.append("must deploy with `supabase db push`")
    for line in text.splitlines():
        if _CLOUD_FORBIDDEN.search(line):
            problems.append(f"forbidden command: {line.strip()[:80]}")
    # IPv4 session pooler only: GitHub runners have no IPv6, and the direct host is IPv6-only. Every command that
    # talks to the database goes through the resolved pooler URL, which is masked, and nothing may name the direct host.
    if "bash scripts/supabase-pooler-url.sh" not in text:
        problems.append("must resolve the session pooler URL with scripts/supabase-pooler-url.sh")
    if '::add-mask::$DB_URL' not in text:
        problems.append("the pooler URL must be masked (::add-mask::$DB_URL)")
    if re.search(r"(?i)\bdb\.[a-z0-9]{20}\.supabase\.(?:co|com)\b", text):
        problems.append("must never use the IPv6-only direct database host")
    for line in text.splitlines():
        stripped = line.strip()
        if re.match(r"(?:\S+\s*\|\s*)?supabase (?:migration list|db push)\b", stripped) and '--db-url "$DB_URL"' not in stripped:
            problems.append(f"database commands must use --db-url \"$DB_URL\": {stripped[:80]}")
        if "::add-mask::" not in stripped and re.search(r"(?i)\b(?:echo|printf)\b[^\n]*\$\{?DB_URL\b", stripped):
            problems.append("the pooler URL must never be echoed")
    for name in _CLOUD_SECRET_NAMES:
        if f"${{{{ secrets.{name} }}}}" not in text:
            problems.append(f"{name} must come from `${{{{ secrets.{name} }}}}`")
        for line in text.splitlines():
            if re.match(rf"\s*{name}:\s*(?!\$\{{\{{ secrets\.{name} \}}\}}\s*$)\S", line):
                problems.append(f"{name} must not be set to a literal")
    return problems


DB_BACKUP_WORKFLOW = ".github/workflows/supabase-db-backup.yml"
_BACKUP_FORBIDDEN = re.compile(
    r"(?i)\bdb\s+(?:push|reset)\b|\bmigration\s+(?:repair|squash)\b|(?-i:(?:^|[|;&]\s*)\s*(?:/\S+/)?pg_restore\b)|\bpg_dumpall\b"
    r"|\b(?:insert|update|delete|drop|truncate|alter|create)\s+(?:into|from|table|schema|database|role|table)\b"
    r"|\bcurl\b|\bwget\b|\baws\s+s3\b|\bgsutil\b"
)


def check_db_backup(text: str) -> list[str]:
    """The one-time backup workflow: manual, read-only, encrypted before storage, pooler-only, nothing plaintext out."""
    problems: list[str] = []
    triggers = re.search(r"(?m)^on:\s*\n((?:[ \t]+.*\n|\n)+)", text)
    keys = re.findall(r"(?m)^  ([a-z_]+):", triggers.group(1)) if triggers else []
    if keys != ["workflow_dispatch"]:
        problems.append(f"must be workflow_dispatch only (found triggers: {keys or 'none'})")
    if f"SUPABASE_PROJECT_REF: {CLOUD_PROJECT_REF}" not in text:
        problems.append("SUPABASE_PROJECT_REF must be the AdvisorAI project")
    if "bash scripts/supabase-pooler-url.sh" not in text or "::add-mask::$DB_URL" not in text:
        problems.append("must resolve and mask the session pooler URL")
    if re.search(r"(?i)\bdb\.[a-z0-9]{20}\.supabase\.(?:co|com)\b", text):
        problems.append("must never use the IPv6-only direct database host")
    if "bash scripts/db-backup.sh" not in text:
        problems.append("must create the backup with scripts/db-backup.sh (which encrypts before storage)")
    if "BACKUP_AGE_RECIPIENT: ${{ vars.BACKUP_AGE_PUBLIC_KEY }}" not in text:
        problems.append("the age PUBLIC key must come from the BACKUP_AGE_PUBLIC_KEY repository variable")
    if re.search(r"(?i)age[-_ ]?(?:private|secret)|AGE-SECRET-KEY|\bage\s+(?:-d|--decrypt)\b|secrets\.BACKUP", text):
        problems.append("the private key must never be in GitHub, and the workflow must not decrypt")
    for line in text.splitlines():
        if _BACKUP_FORBIDDEN.search(line) and not line.lstrip().startswith("#"):
            problems.append(f"forbidden command: {line.strip()[:80]}")
        if re.search(r"(?i)\b(?:echo|printf)\b[^\n]*\$\{?DB_URL\b", line) and "::add-mask::" not in line:
            problems.append("the pooler URL must never be echoed")
    uploads = re.findall(r"(?s)uses: actions/upload-artifact@v4\s+with:.*?path: \|\n((?:\s+backup-out/\S+\n)+)", text)
    paths = [p.strip() for block in uploads for p in block.splitlines() if p.strip()]
    if not paths or any(not re.fullmatch(r"backup-out/(?:\*\.dump\.age|manifest\.json|SHA256SUMS)", p) for p in paths):
        problems.append("only the encrypted dump, the manifest and the checksum may be uploaded")
    if "uses: actions/upload-artifact@v4" in text and "retention-days" not in text:
        problems.append("the artifact needs an explicit retention period")
    if f"${{{{ secrets.SUPABASE_DB_PASSWORD }}}}" not in text:
        problems.append("SUPABASE_DB_PASSWORD must come from `${{ secrets.SUPABASE_DB_PASSWORD }}`")
    return problems


KEY_SETUP_WORKFLOW = ".github/workflows/backup-key-setup.yml"
KEY_SETUP_BRANCH = "ops/backup-key-setup"
_KEY_SETUP_FORBIDDEN = re.compile(
    r"(?i)netlify|render_|render\.com|supabase_|supabase\s+(?:link|db|projects)|\bnpm\b|\bnpx\b|\bdocker\b|\bcurl\b|\bwget\b|\bgh\s+(?:secret|variable|api)\b"
    r"|\bgit\s+push\b|pull_request|workflow_dispatch|schedule:"
)


def check_key_setup(text: str) -> list[str]:
    """The one-time key setup workflow: runs only for one throwaway branch, deploys nothing, and the private key leaves
    the runner only encrypted with the owner's passphrase."""
    problems: list[str] = []
    triggers = re.search(r"(?m)^on:\s*\n((?:[ \t]+.*\n|\n)+)", text)
    block = triggers.group(1) if triggers else ""
    keys = re.findall(r"(?m)^  ([a-z_]+):", block)
    branches = re.findall(r"(?m)^      - (\S+)\s*$", block)
    if keys != ["push"] or branches != [KEY_SETUP_BRANCH]:
        problems.append(f"must run only on push to {KEY_SETUP_BRANCH} (found {keys}, {branches})")
    if not re.search(r"(?m)^permissions:\s*\n\s+contents: read\s*$", text):
        problems.append("permissions must be contents: read only")
    for line in text.splitlines():
        if line.lstrip().startswith("#"):
            continue
        if _KEY_SETUP_FORBIDDEN.search(line):
            problems.append(f"forbidden in the key setup: {line.strip()[:80]}")
    secrets_used = set(re.findall(r"secrets\.([A-Za-z0-9_]+)", text))
    if secrets_used != {"BACKUP_KEY_WRAP_PASSPHRASE"}:
        problems.append(f"may use only the BACKUP_KEY_WRAP_PASSPHRASE secret (found {sorted(secrets_used)})")
    if "bash scripts/backup-key-setup.sh" not in text:
        problems.append("must generate the key with scripts/backup-key-setup.sh")
    if re.search(r"(?i)AGE-SECRET-KEY|\bcat\s+\S*identity|\bage\s+-d\b|(?<![.\w-])gpg\s+-", text):
        problems.append("the workflow must not handle or print the private key itself")
    if not re.search(r"(?m)^\s+retention-days: 3\s*$", text):
        problems.append("the artifact must be kept for 3 days")
    uploads = re.findall(r"(?s)uses: actions/upload-artifact@v4\s+with:.*?path: \|\n((?:\s+key-out/\S+\n)+)", text)
    paths = sorted(p.strip() for block_ in uploads for p in block_.splitlines() if p.strip())
    if paths != ["key-out/PUBLIC_KEY.txt", "key-out/sevoai-backup-private-key.gpg"]:
        problems.append("only the passphrase-encrypted private key and the public key may be uploaded")
    return problems


@dataclass(frozen=True, slots=True)
class Finding:
    rule: str
    path: str
    line: int
    message: str

    def __str__(self) -> str:
        return f"[{self.rule}] {self.path}:{self.line}: {self.message}"


N8N_WORKFLOW_DIR = "n8n/workflows/"
_N8N_ENV_ALLOWED = {
    "ADVISORAI_N8N_HMAC_SECRET",
    "ADVISORAI_API_BASE_URL",
    "ADVISORAI_N8N_MAX_CLOCK_SKEW_SECONDS",
}
_N8N_FORBIDDEN_NODE = re.compile(r"(?i)langchain|openai|anthropic|\.postgres|\.supabase|mongodb|mysql|redis")


def check_n8n(text: str) -> list[str]:
    """n8n orchestrates; it never holds a credential, a model provider, a database or an absolute URL."""
    problems: list[str] = []
    if '"credentials"' in text:
        problems.append("an n8n workflow export must not embed credentials (create them in n8n by name)")
    if re.search(r"https?://", text):
        problems.append("an n8n workflow must not hard-code a URL (use ADVISORAI_API_BASE_URL)")
    for node_type in re.findall(r'"type":\s*"([^"]+)"', text):
        if _N8N_FORBIDDEN_NODE.search(node_type):
            problems.append(
                f"n8n node type {node_type!r} is a provider or database node (use the backend API)"
            )
    for var in sorted(set(re.findall(r"\$env\.([A-Za-z0-9_]+)", text)) - _N8N_ENV_ALLOWED):
        problems.append(f"n8n workflow reads an environment variable that is not on the allow-list: {var}")
    return problems


def _jwt_role(payload_b64: str) -> str | None:
    try:
        raw = base64.urlsafe_b64decode(payload_b64 + "=" * (-len(payload_b64) % 4))
        role = json.loads(raw).get("role")
        return role if isinstance(role, str) else None
    except (ValueError, AttributeError):
        return None


def scan(files: dict[str, str]) -> list[Finding]:
    """`files` maps a repository-relative path to its text."""
    findings: list[Finding] = []
    key_setup = files.get(KEY_SETUP_WORKFLOW)
    if key_setup is not None:
        findings.extend(Finding("key-setup", KEY_SETUP_WORKFLOW, 1, p) for p in check_key_setup(key_setup))
    backup = files.get(DB_BACKUP_WORKFLOW)
    if backup is not None:
        findings.extend(Finding("db-backup", DB_BACKUP_WORKFLOW, 1, p) for p in check_db_backup(backup))
    for path, text in sorted(files.items()):
        name = path.rsplit("/", 1)[-1]
        suffix = Path(path).suffix
        if name == ".env" or (name.startswith(".env.") and name != ".env.example"):
            findings.append(Finding("secrets", path, 1, "an environment file must not be committed"))
        for number, line in enumerate(text.splitlines(), start=1):
            if _FORBIDDEN_NAME.search(line):
                findings.append(Finding("naming", path, number, "the project is named SevoAI"))
            for label, pattern in _SECRET_PATTERNS.items():
                if pattern.search(line):
                    findings.append(Finding("secrets", path, number, f"looks like a {label}"))
            for match in _JWT.finditer(line):
                if _jwt_role(match.group(1)) == "service_role":
                    findings.append(Finding("secrets", path, number, "a service_role JWT"))
            if path in _AI_ALLOWLIST or suffix in _DOC_SUFFIXES:
                continue
            endpoint_ok = path in _ENDPOINT_ALLOWLIST or suffix == ".yaml" or name == ".env.example"
            if _AI_ENDPOINTS.search(line) and not endpoint_ok:
                findings.append(
                    Finding("ai-boundary", path, number, "provider endpoint outside the gateway adapter")
                )
            if name in _DEPENDENCY_FILES and _AI_PACKAGES.search(line):
                findings.append(
                    Finding("ai-boundary", path, number, "AI provider SDK / embedding dependency (use HTTP)")
                )
            elif suffix in {".py", ".ts", ".tsx", ".mts", ".mjs", ".js"} and re.search(
                r"""(?:import|from|require\()\s*['"]?\s*(?:openai|anthropic|google\.generativeai|google\.genai|"""
                r"""@anthropic-ai|@google/generative-ai|@ai-sdk|litellm|langchain|pgvector)\b""",
                line,
            ):
                findings.append(
                    Finding("ai-boundary", path, number, "AI provider SDK import (use the gateway)")
                )
            if _AI_ENV_NAMES.search(line) and not (
                path in _KEY_NAME_ALLOWLIST and _only_openai_key_name(line)
            ):
                findings.append(
                    Finding(
                        "ai-boundary",
                        path,
                        number,
                        "AI provider key name outside the settings (only OPENAI_API_KEY or GEMINI_API_KEY, in the settings)",
                    )
                )
            if suffix == ".sql" and path not in _VECTOR_SQL_ALLOWLIST and _AI_SQL.search(line):
                findings.append(
                    Finding(
                        "ai-boundary",
                        path,
                        number,
                        "pgvector / vector column outside the reviewed reference-evidence migration",
                    )
                )
    cloud = files.get(CLOUD_DEPLOY_WORKFLOW)
    if cloud is not None:
        findings.extend(
            Finding("cloud-deploy", CLOUD_DEPLOY_WORKFLOW, 1, p) for p in check_cloud_deploy(cloud)
        )
    for path, text in sorted(files.items()):
        if path.startswith(N8N_WORKFLOW_DIR) and path.endswith(".json"):
            findings.extend(Finding("n8n", path, 1, p) for p in check_n8n(text))
    return findings


def tracked_files(root: Path = ROOT) -> dict[str, str]:
    listing = subprocess.run(
        ["git", "ls-files", "-z"], cwd=root, capture_output=True, check=True, text=True
    ).stdout.split("\0")
    files: dict[str, str] = {}
    for rel in filter(None, listing):
        parts = set(Path(rel).parts) | {Path(rel).name}
        if parts & _SKIP_PARTS:
            continue
        path = root / rel
        if path.suffix not in _TEXT_SUFFIXES and path.name not in {
            ".gitignore",
            ".gitattributes",
            ".env.example",
        }:
            continue
        try:
            files[rel] = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
    return files


def main(argv: Iterable[str] = ()) -> int:
    del argv
    findings = scan(tracked_files())
    for finding in findings:
        print(finding)
    if findings:
        print(f"\n{len(findings)} finding(s).", file=sys.stderr)
        return 1
    print("repo guards: ok (naming, secrets, ai-boundary, cloud-deploy, db-backup, key-setup, n8n)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
