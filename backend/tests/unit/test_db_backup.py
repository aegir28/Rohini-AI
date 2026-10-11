"""The one-time encrypted database backup (scripts/db-backup.sh and its workflow).

Runs the REAL script against a throwaway local PostgreSQL, then decrypts with a throwaway age key, restores into a second
database and compares. Skipped when no PostgreSQL server binaries / age are installed. Nothing here touches Supabase."""

import json
import os
import shutil
import subprocess
import tempfile
import time
from collections.abc import Iterator
from pathlib import Path

import pytest

from tests.unit import test_repo_guards as g

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "scripts" / "db-backup.sh"
WORKFLOW = ".github/workflows/supabase-db-backup.yml"


def pg_bin() -> Path | None:
    for d in sorted(Path("/usr/lib/postgresql").glob("*/bin"), reverse=True):
        if (d / "initdb").exists() and (d / "pg_ctl").exists():
            return d
    return None


PG = pg_bin()
pytestmark = pytest.mark.skipif(
    PG is None or not shutil.which("age") or not shutil.which("age-keygen") or not shutil.which("jq"),
    reason="needs local PostgreSQL server binaries, age and jq",
)


def sh(cmd: list[str], *, user: str | None = None, **kw: object) -> subprocess.CompletedProcess[str]:
    if user and os.geteuid() == 0:
        cmd = ["runuser", "-u", user, "--", *cmd]
    return subprocess.run(cmd, capture_output=True, text=True, check=False, timeout=60, **kw)  # type: ignore[call-overload,no-any-return]


@pytest.fixture(scope="module")
def server() -> Iterator[tuple[str, Path]]:
    assert PG is not None
    root = Path(
        tempfile.mkdtemp(prefix="sevoai-pg-")
    )  # a short path whose parents the postgres user can enter
    run_as = "postgres" if os.geteuid() == 0 else None
    if run_as:
        root.chmod(0o755)
        shutil.chown(root, user="postgres")
    data = root / "data"
    sock = root / "sock"
    sock.mkdir()
    if run_as:
        shutil.chown(sock, user="postgres")
    assert (
        sh([str(PG / "initdb"), "-D", str(data), "-A", "trust", "-U", "postgres"], user=run_as).returncode
        == 0
    )
    started = sh(
        [
            str(PG / "pg_ctl"),
            "-D",
            str(data),
            "-l",
            str(
                root / "server.log"
            ),  # the server must not inherit the test's pipes (it would never let go of them)
            "-o",
            f"-p 55432 -k {sock} -c listen_addresses=127.0.0.1",
            "-w",
            "start",
        ],
        user=run_as,
    )
    assert started.returncode == 0, started.stderr
    base = "postgresql://postgres@127.0.0.1:55432"
    psql = str(PG / "psql")
    for db in ("source", "restored"):
        assert sh([psql, f"{base}/postgres", "-c", f"create database {db}"]).returncode == 0
    setup = """
        create schema auth; create schema storage;
        create table auth.users (id uuid primary key, email text);
        create table storage.objects (id uuid primary key, name text);
        create table public.cases (id uuid primary key, title text);
        create table public.documents (id uuid primary key, case_id uuid references public.cases(id), name text);
        create table public.workflow_runs (id uuid primary key, status text);
        create table public.model_usage (id bigserial primary key, cost int);
        insert into auth.users select gen_random_uuid(), 'u' || g || '@example.test' from generate_series(1, 3) g;
        insert into storage.objects select gen_random_uuid(), 'o' || g from generate_series(1, 12) g;
        insert into public.cases select gen_random_uuid(), 'Case ' || g from generate_series(1, 5) g;
        insert into public.documents select gen_random_uuid(), (select id from public.cases limit 1), 'd' || g from generate_series(1, 12) g;
        insert into public.workflow_runs select gen_random_uuid(), 'complete' from generate_series(1, 5) g;
        insert into public.model_usage(cost) select g from generate_series(1, 40) g;
    """
    assert sh([psql, f"{base}/source", "-v", "ON_ERROR_STOP=1", "-c", setup]).returncode == 0
    yield base, PG
    sh([str(PG / "pg_ctl"), "-D", str(data), "-m", "immediate", "stop"], user=run_as)
    shutil.rmtree(root, ignore_errors=True)


def keypair(tmp: Path) -> tuple[str, Path]:
    key = tmp / "test.key"
    done = sh(["age-keygen", "-o", str(key)])
    public = next(line.split()[-1] for line in done.stderr.splitlines() if "public key" in line.lower())
    return public, key


def backup(base: str, pgdir: Path, recipient: str, out: Path, **env: str) -> subprocess.CompletedProcess[str]:
    full = {
        "PATH": f"{pgdir}:/usr/bin:/bin:/usr/local/bin",
        "DB_URL": f"{base}/source",
        "BACKUP_AGE_RECIPIENT": recipient,
        "OUT_DIR": str(out),
        **env,
    }
    return subprocess.run(["bash", str(SCRIPT)], env=full, capture_output=True, text=True, check=False)


def test_the_backup_is_encrypted_checked_restorable_and_leaves_no_plaintext(
    server: tuple[str, Path], tmp_path: Path
) -> None:
    base, pgdir = server
    recipient, key = keypair(tmp_path)
    out = tmp_path / "out"
    done = backup(base, pgdir, recipient, out)
    assert done.returncode == 0, done.stderr

    files = sorted(p.name for p in out.iterdir())
    assert (
        files[0] == "SHA256SUMS"
        and files[1] == "manifest.json"
        and files[2].endswith(".dump.age")
        and len(files) == 3
    )
    enc = out / files[2]
    assert enc.read_bytes()[:21] == b"age-encryption.org/v1" and b"PGDMP" not in enc.read_bytes()[:64]
    assert (
        "postgresql://" not in done.stderr and "postgresql://" not in done.stdout
    )  # the URL is never printed

    manifest = json.loads((out / "manifest.json").read_text())
    assert manifest["row_counts"] == {
        "public.cases": 5,
        "public.documents": 12,
        "public.workflow_runs": 5,
        "public.model_usage": 40,
        "auth.users": 3,
        "storage.objects": 12,
    }
    assert "public.cases" in manifest["table_data_entries"] and manifest["toc_entries"] >= 10
    assert "example.test" not in json.dumps(manifest)  # no row contents in the manifest
    assert (
        subprocess.run(["sha256sum", "--check", "--status", "SHA256SUMS"], cwd=out, check=False).returncode
        == 0
    )

    # Restore proof: decrypt with the private key, verify the plaintext hash, restore elsewhere and compare counts.
    plain = tmp_path / "restored.dump"
    assert sh(["age", "-d", "-i", str(key), "-o", str(plain), str(enc)]).returncode == 0
    assert sh(["sha256sum", str(plain)]).stdout.split()[0] == manifest["plaintext_sha256"]
    restore = sh(
        [
            str(pgdir / "pg_restore"),
            "--no-owner",
            "--clean",
            "--if-exists",
            "--dbname",
            f"{base}/restored",
            str(plain),
        ]
    )
    assert restore.returncode == 0, restore.stderr
    for table, expected in manifest["row_counts"].items():
        got = sh([str(pgdir / "psql"), f"{base}/restored", "-At", "-c", f"select count(*) from {table}"])
        assert int(got.stdout) == expected, table

    # Nobody without the private key can read it.
    other_pub, other_key = keypair(tmp_path / "..")
    assert sh(["age", "-d", "-i", str(other_key), "-o", str(tmp_path / "nope"), str(enc)]).returncode != 0
    assert other_pub != recipient


@pytest.mark.parametrize("bad", ["", "not-a-key", "age1short", "ssh-ed25519 AAAA"])
def test_a_missing_or_malformed_public_key_stops_before_any_dump(
    server: tuple[str, Path], tmp_path: Path, bad: str
) -> None:
    base, pgdir = server
    out = tmp_path / "out"
    done = backup(base, pgdir, bad, out)
    assert done.returncode != 0 and not out.exists()


def test_an_unreachable_database_writes_nothing(server: tuple[str, Path], tmp_path: Path) -> None:
    _, pgdir = server
    recipient, _ = keypair(tmp_path)
    out = tmp_path / "out"
    done = backup(
        "postgresql://postgres@127.0.0.1:1",
        pgdir,
        recipient,
        out,
        DB_URL="postgresql://postgres@127.0.0.1:1/x",
    )
    assert done.returncode != 0
    assert not list(out.glob("*.age")) if out.exists() else True


def test_the_plaintext_dump_is_removed_from_ram_storage_on_exit(
    server: tuple[str, Path], tmp_path: Path
) -> None:
    base, pgdir = server
    recipient, _ = keypair(tmp_path)
    shm = tmp_path / "shm"
    shm.mkdir()
    done = backup(base, pgdir, recipient, tmp_path / "out", SHM_DIR=str(shm))
    assert done.returncode == 0, done.stderr
    time.sleep(0.1)
    assert list(shm.iterdir()) == []


# --- the workflow text -------------------------------------------------------------------------------------------


def workflow_text() -> str:
    return (ROOT / WORKFLOW).read_text(encoding="utf-8")


def test_the_backup_workflow_is_manual_encrypted_and_uses_only_the_pooler() -> None:
    text = workflow_text()
    assert g.guards.check_db_backup(text) == []
    # started by hand, or by a push to exactly two throwaway branches: the dry run and the real run
    assert "push:\n    branches:\n      - ops/db-backup-dry-run\n      - ops/db-backup-run" in text
    assert "ops/db-backup-dry-run) dry=true" in text and "ops/db-backup-run) dry=false" in text


def test_a_branch_that_is_not_one_of_the_two_cannot_pick_a_mode() -> None:
    assert '*) echo "::error::This branch may not run the backup."; exit 1 ;;' in workflow_text()


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("      - ops/db-backup-run", "      - develop"),
        ("      - ops/db-backup-run", "      - ops/db-backup-run\n      - '**'"),
        ("      - ops/db-backup-dry-run\n", "      - ops/db-backup-dry-run\n      - feat/anything\n"),
        ("on:\n  workflow_dispatch:", "on:\n  pull_request:\n  workflow_dispatch:"),
        ("on:\n  workflow_dispatch:", "on:\n  schedule:\n    - cron: '0 3 * * *'\n  workflow_dispatch:"),
        ("bash scripts/db-backup.sh", 'pg_dump "$DB_URL" > backup-out/plain.dump'),
        (
            "            backup-out/*.dump.age",
            "            backup-out/*.dump\n            backup-out/*.dump.age",
        ),
        (
            "            backup-out/SHA256SUMS",
            "            backup-out/SHA256SUMS\n            backup-out/toc.txt",
        ),
        ('echo "::add-mask::$DB_URL"', "true"),
        (
            "BACKUP_AGE_RECIPIENT: ${{ vars.BACKUP_AGE_PUBLIC_KEY }}",
            "BACKUP_AGE_RECIPIENT: ${{ secrets.BACKUP_AGE_PUBLIC_KEY }}",
        ),
        ("          ls -l backup-out", "          age -d -i key.txt backup-out/x.age"),
        ("          ls -l backup-out", "          curl -T backup-out/x.age https://example.test/upload"),
        ("SUPABASE_PROJECT_REF: mutwtdtqohmhsrgrkvwd", f"SUPABASE_PROJECT_REF: db.{'a' * 20}.supabase.co"),
        ("          retention-days: 30\n", ""),
    ],
)
def test_the_backup_workflow_guard_refuses_unsafe_changes(old: str, new: str) -> None:
    text = workflow_text()
    assert old in text
    assert g.guards.check_db_backup(text.replace(old, new)) != []
