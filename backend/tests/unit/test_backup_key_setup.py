"""The one-time backup key setup: scripts/backup-key-setup.sh and its workflow.

Runs the REAL script with throwaway passphrases. It checks that only the passphrase-encrypted private key and the public
key are produced, that the wrapped key round-trips, that nothing secret reaches the output or the logs, and that the
workflow can neither deploy nor run from anywhere but one throwaway branch. Nothing here touches GitHub or Supabase."""

import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests.unit import test_repo_guards as g

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "scripts" / "backup-key-setup.sh"
WORKFLOW = ".github/workflows/backup-key-setup.yml"
PASSPHRASE = "correct horse battery staple 9731"  # a throwaway used only by this test

needs_tools = pytest.mark.skipif(
    not all(shutil.which(b) for b in ("age", "age-keygen", "gpg", "shred")), reason="needs age, gpg and shred"
)


def run(out: Path, passphrase: str | None, shm: Path | None = None) -> subprocess.CompletedProcess[str]:
    env = {"PATH": os.environ["PATH"], "OUT_DIR": str(out), "HOME": str(out.parent)}
    if passphrase is not None:
        env["BACKUP_KEY_WRAP_PASSPHRASE"] = passphrase
    if shm is not None:
        env["SHM_DIR"] = str(shm)
    return subprocess.run(["bash", str(SCRIPT)], env=env, capture_output=True, text=True, check=False)


def unwrap(wrapped: Path, passphrase: str, dest: Path) -> subprocess.CompletedProcess[bytes]:
    home = dest.parent / "gpghome"
    home.mkdir(mode=0o700, exist_ok=True)
    return subprocess.run(
        ["gpg", "--homedir", str(home), "--batch", "--yes", "--quiet", "--pinentry-mode", "loopback",
         "--passphrase-fd", "0", "--decrypt", "--no-symkey-cache", "-o", str(dest), str(wrapped)],
        input=passphrase.encode(), capture_output=True, check=False,
    )  # fmt: skip


@needs_tools
def test_only_the_encrypted_private_key_and_the_public_key_are_produced(tmp_path: Path) -> None:
    out = tmp_path / "out"
    done = run(out, PASSPHRASE)
    assert done.returncode == 0, done.stderr
    assert sorted(p.name for p in out.iterdir()) == ["PUBLIC_KEY.txt", "sevoai-backup-private-key.gpg"]
    public = (out / "PUBLIC_KEY.txt").read_text().strip()
    assert re.fullmatch(r"age1[0-9a-z]{58}", public)
    wrapped = (out / "sevoai-backup-private-key.gpg").read_bytes()
    assert b"AGE-SECRET-KEY" not in wrapped and PASSPHRASE.encode() not in wrapped
    # nothing secret in anything the job could log
    assert "AGE-SECRET-KEY" not in done.stdout + done.stderr and PASSPHRASE not in done.stdout + done.stderr
    assert public in done.stderr  # the public key is printed on purpose


@needs_tools
def test_the_wrapped_key_round_trips_and_works_for_backups(tmp_path: Path) -> None:
    out = tmp_path / "out"
    assert run(out, PASSPHRASE).returncode == 0
    public = (out / "PUBLIC_KEY.txt").read_text().strip()
    identity = tmp_path / "identity.txt"
    assert unwrap(out / "sevoai-backup-private-key.gpg", PASSPHRASE, identity).returncode == 0
    assert identity.read_text().count("AGE-SECRET-KEY-") == 1
    derived = subprocess.run(["age-keygen", "-y", str(identity)], capture_output=True, text=True, check=False)
    assert derived.stdout.strip() == public
    data = tmp_path / "data.txt"
    data.write_text("a backup would be here")
    enc = tmp_path / "data.age"
    assert subprocess.run(["age", "-r", public, "-o", str(enc), str(data)], check=False).returncode == 0
    dec = tmp_path / "data.out"
    assert (
        subprocess.run(["age", "-d", "-i", str(identity), "-o", str(dec), str(enc)], check=False).returncode
        == 0
    )
    assert dec.read_text() == data.read_text()


@needs_tools
def test_a_wrong_passphrase_cannot_open_the_wrapped_key(tmp_path: Path) -> None:
    out = tmp_path / "out"
    assert run(out, PASSPHRASE).returncode == 0
    assert (
        unwrap(out / "sevoai-backup-private-key.gpg", PASSPHRASE + "x", tmp_path / "nope.txt").returncode != 0
    )
    assert not (tmp_path / "nope.txt").exists()


@needs_tools
@pytest.mark.parametrize("bad", ["", "short passphrase", "a" * 40, "ab" * 20, "x" * 23])
def test_a_weak_or_missing_passphrase_generates_nothing(tmp_path: Path, bad: str) -> None:
    out = tmp_path / "out"
    done = run(out, bad if bad else None)
    assert done.returncode != 0 and not out.exists()


@needs_tools
def test_two_runs_make_different_keys_and_no_plaintext_is_left_in_ram_storage(tmp_path: Path) -> None:
    shm = tmp_path / "shm"
    shm.mkdir()
    a, b = tmp_path / "a", tmp_path / "b"
    assert run(a, PASSPHRASE, shm).returncode == 0 and run(b, PASSPHRASE, shm).returncode == 0
    assert (a / "PUBLIC_KEY.txt").read_text() != (b / "PUBLIC_KEY.txt").read_text()
    assert list(shm.iterdir()) == []


# --- the workflow text -------------------------------------------------------------------------------------------


def workflow_text() -> str:
    return (ROOT / WORKFLOW).read_text(encoding="utf-8")


def test_the_workflow_is_as_designed() -> None:
    text = workflow_text()
    assert g.guards.check_key_setup(text) == []
    assert "push:\n    branches:\n      - ops/backup-key-setup" in text
    assert "secrets.BACKUP_KEY_WRAP_PASSPHRASE" in text and "retention-days: 3" in text


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("  push:\n    branches:\n      - ops/backup-key-setup", "  push:\n    branches:\n      - develop"),
        ("  push:\n    branches:\n      - ops/backup-key-setup", "  push:\n    branches:\n      - '**'"),
        (
            "  push:\n    branches:\n      - ops/backup-key-setup",
            "  pull_request:\n  push:\n    branches:\n      - ops/backup-key-setup",
        ),
        (
            "  push:\n    branches:\n      - ops/backup-key-setup",
            "  workflow_dispatch:\n  push:\n    branches:\n      - ops/backup-key-setup",
        ),
        ("  contents: read", "  contents: write"),
        ("retention-days: 3", "retention-days: 30"),
        (
            "            key-out/PUBLIC_KEY.txt",
            "            key-out/PUBLIC_KEY.txt\n            key-out/identity.txt",
        ),
        (
            "          age --version",
            "          age --version\n          curl -X POST https://api.netlify.com/api/v1/sites/x/builds",
        ),
        ("          age --version", "          npx netlify deploy --prod"),
        ("          age --version", "          gh secret set BACKUP_AGE_PRIVATE_KEY < key-out/x"),
        (
            "secrets.BACKUP_KEY_WRAP_PASSPHRASE }}\n          OUT_DIR",
            "secrets.BACKUP_KEY_WRAP_PASSPHRASE }}\n          X: ${{ secrets.SUPABASE_DB_PASSWORD }}\n          OUT_DIR",
        ),
        (
            "          cat key-setup.log",
            "          cat key-setup.log\n          gpg --decrypt key-out/sevoai-backup-private-key.gpg",
        ),
    ],
)
def test_the_workflow_guard_refuses_unsafe_changes(old: str, new: str) -> None:
    text = workflow_text()
    assert old in text
    assert g.guards.check_key_setup(text.replace(old, new, 1)) != []
