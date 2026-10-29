import { describe, expect, it } from "vitest";
import { ADVISOR_API_METHODS, ApiError, createHttpClient, fetchHealth } from "@/lib/api/http";
import { mockApi } from "@/mocks/mock-api";

const json = (status: number, body: unknown, headers: Record<string, string> = {}) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json", ...headers } });

function clientWith(respond: (url: string, init: RequestInit) => Response | Promise<Response>) {
  const calls: { url: string; init: RequestInit }[] = [];
  const client = createHttpClient({
    baseUrl: "http://api.test/",
    newRequestId: () => "req_sent",
    fetchImpl: (async (url: string, init: RequestInit) => {
      calls.push({ url, init });
      return respond(url, init);
    }) as typeof fetch,
  });
  return { client, calls };
}

describe("http client", () => {
  it("calls /api/v1, sends a request ID and returns the parsed health body", async () => {
    const { client, calls } = clientWith(() => json(200, { status: "ok", service: "s", version: "0.1.0", environment: "test" }));
    expect((await fetchHealth(client)).status).toBe("ok");
    expect(calls[0].url).toBe("http://api.test/api/v1/health");
    expect((calls[0].init.headers as Record<string, string>)["X-Request-ID"]).toBe("req_sent");
  });

  it("turns the error envelope into an ApiError carrying code, message and request ID", async () => {
    const { client } = clientWith(() =>
      json(404, { error: { code: "CASE_NOT_FOUND", message: "Case could not be found.", request_id: "req_123", details: {} } }),
    );
    const err = (await client.request("GET", "/cases/x").catch((e) => e)) as ApiError;
    expect(err).toBeInstanceOf(ApiError);
    expect(err).toMatchObject({ status: 404, code: "CASE_NOT_FOUND", message: "Case could not be found.", requestId: "req_123" });
  });

  it("keeps an error code a newer backend added", async () => {
    const { client } = clientWith(() => json(409, { error: { code: "SOME_NEW_CODE", message: "m", request_id: "r1", details: { a: 1 } } }));
    await expect(client.request("POST", "/x")).rejects.toMatchObject({ code: "SOME_NEW_CODE", details: { a: 1 } });
  });

  it("does not trust a non-envelope error body", async () => {
    const { client } = clientWith(() => json(500, { detail: "Traceback ..." }, { "X-Request-ID": "req_srv" }));
    const err = (await client.request("GET", "/x").catch((e) => e)) as ApiError;
    expect(err).toMatchObject({ status: 500, code: "UNEXPECTED_RESPONSE", requestId: "req_srv" });
    expect(String(err.message)).not.toContain("Traceback");
  });

  it("reports a network failure with the request ID it sent", async () => {
    const { client } = clientWith(() => {
      throw new TypeError("fetch failed");
    });
    await expect(client.request("GET", "/x")).rejects.toMatchObject({ status: 0, code: "NETWORK_ERROR", requestId: "req_sent" });
  });

  it("sends the user's access token as a Bearer header, and nothing when signed out", async () => {
    let token: string | null = "tok_123";
    const calls: RequestInit[] = [];
    const client = createHttpClient({
      baseUrl: "http://api.test",
      getAccessToken: async () => token,
      fetchImpl: (async (_u: string, init: RequestInit) => {
        calls.push(init);
        return json(200, {});
      }) as typeof fetch,
    });
    await client.request("GET", "/x");
    token = null;
    await client.request("GET", "/x");
    expect((calls[0].headers as Record<string, string>).Authorization).toBe("Bearer tok_123");
    expect(calls[1].headers as Record<string, string>).not.toHaveProperty("Authorization");
  });

  it("treats a failing token getter as signed out instead of failing the call", async () => {
    const calls: RequestInit[] = [];
    const client = createHttpClient({
      baseUrl: "http://api.test",
      getAccessToken: async () => { throw new Error("boom"); },
      fetchImpl: (async (_u: string, init: RequestInit) => { calls.push(init); return json(200, {}); }) as typeof fetch,
    });
    await client.request("GET", "/x");
    expect(calls[0].headers as Record<string, string>).not.toHaveProperty("Authorization");
  });

  it("sends JSON bodies with a content type", async () => {
    const { client, calls } = clientWith(() => json(200, {}));
    await client.request("POST", "/x", { body: { a: 1 } });
    expect(calls[0].init.body).toBe('{"a":1}');
    expect((calls[0].init.headers as Record<string, string>)["Content-Type"]).toBe("application/json");
  });
});

describe("httpApi", () => {
  it("covers every AdvisorApi method (kept in step with the mock)", () => {
    expect([...ADVISOR_API_METHODS].sort()).toEqual(Object.keys(mockApi).sort());
  });

});

describe("patient client (a sleeping backend or no network)", () => {
  const json = (status: number, body: unknown) => new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

  it("retries a read while the backend answers 503, tells the person it is waking, then succeeds", async () => {
    const { getConnection } = await import("@/lib/connectivity");
    let calls = 0;
    const seen: string[] = [];
    const client = createHttpClient({
      baseUrl: "http://api.test",
      patient: { totalMs: 5000, pauseMs: () => 1 },
      fetchImpl: (async () => {
        calls++;
        seen.push(getConnection());
        return calls < 3 ? json(503, { error: { code: "SERVICE_UNAVAILABLE", message: "m", request_id: "r", details: {} } }) : json(200, { ok: true });
      }) as typeof fetch,
    });
    await expect(client.request("GET", "/cases")).resolves.toEqual({ ok: true });
    expect(calls).toBe(3);
    expect(seen).toEqual(["ok", "waking", "waking"]);
    expect(getConnection()).toBe("ok");
  });

  it("does not repeat a write that has no Idempotency-Key", async () => {
    let calls = 0;
    const client = createHttpClient({
      baseUrl: "http://api.test",
      patient: { totalMs: 5000, pauseMs: () => 1 },
      fetchImpl: (async () => { calls++; throw new TypeError("network"); }) as typeof fetch,
    });
    await expect(client.request("POST", "/cases", { body: {} })).rejects.toMatchObject({ code: "NETWORK_ERROR" });
    expect(calls).toBe(1);
  });

  it("gives up after its time budget with a calm message, never a raw code", async () => {
    const client = createHttpClient({
      baseUrl: "http://api.test",
      patient: { totalMs: 30, pauseMs: () => 10 },
      fetchImpl: (async () => { throw new TypeError("network"); }) as typeof fetch,
    });
    await expect(client.request("GET", "/cases")).rejects.toMatchObject({ code: "NETWORK_ERROR", message: expect.stringContaining("check your connection") });
  });
});
