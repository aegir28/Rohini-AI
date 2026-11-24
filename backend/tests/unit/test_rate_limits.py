"""Rate limits on uploads, chat, payments, analyses and failed sign-ins: over the limit is 429 with Retry-After, a
different caller is unaffected, the window slides, and a normal request below the limit is untouched."""

import uuid

import httpx
import pytest
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

from app.auth.verifier import AuthError, VerifiedClaims
from app.core.ratelimit import RateLimitMiddleware, SlidingWindow

USERS = {
    "a": uuid.UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"),
    "b": uuid.UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"),
}


class FakeVerifier:
    """Any token that starts with a user's letter verifies as that user ("a", "a-2", "a-refreshed" are one
    person with three sign-ins); everything else is rejected, as a forged token would be."""

    async def verify(self, token: str) -> VerifiedClaims:
        user = USERS.get(token.split("-")[0])
        if user is None:
            raise AuthError("invalid")
        return VerifiedClaims(sub=user, session_id=token)


pytestmark = pytest.mark.anyio


@pytest.fixture(scope="module")
def anyio_backend() -> str:
    return "asyncio"


def client(
    clock: list[float], *, hops: int = 0, peer: tuple[str, int] = ("198.51.100.1", 5000)
) -> httpx.AsyncClient:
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
            Route("/api/v1/shared/{token}", ok, methods=["GET"]),
            Route("/api/v1/shared/{token}/feedback", ok, methods=["POST"]),
        ]
    )
    app.add_middleware(
        RateLimitMiddleware,
        window=SlidingWindow(lambda: clock[0]),
        verifier=FakeVerifier(),  # type: ignore[arg-type]
        trusted_proxy_hops=hops,
    )
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app, client=peer), base_url="http://t")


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


async def test_every_route_has_a_general_per_minute_limit() -> None:
    clock = [0.0]
    async with client(clock) as c:
        mine = {"Authorization": "Bearer a"}
        statuses = [(await c.get("/api/v1/me", headers=mine)).status_code for _ in range(5)]
        assert (
            429 not in statuses
        )  # well under 240 a minute (the route itself answers 401 here, which counts as a failure per address only)
        from app.core.ratelimit import GENERAL

        assert GENERAL.limit == 240 and GENERAL.window_s == 60


async def test_daily_caps_hold_even_when_the_minute_window_slides() -> None:
    clock = [0.0]
    async with client(clock) as c:
        h = {"Authorization": "Bearer a"}
        from app.core.ratelimit import DAILY

        cap = next(r for r in DAILY if r.bucket == "chat_day").limit
        sent = 0
        status = 200
        while status == 200 and sent < cap + 5:
            status = (await c.post("/api/v1/cases/c1/chat", headers=h)).status_code
            sent += 1
            clock[0] += 61.0  # the per-minute window is always empty; only the day cap can stop it
        assert status == 429 and sent == cap + 1
        clock[0] += 86_400
        assert (await c.post("/api/v1/cases/c1/chat", headers=h)).status_code == 200


async def test_the_public_shared_route_is_limited_per_address_with_no_bearer_token() -> None:
    clock = [0.0]
    async with client(clock, hops=1) as c:
        mine = {"X-Forwarded-For": "203.0.113.5"}
        statuses = [(await c.get("/api/v1/shared/sometoken123", headers=mine)).status_code for _ in range(31)]
        assert statuses[:30] == [200] * 30 and statuses[30] == 429
        other = {"X-Forwarded-For": "203.0.113.9"}
        assert (await c.get("/api/v1/shared/sometoken123", headers=other)).status_code == 200


async def test_the_shared_feedback_route_has_its_own_tighter_bucket() -> None:
    clock = [0.0]
    async with client(clock, hops=1) as c:
        mine = {"X-Forwarded-For": "203.0.113.5"}
        statuses = [
            (await c.post("/api/v1/shared/sometoken123/feedback", headers=mine)).status_code
            for _ in range(11)
        ]
        assert statuses[:10] == [200] * 10 and statuses[10] == 429
        # feedback and viewing are separate buckets: the GET limit is untouched by POSTs to the same token
        assert (await c.get("/api/v1/shared/sometoken123", headers=mine)).status_code == 200


async def test_a_new_sign_in_of_the_same_user_does_not_reset_the_bucket() -> None:
    clock = [0.0]
    async with client(clock) as c:
        statuses = []
        for i in range(21):  # every call carries a different (valid) token of the same user
            h = {"Authorization": f"Bearer a-{i}"}
            statuses.append((await c.post("/api/v1/cases/c1/chat", headers=h)).status_code)
        assert statuses[:20] == [200] * 20 and statuses[20] == 429
        # a brand-new token of the same person is still over the limit
        assert (
            await c.post("/api/v1/cases/c1/chat", headers={"Authorization": "Bearer a-fresh"})
        ).status_code == 429
        # a different user is not affected
        assert (
            await c.post("/api/v1/cases/c1/chat", headers={"Authorization": "Bearer b-1"})
        ).status_code == 200


async def test_daily_caps_survive_new_sign_ins() -> None:
    clock = [0.0]
    async with client(clock) as c:
        from app.core.ratelimit import DAILY

        cap = next(r for r in DAILY if r.bucket == "chat_day").limit
        status, sent = 200, 0
        while status == 200 and sent < cap + 5:
            status = (
                await c.post("/api/v1/cases/c1/chat", headers={"Authorization": f"Bearer a-{sent}"})
            ).status_code
            sent += 1
            clock[0] += 61.0
        assert status == 429 and sent == cap + 1


async def test_rotating_invalid_tokens_does_not_reset_an_address_bucket() -> None:
    clock = [0.0]
    async with client(clock) as c:
        statuses = [
            (
                await c.get(
                    "/api/v1/shared/sometoken123",
                    headers={"Authorization": f"Bearer forged-{i}"},
                )
            ).status_code
            for i in range(31)
        ]
        assert statuses[:30] == [200] * 30 and statuses[30] == 429


async def test_a_client_written_forwarded_for_is_ignored_without_trusted_hops() -> None:
    clock = [0.0]
    async with client(clock, hops=0) as c:
        statuses = [
            (
                await c.get("/api/v1/shared/sometoken123", headers={"X-Forwarded-For": f"203.0.113.{i}"})
            ).status_code
            for i in range(31)
        ]
        assert statuses[:30] == [200] * 30 and statuses[30] == 429


async def test_with_one_trusted_hop_only_the_right_most_entry_counts() -> None:
    clock = [0.0]
    async with client(clock, hops=1) as c:
        # The client writes a different left-most entry every time; our proxy appended the same real address.
        statuses = [
            (
                await c.get(
                    "/api/v1/shared/sometoken123",
                    headers={"X-Forwarded-For": f"10.9.9.{i}, 203.0.113.5"},
                )
            ).status_code
            for i in range(31)
        ]
        assert statuses[:30] == [200] * 30 and statuses[30] == 429
        other = await c.get(
            "/api/v1/shared/sometoken123", headers={"X-Forwarded-For": "1.1.1.1, 203.0.113.9"}
        )
        assert other.status_code == 200  # a different real address has its own bucket


async def test_trusted_hops_with_no_header_falls_back_to_the_socket_peer() -> None:
    clock = [0.0]
    async with client(clock, hops=1) as c:
        statuses = [(await c.get("/api/v1/shared/sometoken123")).status_code for _ in range(31)]
        assert statuses[30] == 429
