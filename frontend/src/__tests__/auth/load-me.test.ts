import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError, createHttpClient } from "@/lib/api/http/client";
import { loadMe } from "@/features/auth/load-me";

const ME = { user_id: "u1", locale: "en", data_mode: "synthetic_only" };
const ok = () => new Response(JSON.stringify(ME), { status: 200, headers: { "content-type": "application/json" } });

beforeEach(() => vi.useFakeTimers());
afterEach(() => vi.useRealTimers());

describe("loadMe (sleeping backend)", () => {
  it("shows the waiting message, retries, then succeeds", async () => {
    let calls = 0;
    const fetchImpl = vi.fn(async () => {
      calls += 1;
      if (calls < 3) throw new TypeError("network");
      return ok();
    });
    const waiting = vi.fn();
    const p = loadMe(createHttpClient({ baseUrl: "http://api.test", fetchImpl: fetchImpl as never }), waiting);
    await vi.advanceTimersByTimeAsync(10_000);
    const me = await p;
    expect(me.userId).toBe("u1");
    expect(waiting).toHaveBeenCalled();
    expect(calls).toBe(3);
  });

  it("only one /me request is in flight, however many callers", async () => {
    const fetchImpl = vi.fn(async () => ok());
    const client = createHttpClient({ baseUrl: "http://api.test", fetchImpl: fetchImpl as never });
    const [a, b, c] = await Promise.all([loadMe(client), loadMe(client), loadMe(client)]);
    expect(fetchImpl).toHaveBeenCalledTimes(1);
    expect(a).toBe(b);
    expect(b).toBe(c);
  });

  it("each attempt times out after 15 s and the wait ends in about 90 s with an error (never endless)", async () => {
    const fetchImpl = vi.fn(
      (_url: string, init?: RequestInit) =>
        new Promise<Response>((_res, rej) => init?.signal?.addEventListener("abort", () => rej(new DOMException("a", "AbortError")))),
    );
    const p = loadMe(createHttpClient({ baseUrl: "http://api.test", fetchImpl: fetchImpl as never }));
    const settled = p.then(() => "ok", (e) => e);
    await vi.advanceTimersByTimeAsync(120_000);
    const err = await settled;
    expect(err).toBeInstanceOf(ApiError);
    expect((err as ApiError).code).toBe("TIMEOUT");
    expect(fetchImpl.mock.calls.length).toBeGreaterThan(3);
  });

  it("a real 401 is not retried", async () => {
    const body = { error: { code: "UNAUTHORIZED", message: "no", request_id: "r", details: {} } };
    const fetchImpl = vi.fn(async () => new Response(JSON.stringify(body), { status: 401 }));
    const p = loadMe(createHttpClient({ baseUrl: "http://api.test", fetchImpl: fetchImpl as never }));
    const settled = p.then(() => "ok", (e) => e);
    await vi.advanceTimersByTimeAsync(1000);
    expect(await settled).toBeInstanceOf(ApiError);
    expect(fetchImpl).toHaveBeenCalledTimes(1);
  });
});
