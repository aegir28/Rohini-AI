import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { friendlyReanalysisMessage } from "@/components/report/reanalyse";
import { ApiError, createHttpApi, createHttpClient } from "@/lib/api/http";

/**
 * The re-analysis request the app really builds must match the backend schema for all three modes. The expected bodies
 * live in backend/tests/fixtures/reanalysis-requests.json, which the backend contract test
 * (tests/contract/test_reanalysis_request.py) validates against `ReanalysisIn`: both sides replay the same file.
 */
const FIXTURE = JSON.parse(
  readFileSync(fileURLToPath(new URL("../../../../backend/tests/fixtures/reanalysis-requests.json", import.meta.url)), "utf8"),
) as { requests: { ui: { mode: "auto" | "quick" | "full"; note: string }; body: Record<string, unknown> }[] };

const CASE_ID = "3f0c2a52-6a41-4d0e-9b57-1c9f4f7d9a10";

function capture() {
  const seen: { path: string; method: string; body: unknown; headers: Record<string, string> }[] = [];
  const client = createHttpClient({
    baseUrl: "http://api.test",
    newRequestId: () => "req_sent",
    fetchImpl: (async (url: string, init: RequestInit) => {
      seen.push({ path: url.replace("http://api.test/api/v1", ""), method: init.method ?? "GET", body: init.body ? JSON.parse(String(init.body)) : undefined, headers: (init.headers ?? {}) as Record<string, string> });
      return new Response(JSON.stringify({ run_id: "r1", created: true, mode: "quick" }), { status: 202, headers: { "Content-Type": "application/json" } });
    }) as typeof fetch,
  });
  return { api: createHttpApi(client), seen };
}

describe("the re-analysis request matches the backend schema", () => {
  it.each(FIXTURE.requests.map((r) => [`${r.ui.mode} / ${r.ui.note ? "with a note" : "empty note"}`, r] as const))("%s", async (_name, r) => {
    const { api, seen } = capture();
    await api.startReanalysis(CASE_ID, { mode: r.ui.mode, note: r.ui.note });
    expect(seen).toHaveLength(1);
    expect(seen[0].method).toBe("POST");
    expect(seen[0].path).toBe(`/cases/${CASE_ID}/reanalysis`); // the case id is in the path
    expect(seen[0].body).toEqual(r.body); // snake_case keys, an empty note is left out, never null
    expect(seen[0].headers["Idempotency-Key"]).toMatch(/^[A-Za-z0-9_.:-]{8,128}$/);
  });

  it("never sends a null or an unknown field", async () => {
    const { api, seen } = capture();
    await api.startReanalysis(CASE_ID, { mode: "auto", note: "   " });
    expect(Object.keys(seen[0].body as object)).toEqual(["mode"]);
  });

  it("shows a friendly message, never the technical one", () => {
    const technical = new ApiError(422, "VALIDATION_ERROR", "The request did not match the expected format.", "req_1");
    expect(friendlyReanalysisMessage(technical)).toBe("We couldn't start the new review just now. Please try again in a moment.");
    expect(friendlyReanalysisMessage(new Error("boom"))).toContain("try again");
    expect(friendlyReanalysisMessage(new ApiError(404, "CASE_NOT_FOUND", "This case could not be found.", "r"))).toBe("This case could not be found.");
  });
});
