"""Private file storage abstraction. Files are stored by RANDOM id (never by user-supplied name).
LocalBlobStore: dev/tests (tested). SupabaseBlobStore: adapter over the Storage REST API (NOT TESTED: no online
Supabase in this phase). Keys are '<user_id>/<case_id>/<random>' so the bucket policy can match on the first folder."""
from __future__ import annotations

import os
import secrets
from pathlib import Path
from typing import Protocol

import httpx


class BlobStore(Protocol):
    def put(self, user_id: str, case_id: str, data: bytes) -> str: ...
    def get(self, path: str) -> bytes: ...
    def delete(self, path: str) -> None: ...
    def delete_prefix(self, prefix: str) -> int: ...
    def list(self, prefix: str = "") -> list[str]: ...


def _check_part(s: str) -> str:
    if not s or "/" in s or "\\" in s or s in (".", "..") or "\x00" in s:
        raise ValueError("bad path part")
    return s


class LocalBlobStore:
    def __init__(self, root: str | Path) -> None:
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        os.chmod(self.root, 0o700)

    def _p(self, path: str) -> Path:
        p = (self.root / path).resolve()
        if self.root.resolve() not in p.parents:
            raise ValueError("path escapes storage root")
        return p

    def put(self, user_id: str, case_id: str, data: bytes) -> str:
        key = f"{_check_part(user_id)}/{_check_part(case_id)}/{secrets.token_hex(16)}"
        p = self._p(key)
        for d in (p.parent.parent, p.parent):
            d.mkdir(exist_ok=True)
            os.chmod(d, 0o700)
        fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        return key

    def get(self, path: str) -> bytes:
        return self._p(path).read_bytes()

    def delete(self, path: str) -> None:
        self._p(path).unlink(missing_ok=True)

    def delete_prefix(self, prefix: str) -> int:
        d = self._p(prefix)
        n = 0
        if d.is_dir():
            for f in sorted(d.rglob("*"), reverse=True):
                if f.is_file():
                    f.unlink()
                    n += 1
                else:
                    f.rmdir()
            d.rmdir()
        return n

    def list(self, prefix: str = "") -> list[str]:
        base = self._p(prefix) if prefix else self.root
        return sorted(f.relative_to(self.root).as_posix() for f in base.rglob("*") if f.is_file()) if base.exists() else []


class SupabaseBlobStore:
    """NOT TESTED. Uses env names SUPABASE_URL and SUPABASE_SERVICE_KEY (server only) and bucket 'case-files'."""

    def __init__(self, base_url: str | None = None, service_key: str | None = None, bucket: str = "case-files",
                 transport: httpx.BaseTransport | None = None) -> None:
        self.base = (base_url or os.environ["SUPABASE_URL"]).rstrip("/") + "/storage/v1"
        self.bucket = bucket
        key = service_key or os.environ.get("SUPABASE_SERVICE_KEY", "")
        self._h = {"Authorization": f"Bearer {key}", "apikey": key}
        self._client = httpx.Client(transport=transport, timeout=30)

    def put(self, user_id: str, case_id: str, data: bytes) -> str:
        key = f"{_check_part(user_id)}/{_check_part(case_id)}/{secrets.token_hex(16)}"
        r = self._client.post(f"{self.base}/object/{self.bucket}/{key}", content=data,
                              headers={**self._h, "Content-Type": "application/octet-stream"})
        r.raise_for_status()
        return key

    def get(self, path: str) -> bytes:
        r = self._client.get(f"{self.base}/object/{self.bucket}/{path}", headers=self._h)
        r.raise_for_status()
        return r.content

    def delete(self, path: str) -> None:
        self._client.request("DELETE", f"{self.base}/object/{self.bucket}", headers=self._h,
                             json={"prefixes": [path]}).raise_for_status()

    def delete_prefix(self, prefix: str) -> int:
        names = self.list(prefix)
        if names:
            self._client.request("DELETE", f"{self.base}/object/{self.bucket}", headers=self._h,
                                 json={"prefixes": names}).raise_for_status()
        return len(names)

    def list(self, prefix: str = "") -> list[str]:
        r = self._client.post(f"{self.base}/object/list/{self.bucket}", headers=self._h,
                              json={"prefix": prefix, "limit": 1000})
        r.raise_for_status()
        return [f"{prefix.rstrip('/')}/{o['name']}" for o in r.json()]
