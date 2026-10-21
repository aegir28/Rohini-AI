"""Rate limits on uploads, chat, payments, analyses and failed sign-ins: over the limit is 429 with Retry-After, a
different caller is unaffected, the window slides, and a normal request below the limit is untouched."""

import httpx
import pytest
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

from app.core.ratelimit import RateLimitMiddleware, SlidingWindow

pytestmark = pytest.mark.anyio


@pytest.fixture(scope="module")
def anyio_backend() -> str:
    return "asyncio"


def client(clock: list[float]) -> httpx.AsyncClient:
    async def ok(_: Request) -> Response:
        return JSONResponse({"ok": True})

    async def denied(_: Request) -> Response:
        return JSONResponse({"error": "no"}, status_code=401)

    app = Starlette(
        routes=[
            Route("/api/v1/cases/c1/chat", ok, methods=["POST"]),
            Route("/api/v1/cases/c1/documents/upload-url", ok, methods=["POST"]),
            Route("/api/v1/credits/orders", ok, methods=["POST"]),
            Route("/api/v1/me", denied, methods=["GET"]),
        ]
    )
    app.add_middleware(RateLimitMiddleware, window=SlidingWindow(lambda: clock[0]))
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t")


async def test_chat_is_limited_per_caller_and_the_window_slides() -> None:
    clock = [0.0]
    async with client(clock) as c:
        mine = {"Authorization": "Bearer a"}
        statuses = [(await c.post("/api/v1/cases/c1/chat", headers=mine)).status_code for _ in range(21)]
        assert statuses[:20] == [200] * 20 and statuses[20] == 429
        over = await c.post("/api/v1/cases/c1/chat", headers=mine)
        assert over.status_code == 429 and int(over.headers["retry-after"]) >= 1
        assert over.json()["error"]["code"] == "HTTP_ERROR"
        other = await c.post("/api/v1/cases/c1/chat", headers={"Authorization": "Bearer b"})
        assert other.status_code == 200  # another caller is not affected
        clock[0] = 61.0
        assert (await c.post("/api/v1/cases/c1/chat", headers=mine)).status_code == 200


async def test_payment_and_upload_have_their_own_buckets() -> None:
    clock = [0.0]
    async with client(clock) as c:
        h = {"Authorization": "Bearer a"}
        pay = [(await c.post("/api/v1/credits/orders", headers=h)).status_code for _ in range(11)]
        assert pay[:10] == [200] * 10 and pay[10] == 429
        assert (await c.post("/api/v1/cases/c1/documents/upload-url", headers=h)).status_code == 200


async def test_repeated_failed_sign_ins_from_one_address_are_stopped() -> None:
    clock = [0.0]
    async with client(clock) as c:
        codes = [
            (await c.get("/api/v1/me", headers={"Authorization": "Bearer bad"})).status_code
            for _ in range(22)
        ]
        assert codes[:20] == [401] * 20 and codes[20] == 429
        assert (
            await c.post("/api/v1/cases/c1/chat", headers={"Authorization": "Bearer x"})
        ).status_code == 429
