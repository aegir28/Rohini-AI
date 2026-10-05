import { describe, expect, it, vi } from "vitest";
import { ApiError, createHttpApi, createHttpClient } from "@/lib/api/http";
import { isSnakeCase, toWire, wireKeys } from "@/lib/api/http/casing";
import { buildCrossReview, buildEvidence, buildPerspectives, buildReport, buildTrace } from "@/mocks/builders";
import { scenarioList } from "@/mocks/scenarios";
import { withValidation } from "@/lib/api/validate";

/**
 * The finished-analysis reads, the question edit, the analysis start and the second opinion over HTTP.
 *
 * The wire payloads are the mock scenarios run through `toWire` (the same casing table the backend contract fixtures
 * use), so a key the table misses fails here instead of in the browser. Nothing is faked: a 404 that means "no finished
 * analysis yet" is `null` (the empty state), every other failure stays an error.
 */
const json = (status: number, body: unknown) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
const envelope = (code: string, status = 404) => json(status, { error: { code, message: "Plain words.", request_id: "req_1", details: {} } });

type Handler = (method: string, path: string, init: RequestInit) => Response | Promise<Response>;
function setup(handler: Handler) {
  const calls: { method: string; path: string; body?: unknown; headers: Record<string, string> }[] = [];
  const client = createHttpClient({
    baseUrl: "http://api.test",
    newRequestId: () => "req_sent",
    fetchImpl: (async (url: string, init: RequestInit) => {
      const path = url.replace("http://api.test/api/v1", "");
      calls.push({
        method: init.method ?? "GET",
        path,
        body: init.body ? JSON.parse(String(init.body)) : undefined,
        headers: (init.headers ?? {}) as Record<string, string>,
      });
      return handler(init.method ?? "GET", path, init);
    }) as typeof fetch,
  });
  return { api: withValidation(createHttpApi(client)), raw: createHttpApi(client), calls };
}

const CASE_ID = "3f0c2a52-6a41-4d0e-9b57-1c9f4f7d9a10";

describe.each(scenarioList.map((sc) => [sc.id, sc] as const))("result reads: %s", (_id, sc) => {
  const runId = sc.seedCase.runId!;
  const wires: Record<string, unknown> = {
    timeline: toWire(sc.timeline),
    perspectives: toWire(buildPerspectives(sc, CASE_ID, runId)),
    evidence: toWire(buildEvidence(sc)),
    "cross-review": toWire(buildCrossReview(sc)),
    synthesis: toWire(sc.synthesis),
    report: toWire(buildReport(sc, CASE_ID, runId, "2026-10-04")),
    questions: toWire(sc.questions),
    comparison: toWire(sc.comparison),
  };
  const serve: Handler = (_m, path) => {
    const what = path.split("/results/")[1];
    return what in wires ? json(200, wires[what]) : envelope("NOT_FOUND");
  };

  it("decodes every read to the model the screens already use", async () => {
    const { api, calls } = setup(serve);
    expect(await api.getTimeline(CASE_ID)).toEqual(sc.timeline);
    expect(await api.getPerspectives(CASE_ID)).toEqual(buildPerspectives(sc, CASE_ID, runId));
    expect(await api.getEvidence(CASE_ID)).toEqual(buildEvidence(sc));
    expect(await api.getCrossReview(CASE_ID)).toEqual(buildCrossReview(sc));
    expect(await api.getSynthesis(CASE_ID)).toEqual(sc.synthesis);
    expect(await api.getReport(CASE_ID)).toEqual(buildReport(sc, CASE_ID, runId, "2026-10-04"));
    expect(await api.getQuestions(CASE_ID)).toEqual(sc.questions);
    expect(await api.getComparison(CASE_ID)).toEqual(sc.comparison);
    expect(calls.map((c) => `${c.method} ${c.path}`)).toEqual(
      ["timeline", "perspectives", "evidence", "cross-review", "synthesis", "report", "questions", "comparison"].map(
        (w) => `GET /cases/${CASE_ID}/results/${w}`,
      ),
    );
  });

  it("decodes a trace down to its page", async () => {
    const item = sc.synthesis.items[0].id;
    const trace = buildTrace(sc, item)!;
    const { api, calls } = setup(() => json(200, toWire(trace)));
    expect(await api.getTrace(CASE_ID, item)).toEqual(trace);
    expect(calls[0].path).toBe(`/cases/${CASE_ID}/results/trace/${item}`);
  });

  it("sends snake_case only", () => {
    for (const [name, wire] of Object.entries(wires)) {
      for (const key of wireKeys(wire)) expect(isSnakeCase(key) || /^[a-z][a-z0-9_]*$/.test(key), `${name}.${key}`).toBe(true);
    }
  });
});

describe("result reads: empty and error states", () => {
  it.each(["RUN_NOT_FOUND", "CASE_NOT_FOUND", "NOT_FOUND"])("answers null (the empty state) for 404 %s", async (code) => {
    const { api } = setup(() => envelope(code));
    expect(await api.getReport(CASE_ID)).toBeNull();
    expect(await api.getTimeline(CASE_ID)).toBeNull();
    expect(await api.getPerspectives(CASE_ID)).toBeNull();
    expect(await api.getEvidence(CASE_ID)).toBeNull();
    expect(await api.getCrossReview(CASE_ID)).toBeNull();
    expect(await api.getSynthesis(CASE_ID)).toBeNull();
    expect(await api.getQuestions(CASE_ID)).toBeNull();
    expect(await api.getComparison(CASE_ID)).toBeNull();
  });

  it("answers null for a trace item that does not exist", async () => {
    expect(await setup(() => envelope("TRACE_ITEM_NOT_FOUND")).api.getTrace(CASE_ID, "x")).toBeNull();
  });

  it("keeps every other failure an error instead of hiding it as 'no results'", async () => {
    await expect(setup(() => envelope("INTERNAL_ERROR", 500)).api.getReport(CASE_ID)).rejects.toBeInstanceOf(ApiError);
    await expect(setup(() => envelope("UNAUTHENTICATED", 401)).api.getReport(CASE_ID)).rejects.toMatchObject({ status: 401 });
    await expect(setup(() => envelope("SERVICE_UNAVAILABLE", 503)).api.getTimeline(CASE_ID)).rejects.toMatchObject({ status: 503 });
  });

  it("rejects a payload that breaks the contract instead of showing it", async () => {
    await expect(setup(() => json(200, { events: [{ id: "x" }], gaps: [], checks: [] })).api.getTimeline(CASE_ID)).rejects.toThrow();
    await expect(setup(() => json(200, { surprise: true })).api.getReport(CASE_ID)).rejects.toThrow();
  });

  it("encodes the item id in the trace path", async () => {
    const { api, calls } = setup(() => envelope("TRACE_ITEM_NOT_FOUND"));
    await api.getTrace(CASE_ID, "a b/c");
    expect(calls[0].path).toBe(`/cases/${CASE_ID}/results/trace/a%20b%2Fc`);
  });
});

describe("startAnalysis", () => {
  it("posts with a fresh idempotency key per action and returns the run id", async () => {
    const { api, calls } = setup(() => json(202, { run_id: "run-1", created: true }));
    expect(await api.startAnalysis(CASE_ID)).toEqual({ runId: "run-1" });
    await api.startAnalysis(CASE_ID);
    expect(calls.map((c) => `${c.method} ${c.path}`)).toEqual([`POST /cases/${CASE_ID}/analysis`, `POST /cases/${CASE_ID}/analysis`]);
    const keys = calls.map((c) => c.headers["Idempotency-Key"]);
    expect(keys[0]).toMatch(/^[A-Za-z0-9_.:-]{8,128}$/);
    expect(new Set(keys).size).toBe(2);
  });

  it("surfaces the backend's plain-words refusal (for example no document yet)", async () => {
    const { api } = setup(() => json(409, { error: { code: "CONFLICT", message: "Add at least one document before starting.", request_id: "r", details: {} } }));
    await expect(api.startAnalysis(CASE_ID)).rejects.toMatchObject({ status: 409, message: "Add at least one document before starting." });
  });

  it("treats an unexpected body as an error, not a run", async () => {
    await expect(setup(() => json(202, {})).api.startAnalysis(CASE_ID)).rejects.toThrow();
  });
});

describe("updateQuestion", () => {
  it("sends only the person's status and note and decodes the question", async () => {
    const q = scenarioList[0].questions[0];
    const { api, calls } = setup(() => json(200, toWire({ ...q, status: "answered", note: "Asked on Monday" })));
    const result = await api.updateQuestion(CASE_ID, q.id, { status: "answered", note: "Asked on Monday" });
    expect(result).toMatchObject({ id: q.id, status: "answered", note: "Asked on Monday" });
    expect(calls[0]).toMatchObject({ method: "PATCH", path: `/cases/${CASE_ID}/results/questions/${q.id}`, body: { status: "answered", note: "Asked on Monday" } });
  });

  it("propagates a refusal", async () => {
    await expect(setup(() => envelope("NOT_FOUND")).api.updateQuestion(CASE_ID, "q", { status: "answered" })).rejects.toMatchObject({ status: 404 });
  });
});

describe("second opinion", () => {
  const pdf = () => new File([new Uint8Array([37, 80, 68, 70])], "second.pdf", { type: "application/pdf" });

  it("reads the state, with the document name camelCased and 'none' when the case is not there", async () => {
    const { api, calls } = setup(() => json(200, { status: "ready", document_name: "second.pdf" }));
    expect(await api.getSecondOpinion(CASE_ID)).toEqual({ status: "ready", documentName: "second.pdf" });
    expect(calls[0].path).toBe(`/cases/${CASE_ID}/second-opinion`);
    expect(await setup(() => json(200, { status: "none" })).api.getSecondOpinion(CASE_ID)).toEqual({ status: "none" });
    expect(await setup(() => envelope("CASE_NOT_FOUND")).api.getSecondOpinion(CASE_ID)).toEqual({ status: "none" });
  });

  it("uploads the document as a second opinion (never as a record), then starts the comparison", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => new Response(null, { status: 200 })));
    try {
      const { api, calls } = setup((method, path) => {
        if (path.endsWith("/second-opinion/upload-url")) return json(200, { document_id: "d9", upload_url: "https://storage.test/u?token=T", expires_in: 60 });
        if (path.endsWith("/complete")) return json(200, { id: "d9", name: "second.pdf", type: "consult", size_kb: 1, status: "ready", uploaded_at: "2026-10-04T10:00:00+00:00" });
        if (method === "POST" && path.endsWith("/second-opinion/analysis")) return json(202, { run_id: "run-2", created: true });
        return json(200, { status: "processing", document_name: "second.pdf" });
      });
      const state = await api.submitSecondOpinion(CASE_ID, { name: "second.pdf", blob: pdf() });
      expect(state).toEqual({ status: "processing", documentName: "second.pdf" });
      expect(calls.map((c) => `${c.method} ${c.path}`)).toEqual([
        `POST /cases/${CASE_ID}/second-opinion/upload-url`,
        `POST /cases/${CASE_ID}/documents/d9/complete`,
        `POST /cases/${CASE_ID}/second-opinion/analysis`,
        `GET /cases/${CASE_ID}/second-opinion`,
      ]);
      expect(calls[0].body).toMatchObject({ name: "second.pdf", type: "consult", mime_type: "application/pdf" });
      expect(calls[2].headers["Idempotency-Key"]).toMatch(/^second-opinion-/);
    } finally {
      vi.unstubAllGlobals();
    }
  });

  it("needs the file itself and refuses an unsupported type before touching the network", async () => {
    const { api, calls } = setup(() => json(200, {}));
    await expect(api.submitSecondOpinion(CASE_ID, { name: "x.pdf" })).rejects.toThrow(/needs the file itself/);
    const exe = new File([new Uint8Array([1])], "a.exe", { type: "application/x-msdownload" });
    await expect(api.submitSecondOpinion(CASE_ID, { name: "a.exe", blob: exe })).rejects.toMatchObject({ code: "UNSUPPORTED_FILE_TYPE" });
    expect(calls).toEqual([]);
  });

  it("does not start the comparison when the upload failed", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => new Response("denied", { status: 403 })));
    try {
      const { api, calls } = setup(() => json(200, { document_id: "d9", upload_url: "https://storage.test/u?token=SECRET", expires_in: 60 }));
      await expect(api.submitSecondOpinion(CASE_ID, { name: "second.pdf", blob: pdf() })).rejects.toMatchObject({ code: "UPLOAD_FAILED" });
      expect(calls.map((c) => c.path)).toEqual([`/cases/${CASE_ID}/second-opinion/upload-url`]);
    } finally {
      vi.unstubAllGlobals();
    }
  });
});

describe("case overview", () => {
  const summary = (status: string) => ({ id: CASE_ID, code: "AC-9F2K", age_years: 52, sex: "M", concern: "c", status, document_count: 1, updated_at: "2026-10-04T10:00:00+00:00" });
  const sc = scenarioList[0];
  const report = toWire(buildReport(sc, CASE_ID, sc.seedCase.runId!, "2026-10-04"));

  it("takes its highlights from the report summary and marks the analysis available", async () => {
    const { api } = setup((_m, path) => {
      if (path.endsWith("/results/report")) return json(200, report);
      if (path.endsWith("/documents")) return json(200, []);
      return json(200, summary("complete"));
    });
    const overview = await api.getCaseOverview(CASE_ID);
    expect(overview?.analysisAvailable).toBe(true);
    expect(overview!.highlights.length).toBeGreaterThan(0);
    expect(overview!.highlights.length).toBeLessThanOrEqual(4);
    for (const h of overview!.highlights) expect(h.id).toBeTruthy();
  });

  it("does not ask for a report before an analysis has finished", async () => {
    const { api, calls } = setup((_m, path) => (path.endsWith("/documents") ? json(200, []) : json(200, summary("awaiting_upload"))));
    const overview = await api.getCaseOverview(CASE_ID);
    expect(overview).toMatchObject({ analysisAvailable: false, highlights: [] });
    expect(calls.some((c) => c.path.includes("/results/"))).toBe(false);
  });
});

describe("report PDF", () => {
  const RUN = "9d1c2e57-0b1a-4b6e-8f3a-2f6a7a3b5c11";
  const pdf = () => new Response(new Blob(["%PDF-1.4 fake"], { type: "application/pdf" }), { status: 200, headers: { "Content-Type": "application/pdf" } });

  it("POSTs to the run's pdf endpoint, asks for a PDF, and returns the file", async () => {
    const { raw, calls } = setup(() => pdf());
    const blob = await raw.downloadReportPdf(RUN);
    expect(blob).toBeInstanceOf(Blob);
    expect(await blob!.text()).toContain("%PDF");
    expect(calls).toHaveLength(1);
    expect(calls[0]).toMatchObject({ method: "POST", path: `/runs/${RUN}/pdf` });
    expect(calls[0].headers.Accept).toBe("application/pdf");
  });

  it("answers null when the backend says there is no finished report (the empty state)", async () => {
    const { raw } = setup(() => envelope("RUN_NOT_FOUND"));
    expect(await raw.downloadReportPdf(RUN)).toBeNull();
  });

  it("keeps every other failure an error with the request id", async () => {
    const { raw } = setup(() => envelope("INTERNAL_ERROR", 500));
    await expect(raw.downloadReportPdf(RUN)).rejects.toBeInstanceOf(ApiError);
    const unauth = setup(() => envelope("UNAUTHENTICATED", 401));
    await expect(unauth.raw.downloadReportPdf(RUN)).rejects.toMatchObject({ status: 401, code: "UNAUTHENTICATED" });
  });

  it("is a network error when the service cannot be reached", async () => {
    const client = createHttpClient({ baseUrl: "http://api.test", fetchImpl: (async () => { throw new TypeError("offline"); }) as typeof fetch });
    await expect(createHttpApi(client).downloadReportPdf(RUN)).rejects.toMatchObject({ status: 0, code: "NETWORK_ERROR" });
  });
});
