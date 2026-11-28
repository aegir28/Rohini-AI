import { describe, expect, it } from "vitest";
import { createHttpApi, createHttpClient } from "@/lib/api/http";

describe("deleteAccount", () => {
  it("posts the confirmation word to /me/account-deletion and resolves on 204", async () => {
    const calls: { method?: string; url: string; body?: unknown }[] = [];
    const client = createHttpClient({
      baseUrl: "http://api.test",
      newRequestId: () => "req_sent",
      fetchImpl: (async (url: string, init: RequestInit) => {
        calls.push({ method: init.method, url, body: init.body ? JSON.parse(String(init.body)) : undefined });
        return new Response(null, { status: 204 });
      }) as typeof fetch,
    });
    await expect(createHttpApi(client).deleteAccount()).resolves.toBeNull(); // no receipt in a 204
    expect(calls).toEqual([{ method: "POST", url: "http://api.test/api/v1/me/account-deletion", body: { confirm: "DELETE", receipt: true } }]);
  });
});
