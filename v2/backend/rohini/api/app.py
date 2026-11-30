"""FastAPI app: every endpoint of docs/05-api-contract.md (base path /v1)."""
from __future__ import annotations

import asyncio
import logging
import re
import time
from contextlib import asynccontextmanager
from typing import Any, Callable

from fastapi import FastAPI, File, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from starlette.exceptions import HTTPException as StarletteHTTPException

from ..auth import AuthError, JwtVerifier, bearer_token
from ..blobstore import BlobStore, LocalBlobStore
from ..db import open_db
from ..gateway import ModelGateway
from ..uploadguard import MAX_BYTES
from .errors import ApiError, install_scrubber
from .service import ApiSettings, Service, VERSION

LOG = logging.getLogger("rohini.api")
_TOKEN_PATH = re.compile(r"/share/[^/?]+")


def create_app(settings: ApiSettings | None = None, *, db=None, blob: BlobStore | None = None,
               verifier: JwtVerifier | None = None,
               gateway_factory: Callable[[], ModelGateway] | None = None, database_url: str | None = None,
               storage_dir: str | None = None) -> FastAPI:
    import os
    install_scrubber()
    settings = settings or ApiSettings.from_env()
    db = db or open_db(database_url if database_url is not None else os.environ.get("DATABASE_URL"))
    blob = blob or LocalBlobStore(storage_dir or os.environ.get("ROHINI_STORAGE_DIR", "/tmp/rohini_storage"))
    verifier = verifier or JwtVerifier()
    svc = Service(db, blob, settings, gateway_factory)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        info = await svc.recover()
        LOG.info("startup recovery resumed=%s marked_incomplete=%s", info["resumed"], info["marked_incomplete"])
        yield
        for t in list(svc.tasks.values()):
            t.cancel()                         # DB state stays 'running'; the next start resumes it

    app = FastAPI(title="Rohini AI v2", version=VERSION, lifespan=lifespan, docs_url=None, redoc_url=None,
                  openapi_url=None)
    app.state.service = svc

    # ------------------------------------------------------------ errors
    @app.exception_handler(ApiError)
    async def _api_error(_r: Request, e: ApiError):
        headers = {"Retry-After": str(e.retry_after_s)} if e.retry_after_s else None
        return JSONResponse(e.body(), status_code=e.status, headers=headers)

    @app.exception_handler(RequestValidationError)
    async def _val(_r: Request, _e: RequestValidationError):
        return JSONResponse(ApiError("validation").body(), status_code=422)

    @app.exception_handler(StarletteHTTPException)
    async def _http(_r: Request, e: StarletteHTTPException):
        code = "forbidden_not_found" if e.status_code in (404, 405) else "validation"
        err = ApiError(code)
        return JSONResponse(err.body(), status_code=404 if code == "forbidden_not_found" else 422)

    @app.exception_handler(Exception)
    async def _any(_r: Request, e: Exception):
        LOG.error("unhandled type=%s", type(e).__name__)
        return JSONResponse(ApiError("run_failed").body(), status_code=500)

    @app.middleware("http")
    async def _access_log(request: Request, call_next):
        t0 = time.monotonic()
        resp = await call_next(request)
        LOG.info("%s %s -> %s %dms", request.method, _TOKEN_PATH.sub("/share/[token]", request.url.path),
                 resp.status_code, int((time.monotonic() - t0) * 1000))
        return resp

    def user(request: Request) -> str:
        try:
            return verifier.verify(bearer_token(request.headers.get("authorization"))).sub
        except AuthError:
            raise ApiError("unauthorized") from None

    async def body(request: Request) -> Any:
        try:
            return await request.json()
        except Exception:
            raise ApiError("validation") from None

    P = "/v1"

    @app.get(f"{P}/health")
    async def health():
        return {"status": "ok", "version": VERSION}

    @app.post(f"{P}/cases", status_code=201)
    async def create_case(request: Request):
        uid = user(request)
        svc.rate(uid, "write")
        b = await body(request)
        return svc.create_case(uid, b.get("language") if isinstance(b, dict) else None)

    @app.get(f"{P}/cases")
    async def list_cases(request: Request):
        uid = user(request)
        svc.rate(uid, "read")
        return [svc.case_shape(c) for c in svc.repo.list_cases(uid)]

    @app.get(f"{P}/cases/{{cid}}")
    async def get_case(cid: str, request: Request):
        uid = user(request)
        svc.rate(uid, "read")
        return svc.case_shape(svc.case_or_404(uid, cid))

    @app.delete(f"{P}/cases/{{cid}}", status_code=204)
    async def delete_case(cid: str, request: Request):
        uid = user(request)
        svc.rate(uid, "write")
        await svc.delete_case(uid, cid)
        return Response(status_code=204)

    @app.post(f"{P}/cases/{{cid}}/documents", status_code=201)
    async def upload(cid: str, request: Request):
        uid = user(request)                         # authenticate BEFORE the body is read or parsed (review M1)
        svc.rate(uid, "upload")
        try:
            declared = int(request.headers.get("content-length", ""))
        except ValueError:
            raise ApiError("validation") from None
        if declared > MAX_BYTES + 256 * 1024:       # refused before reading; multipart overhead allowed
            raise ApiError("file_too_large")
        try:
            form = await request.form()
        except Exception:
            raise ApiError("validation") from None
        file = form.get("file")
        if file is None or not hasattr(file, "read"):
            raise ApiError("validation")
        data = await file.read()
        return await svc.add_document(uid, cid, getattr(file, "filename", None), data)

    @app.get(f"{P}/cases/{{cid}}/documents")
    async def list_documents(cid: str, request: Request):
        uid = user(request)
        svc.rate(uid, "read")
        return svc.documents(uid, cid)

    @app.delete(f"{P}/cases/{{cid}}/documents/{{did}}", status_code=204)
    async def delete_doc(cid: str, did: str, request: Request):
        uid = user(request)
        svc.rate(uid, "write")
        svc.delete_document(uid, cid, did)
        return Response(status_code=204)

    @app.post(f"{P}/cases/{{cid}}/analyze", status_code=202)
    async def analyze(cid: str, request: Request):
        uid = user(request)
        svc.rate(uid, "analyze")
        raw = await request.body()
        goal = None
        if raw.strip():
            b = await body(request)
            if not isinstance(b, dict) or not isinstance(b.get("goal_text", ""), (str, type(None))):
                raise ApiError("validation")
            goal = b.get("goal_text")
        return svc.start_analyze(uid, cid, goal)

    @app.get(f"{P}/cases/{{cid}}/status")
    async def status(cid: str, request: Request):
        uid = user(request)
        svc.rate(uid, "read")
        return svc.status(uid, cid)

    @app.get(f"{P}/cases/{{cid}}/facts")
    async def facts(cid: str, request: Request):
        uid = user(request)
        svc.rate(uid, "read")
        return svc.facts(uid, cid)

    @app.patch(f"{P}/cases/{{cid}}/facts/{{fid}}")
    async def patch_fact(cid: str, fid: str, request: Request):
        uid = user(request)
        svc.rate(uid, "write")
        return await svc.patch_fact(uid, cid, fid, await body(request))

    @app.get(f"{P}/cases/{{cid}}/questions")
    async def questions(cid: str, request: Request):
        uid = user(request)
        svc.rate(uid, "read")
        return svc.questions(uid, cid)

    @app.post(f"{P}/cases/{{cid}}/answers", status_code=202)
    async def answers(cid: str, request: Request):
        uid = user(request)
        svc.rate(uid, "analyze")
        b = await body(request)
        return svc.start_answers(uid, cid, b.get("answers") if isinstance(b, dict) else None)

    @app.get(f"{P}/cases/{{cid}}/result")
    async def result(cid: str, request: Request):
        uid = user(request)
        svc.rate(uid, "read")
        return svc.result(uid, cid)

    @app.post(f"{P}/cases/{{cid}}/retry", status_code=202)
    async def retry(cid: str, request: Request):
        uid = user(request)
        svc.rate(uid, "analyze")
        return svc.retry(uid, cid)

    @app.post(f"{P}/cases/{{cid}}/chat")
    async def chat(cid: str, request: Request):
        uid = user(request)
        svc.rate(uid, "chat")
        b = await body(request)
        return await svc.chat(uid, cid, b.get("message") if isinstance(b, dict) else None)

    @app.post(f"{P}/cases/{{cid}}/share", status_code=201)
    async def share(cid: str, request: Request):
        uid = user(request)
        svc.rate(uid, "write")
        return svc.create_share(uid, cid)

    @app.delete(f"{P}/cases/{{cid}}/share/{{token}}", status_code=204)
    async def unshare(cid: str, token: str, request: Request):
        uid = user(request)
        svc.rate(uid, "write")
        svc.delete_share(uid, cid, token)
        return Response(status_code=204)

    @app.get(f"{P}/share/{{token}}")
    async def shared(token: str, request: Request):
        ra = svc.share_limit(request.client.host if request.client else "?")
        if ra is not None:
            raise ApiError("rate_limited", ra)
        return svc.shared_result(token)

    return app
