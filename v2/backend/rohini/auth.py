"""Supabase JWT verification. HS256 with env SUPABASE_JWT_SECRET; optional JWKS (env SUPABASE_JWKS_URL, or an
injected key set in tests) for RS256/ES256. Checks signature, exp, aud, sub (a UUID). Algorithms are pinned
(never 'none', never confused HS/RS). Tokens are never logged or echoed in errors."""
from __future__ import annotations

import os
import re
from dataclasses import dataclass
from typing import Any

import jwt

_UUID = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")


class AuthError(Exception):
    """Always maps to 401 unauthorized with no detail about why (no oracle for forgers)."""


@dataclass(frozen=True)
class Claims:
    sub: str
    raw: dict[str, Any]


class JwtVerifier:
    def __init__(self, secret: str | None = None, audience: str | None = None, jwks_url: str | None = None,
                 public_keys: dict[str, Any] | None = None, leeway_s: int = 10, issuer: str | None = None) -> None:
        self.issuer = issuer if issuer is not None else os.environ.get("SUPABASE_JWT_ISS")
        self.secret = secret if secret is not None else os.environ.get("SUPABASE_JWT_SECRET")
        self.audience = audience or os.environ.get("SUPABASE_JWT_AUD", "authenticated")
        self.jwks_url = jwks_url if jwks_url is not None else os.environ.get("SUPABASE_JWKS_URL")
        self.public_keys = public_keys or {}      # kid -> key object (tests / pre-fetched)
        self.leeway = leeway_s
        self._jwks_client = jwt.PyJWKClient(self.jwks_url, cache_keys=True, timeout=5) if self.jwks_url else None

    def verify(self, token: str) -> Claims:
        if not token or len(token) > 8192:
            raise AuthError()
        try:
            header = jwt.get_unverified_header(token)
            alg = header.get("alg")
            if alg == "HS256":
                if not self.secret:
                    raise AuthError()
                key: Any = self.secret
                algs = ["HS256"]
            elif alg in ("RS256", "ES256"):
                kid = header.get("kid")
                if kid in self.public_keys:
                    key = self.public_keys[kid]
                elif self._jwks_client is not None:      # NOT TESTED against a real JWKS endpoint
                    key = self._jwks_client.get_signing_key_from_jwt(token).key
                else:
                    raise AuthError()
                algs = [alg]
            else:
                raise AuthError()
            claims = jwt.decode(token, key, algorithms=algs, audience=self.audience, leeway=self.leeway,
                                issuer=self.issuer or None,
                                options={"require": ["exp", "sub", "aud"] + (["iss"] if self.issuer else []),
                                         "verify_signature": True, "verify_exp": True, "verify_aud": True})
            if claims.get("role") != "authenticated":       # anon / service tokens are not user sessions
                raise AuthError()
        except AuthError:
            raise
        except Exception as e:  # noqa: BLE001  (never include the token or the library message)
            raise AuthError() from None
        sub = claims.get("sub")
        if not isinstance(sub, str) or not _UUID.match(sub):
            raise AuthError()
        return Claims(sub=sub.lower(), raw={k: v for k, v in claims.items() if k in ("sub", "aud", "exp", "role")})


def bearer_token(header_value: str | None) -> str:
    if not header_value:
        raise AuthError()
    parts = header_value.split(" ", 1)
    if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1].strip():
        raise AuthError()
    return parts[1].strip()
