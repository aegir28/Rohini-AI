"""Deleting a sign-in account through the Supabase Auth admin API (service-role key, backend only).

Nothing here puts a URL, a key or a response body into an error message or a log line."""

import uuid
from typing import Protocol

import httpx

from app.core.config import Settings


class AuthAdminError(Exception):
    """The admin call failed. The message never contains a URL, a key or a body."""


class AuthAdmin(Protocol):
    async def delete_user(self, user_id: uuid.UUID) -> None:
        """Remove the auth user. One that is already gone is not an error (a retry may repeat this)."""
        ...


class SupabaseAuthAdmin:
    def __init__(self, settings: Settings, http: httpx.AsyncClient) -> None:
        if settings.supabase_url is None or settings.supabase_service_role_key is None:
            raise ValueError("account deletion requires supabase_url and supabase_service_role_key")
        self._base = f"{settings.supabase_url.rstrip('/')}/auth/v1/admin"
        key = settings.supabase_service_role_key.get_secret_value()
        self._headers = {"Authorization": f"Bearer {key}", "apikey": key}
        self._http = http

    async def delete_user(self, user_id: uuid.UUID) -> None:
        try:
            response = await self._http.delete(
                f"{self._base}/users/{user_id}", headers=self._headers, timeout=15.0
            )
        except httpx.HTTPError as exc:
            raise AuthAdminError(f"auth admin request failed ({type(exc).__name__})") from None
        if response.status_code == 404:
            return
        if response.status_code >= 400:
            raise AuthAdminError(f"auth admin request failed with status {response.status_code}")
