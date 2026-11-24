import { afterEach, describe, expect, it } from "vitest";
import { mockApi, setMockConfirmedCaseFile } from "@/mocks/mock-api";

afterEach(() => setMockConfirmedCaseFile(false));

async function makeLink() {
  const [first] = await mockApi.listCases();
  const created = await mockApi.createShareLink(first.id, { runId: first.runId ?? "run-1" });
  return { caseId: first.id, token: created.token };
}

describe("the offline mock of the Confirmed Case File", () => {
  it("is OFF by default, like the backend flag", async () => {
    const { token, caseId } = await makeLink();
    await expect(mockApi.listSharedCaseFacts(token)).rejects.toMatchObject({ status: 404 });
    await expect(mockApi.getCaseFactReview(caseId)).rejects.toMatchObject({ status: 404 });
  });

  it("records taps and shows the patient the counts and the corrected value", async () => {
    setMockConfirmedCaseFile(true);
    const { token, caseId } = await makeLink();
    const { facts } = await mockApi.listSharedCaseFacts(token);
    expect(facts.length).toBeGreaterThan(1);
    await expect(mockApi.answerSharedCaseFact(token, facts[0].key, { state: "corrected" })).rejects.toMatchObject({ status: 400 });
    await mockApi.answerSharedCaseFact(token, facts[0].key, { state: "corrected", correction: "A corrected value" });
    await mockApi.confirmSharedCaseOverall(token); // keeps the answer already given
    const after = await mockApi.listSharedCaseFacts(token);
    expect(after.overall).toBe(true);
    expect(after.facts[0]).toMatchObject({ state: "corrected", correction: "A corrected value" });
    const review = await mockApi.getCaseFactReview(caseId);
    expect(review.corrected).toBe(1);
    expect(review.confirmed).toBe(facts.length - 1);
    expect(review.correctedFacts).toEqual([{ key: facts[0].key, kind: facts[0].kind, label: facts[0].label, correction: "A corrected value" }]);
  });

  it("refuses a fact key the report did not produce", async () => {
    setMockConfirmedCaseFile(true);
    const { token } = await makeLink();
    await expect(mockApi.answerSharedCaseFact(token, "medicine_ffffffffff", { state: "confirmed" })).rejects.toMatchObject({ status: 404 });
  });
});
