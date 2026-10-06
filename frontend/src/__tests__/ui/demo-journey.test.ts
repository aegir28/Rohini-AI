import { describe, expect, it } from "vitest";
import { api } from "@/lib/api";
import { documentIssues } from "@/lib/chat/stages";
import { conversationStage } from "@/lib/chat/stages";
import { prototypeControls } from "@/mocks/mock-api";

/**
 * The demo journey as the conversation walks it, against the offline prototype backend (the same fictional sample
 * cases the product ships with: no network, no provider, no real data). It proves every piece of data the cards ask
 * for exists once a review finishes, and that the unhappy paths carry what the conversation needs to explain them.
 */
describe("demo journey: start, add reports, review, results, second opinion", () => {
  it("walks from a message to every result card", async () => {
    // 1. The safety check runs before anything exists, and a calm message passes.
    expect((await api.safetyCheck({ text: "My cardiologist suggested a procedure and I want to understand it.", currentSymptoms: [] })).redFlag).toBe(false);

    // 2. A case, then (prototype only) the fictional sample reports.
    const created = await api.createCase({ intent: "Understanding my treatment", concern: "A fictional demo concern.", ageYears: 52, sex: "M" });
    expect(conversationStage(created.status, 0, false)).toMatchObject({ canAddReports: true, canReview: false });
    await prototypeControls.attachSampleRecords(created.id, "cardiology");
    const docs = await api.getDocuments(created.id);
    expect(docs.length).toBeGreaterThan(0);
    const overview = await api.getCaseOverview(created.id);
    expect(conversationStage(overview!.summary.status, docs.length, overview!.analysisAvailable).canReview).toBe(true);

    // 3. Processing.
    const { runId } = await api.startAnalysis(created.id);
    const running = await api.getRun(runId);
    expect(running!.status).toBe("running");
    expect(conversationStage((await api.getCase(created.id))!.status, docs.length, false).reviewing).toBe(true);

    // 4. Results: everything the cards read.
    await prototypeControls.skipToResults(runId);
    await api.getRun(runId);
    const after = await api.getCaseOverview(created.id);
    expect(conversationStage(after!.summary.status, docs.length, after!.analysisAvailable).hasResults).toBe(true);
    const report = await api.getReport(created.id);
    expect(report!.sections.find((s) => s.number === 1)!.items.length).toBeGreaterThan(0);
    expect(report!.sections.find((s) => s.number === 2)!.items.length).toBeGreaterThan(0);
    expect((await api.getPerspectives(created.id))!.reports.length).toBeGreaterThan(0); // specialist viewpoints
    expect((await api.getEvidence(created.id))!.claims.length).toBeGreaterThan(0); // evidence verification
    expect((await api.getCrossReview(created.id))!.rows.length).toBeGreaterThan(0);
    const synthesis = await api.getSynthesis(created.id); // reviewer synthesis
    expect(synthesis!.items.length).toBeGreaterThan(0);
    expect(synthesis!.reviewer.label).toMatch(/AI/i); // never presented as a human doctor
    expect((await api.getQuestions(created.id))!.length).toBeGreaterThan(0);

    // 5. Second opinion: nothing at first, then a comparison.
    expect((await api.getSecondOpinion(created.id)).status).toBe("none");
    await api.submitSecondOpinion(created.id, { name: "DEMO-SYNTHETIC-NOT-REAL-second-opinion.pdf" });
    let state = await api.getSecondOpinion(created.id);
    for (let i = 0; i < 40 && state.status !== "ready"; i++) {
      await new Promise((r) => setTimeout(r, 250));
      state = await api.getSecondOpinion(created.id);
    }
    expect(state.status).toBe("ready");
    expect((await api.getComparison(created.id))!.rows.length).toBeGreaterThan(0);
  });

  it("an unreadable report is explained, and a review with gaps says so", async () => {
    const created = await api.createCase({ concern: "A fictional case with a poor scan.", ageYears: 47, sex: "F" });
    await prototypeControls.attachSampleRecords(created.id, "missing_info");
    const issues = documentIssues(await api.getDocuments(created.id));
    expect(issues.unreadable.length).toBeGreaterThan(0);
    for (const d of issues.unreadable) expect(d.name.length).toBeGreaterThan(0);

    prototypeControls.setNextRunOutcome(created.id, "partial");
    const { runId } = await api.startAnalysis(created.id);
    await prototypeControls.skipToResults(runId);
    const run = await api.getRun(runId);
    expect(run!.status).toBe("partial");
    expect(run!.warnings.length).toBeGreaterThan(0);
  });

  it("a failed review ends in a state the conversation can explain", async () => {
    const created = await api.createCase({ concern: "A fictional case that fails to review.", ageYears: 40, sex: "F" });
    await prototypeControls.attachSampleRecords(created.id, "cardiology");
    prototypeControls.setNextRunOutcome(created.id, "failed");
    const { runId } = await api.startAnalysis(created.id);
    await prototypeControls.skipToResults(runId);
    const run = await api.getRun(runId);
    expect(run!.status).toBe("failed");
    expect(run!.failure).toBeDefined();
    const stage = conversationStage((await api.getCase(created.id))!.status, 1, false);
    expect(stage).toMatchObject({ failed: true, hasResults: false });
  });

  it("a red-flag message stops before any case exists", async () => {
    const result = await api.safetyCheck({ text: "I have crushing chest pain right now.", currentSymptoms: ["chest_pain_now"] });
    expect(result.redFlag).toBe(true);
  });

  it("an empty account has no conversations yet, and a missing case is reported as missing", async () => {
    expect(await api.getCase("c_does_not_exist")).toBeNull();
    expect(await api.getCaseOverview("c_does_not_exist")).toBeNull();
  });
});
