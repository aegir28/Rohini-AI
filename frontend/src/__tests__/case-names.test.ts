import { describe, expect, it } from "vitest";
import { mockApi } from "@/mocks/mock-api";
import { NEUTRAL_TITLE, cleanTitle, distinctTitle, suggestTitle } from "@/lib/case-title";

describe("suggested case names", () => {
  it("come from what the person wrote", () => {
    expect(suggestTitle("I fell off my bike last week and my finger is broken. I need a follow-up after the cast.")).toBe(
      "Bike Accident — Finger Fracture Follow-up",
    );
  });
  it("are neutral when there is too little information", () => {
    expect(suggestTitle("Please help me understand things.")).toBe(NEUTRAL_TITLE);
    expect(suggestTitle("hello", "My case")).toBe(NEUTRAL_TITLE);
  });
  it("never state a doubted or negated condition as a finding", () => {
    expect(suggestTitle("I think my finger might be broken")).toBe("Finger Concern");
    expect(suggestTitle("maybe a fracture of my wrist")).not.toContain("Fracture");
  });
  it("never carry names, dates of birth or numbers", () => {
    const t = suggestTitle("My name is Priya Nair, born 14/03/1971, phone 9876543210, I have diabetes.");
    expect(t).toBe("Diabetes");
    expect(t).not.toMatch(/priya|nair|1971|9876/i);
  });
  it("stay short", () => {
    expect(suggestTitle("fell off my bike, finger fracture follow-up ".repeat(20)).length).toBeLessThanOrEqual(80);
    expect(cleanTitle("x".repeat(500)).length).toBeLessThanOrEqual(80);
  });
});

describe("distinct names", () => {
  const day = new Date(2026, 9, 11);
  it("adds a short date, then the code, only when needed", () => {
    expect(distinctTitle("Knee Pain", ["Wrist Pain"], day, "AC-1")).toBe("Knee Pain");
    const dated = distinctTitle("Knee Pain", ["knee  pain"], day, "AC-1");
    expect(dated).toBe("Knee Pain (11 Oct)");
    expect(distinctTitle("Knee Pain", ["Knee Pain", dated], day, "AC-2")).toBe("Knee Pain (11 Oct, AC-2)");
  });
});

describe("renaming through the api", () => {
  const story = { concern: "I fell off my bike and my finger is broken. A follow-up.", ageYears: 40, sex: "F" } as const;

  it("renames, persists everywhere and leaves the id and the report link alone", async () => {
    const a = await mockApi.createCase({ ...story });
    const b = await mockApi.createCase({ ...story });
    expect(a.title).toBe("Bike Accident — Finger Fracture Follow-up");
    expect(b.title).not.toBe(a.title);
    expect(b.title?.startsWith(a.title ?? "?")).toBe(true);

    const renamed = await mockApi.renameCase(a.id, "  Dad's   finger ");
    expect(renamed).toMatchObject({ id: a.id, code: a.code, title: "Dad's finger" });
    expect((await mockApi.getCase(a.id))?.title).toBe("Dad's finger");
    expect((await mockApi.listCases()).find((c) => c.id === a.id)?.title).toBe("Dad's finger");
    expect((await mockApi.getCase(b.id))?.title).toBe(b.title);
    const clash = await mockApi.renameCase(b.id, "dad's finger");
    expect(clash.title).not.toBe("dad's finger");
  });

  it("keeps each case's report with that case, whatever the names", async () => {
    const seeded = (await mockApi.listCases()).filter((c) => c.runId);
    expect(seeded.length).toBeGreaterThanOrEqual(2);
    const [x, y] = seeded;
    const before = await Promise.all([mockApi.getReport(x.runId!), mockApi.getReport(y.runId!)]);
    await mockApi.renameCase(x.id, y.title ?? "same");
    const after = await Promise.all([mockApi.getReport(x.runId!), mockApi.getReport(y.runId!)]);
    expect(after).toEqual(before);
    expect((await mockApi.getCase(x.id))?.runId).toBe(x.runId);
  });

  it("refuses an empty name and an unknown case", async () => {
    const a = await mockApi.createCase({ concern: "My knee is sore after running.", ageYears: 30, sex: "M" });
    await expect(mockApi.renameCase(a.id, "   ")).rejects.toThrow();
    await expect(mockApi.renameCase("nope", "Name")).rejects.toThrow();
  });
});
