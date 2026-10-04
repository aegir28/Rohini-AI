"""Test doubles for the two Supabase services the live smoke test does not run: Auth's JWKS endpoint and the
Storage API. They are HTTP servers in this process; the backend and the n8n instance under test are REAL."""

import threading
import time
import uuid
from typing import Any

import uvicorn
from fastapi import FastAPI, Response
from jwt.algorithms import ECAlgorithm

from tests.support import KeyPair, make_keypair


class ServerThread:
    def __init__(self, app: FastAPI, port: int) -> None:
        self._server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
        self._thread = threading.Thread(target=self._server.run, daemon=True)

    def start(self) -> None:
        self._thread.start()
        deadline = time.time() + 15
        while not self._server.started:
            if time.time() > deadline:
                raise RuntimeError("stub server did not start")
            time.sleep(0.05)

    def stop(self) -> None:
        self._server.should_exit = True
        self._thread.join(timeout=10)


def jwks_app(keys: KeyPair) -> FastAPI:
    app = FastAPI()
    jwk = ECAlgorithm(ECAlgorithm.SHA256).to_jwk(keys.public_key, as_dict=True)
    jwk.update({"kid": keys.kid, "alg": "ES256", "use": "sig"})

    @app.get("/jwks.json")
    async def _jwks() -> dict[str, Any]:
        return {"keys": [jwk]}

    return app


def storage_app(objects: dict[str, bytes]) -> FastAPI:
    """`GET /storage/v1/object/authenticated/{bucket}/{owner}/{case}/{doc}`: what `read_object` calls."""
    app = FastAPI()

    @app.get("/storage/v1/object/authenticated/{bucket}/{owner}/{case}/{doc}")
    async def _object(bucket: str, owner: str, case: str, doc: str) -> Response:
        data = objects.get(f"{owner}/{case}/{doc}")
        if data is None:
            return Response(status_code=404)
        return Response(content=data, media_type="application/pdf")

    return app


def new_keypair() -> KeyPair:
    return make_keypair(f"smoke-{uuid.uuid4().hex[:6]}")
