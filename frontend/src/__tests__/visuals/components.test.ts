import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { BodyIllustrations } from "@/components/visuals/body-illustration";
import { DocumentStatusPanel } from "@/components/visuals/document-status";
import { LabTrendChart, labPlotModel } from "@/components/visuals/lab-trend-chart";
import { NextStepsPanel } from "@/components/visuals/next-steps-panel";
import { ReviewStatusChart } from "@/components/visuals/review-status-chart";
import { JourneyTimelineStrip } from "@/components/visuals/timeline-strip";
import type { DocumentItem } from "@/domain/types";
import { buildDocumentRows } from "@/lib/visuals/documents";
import { chooseIllustrations } from "@/lib/visuals/illustration";
import { buildLabSeries } from "@/lib/visuals/labs";
import { buildNextSteps } from "@/lib/visuals/next-steps";
import { buildReviewStatus } from "@/lib/visuals/review-status";
import { buildTimelineModel } from "@/lib/visuals/timeline";
import { item, lab, report } from "./support";

const series = () =>
  buildLabSeries(report({ 4: [lab("a", { value: "7.1", unit: "%", date: "2025-09-01", range: "4.0-5.6" }), lab("b", { value: "8.2", unit: "%", date: "2026-03-12", range: "4.0-5.6" })] }))[0];

describe("lab chart rendering (synthetic data)", () => {
  const html = renderToStaticMarkup(createElement(LabTrendChart, { series: series() }));
  it("has a title with the unit, a text alternative and a table fallback", () => {
    expect(html).toContain("Synthetic HbA1c (%)");
    expect(html).toContain('role="img"');
    expect(html).toMatch(/aria-label="Synthetic HbA1c \(%\): 2025-09-01: 7.1/);
    expect(html).toContain("Show the values as a table");
    expect(html).toContain("Range stated in your document: 4.0-5.6");
  });
  it("does not rely on colour alone: the legend names the marker shapes and each value is printed", () => {
    expect(html).toContain("▲ above it");
    expect(html).toContain(">7.1<");
    expect(html).toContain(">8.2<");
  });
  it("says what it is not: no cause is implied", () => {
    expect(html).toContain("does not show why they changed");
  });
  it("scales the axis to the data and the stated range, never to a fixed demo range", () => {
    const m = labPlotModel(series());
    expect(m.min).toBeLessThan(4);
    expect(m.max).toBeGreaterThan(8.2);
  });
  it("renders nothing for a series that cannot be charted", () => {
    const one = buildLabSeries(report({ 4: [lab("a", { value: "7.1", unit: "%", date: "2025-09-01" })] }))[0];
    expect(renderToStaticMarkup(createElement(LabTrendChart, { series: one }))).toBe("");
  });
});

describe("review status (counts come only from actual results)", () => {
  const counts = item("spec_counts", { kind: "interpretation", meta: { asked: "51", completed: "50", material_concern: "3", discussion_point: "20", needs_information: "10", no_material_concern: "17", unable_to_complete: "1" } });
  const stance = item("idoc_stance_summary", { kind: "interpretation", meta: { total: "4", agrees: "2", disagrees: "1", partially_agrees: "1" } });
  const status = buildReviewStatus(report({ 7: [counts, stance] }));
  it("reads the defined counts", () => {
    expect(status.outcomes).toMatchObject({ asked: 51, completed: 50, notCompleted: 1, materialConcern: 3 });
    expect(status.stances).toMatchObject({ total: 4, agrees: 2, disagrees: 1, partiallyAgrees: 1 });
  });
  it("labels a failed review as not a review and shows no percentage, score or probability", () => {
    const html = renderToStaticMarkup(createElement(ReviewStatusChart, { status }));
    expect(html).toContain("1 did not complete (no review)");
    expect(html).toContain("50 of 51 completed");
    const visible = html.replace(/<[^>]*>/g, " ");
    expect(visible).not.toMatch(/\d\s*%|confidence|probability|consensus reached/i);
    expect(visible).toContain("not scores");
  });
  it("shows nothing when the report carries no such counts, and rejects impossible counts", () => {
    expect(buildReviewStatus(report())).toEqual({});
    const bad = item("spec_counts", { meta: { asked: "3", completed: "9" } });
    expect(buildReviewStatus(report({ 7: [bad] })).outcomes).toBeUndefined();
    expect(renderToStaticMarkup(createElement(ReviewStatusChart, { status: {} }))).toBe("");
  });
});

describe("body-part mentions (no body picture)", () => {
  it("lists only the parts of the body the records mention, in their own words, and draws no marker", () => {
    const c = chooseIllustrations(["Pain in the upper right belly after meals", "Ultrasound mentions the gallbladder"]);
    expect(c[0].region).toBe("abdomen");
    expect(c[0]).not.toHaveProperty("quadrant"); // a side or quadrant is never inferred from an organ name
    const html = renderToStaticMarkup(createElement(BodyIllustrations, { choices: c }));
    expect(html).toContain("Parts of the body your records mention");
    expect(html).toContain("A mention is not a finding");
    expect(html).toContain("not your scan");
    expect(html).not.toContain("<svg"); // no outline, box or highlighted region
    expect(html).not.toMatch(/Right side|Left side|upper right/);
  });
  it("treats chest and heart as a mention, never as an abnormal finding", () => {
    const html = renderToStaticMarkup(createElement(BodyIllustrations, { choices: chooseIllustrations(["History of chest pain, heart review"]) }));
    expect(html).toContain("chest");
    expect(html).not.toMatch(/abnormal|blockage|narrowing|lesion/i);
    expect(html).not.toContain("<svg");
  });
  it("shows nothing when no body area is mentioned", () => {
    expect(chooseIllustrations(["HbA1c was checked", "Taking metformin"])).toEqual([]);
    expect(renderToStaticMarkup(createElement(BodyIllustrations, { choices: [] }))).toBe("");
  });
});

describe("timeline strip", () => {
  const data = {
    events: [
      { id: "e2", date: "2026-03-01", precision: "day", title: "Ultrasound", detail: "", factId: "f2" },
      { id: "e1", date: "2026-01-01", precision: "month", title: "Pain began", detail: "", factId: "f1", conflict: "Two dates" },
    ],
    gaps: [{ id: "g1", afterEventId: "e1", text: "gap" }],
    checks: [],
  } as never;
  it("places events proportionally in date order and marks conflicts", () => {
    const m = buildTimelineModel(data);
    expect(m.points.map((p) => p.id)).toEqual(["e1", "e2"]);
    expect(m.points[0].x).toBe(0);
    expect(m.points[1].x).toBe(1);
    const html = renderToStaticMarkup(createElement(JourneyTimelineStrip, { model: m }));
    expect(html).toContain("◆ two versions of this date");
    expect(html).toContain("1 possible gap");
    expect(html).toContain("Events without a readable date are not placed");
  });
  it("draws nothing for fewer than two dated events", () => {
    expect(renderToStaticMarkup(createElement(JourneyTimelineStrip, { model: buildTimelineModel({ events: [], gaps: [], checks: [] }) }))).toBe("");
  });
});

describe("document status", () => {
  const docs = [
    { id: "d1", name: "synthetic_report.pdf", status: "ready", pages: 2 },
    { id: "d2", name: "synthetic_photo.jpg", status: "needs_attention", note: "Very blurry." },
  ] as DocumentItem[];
  it("says plainly what could not be read and invents no finer state", () => {
    const rows = buildDocumentRows(docs);
    expect(rows.map((r) => r.outcome)).toEqual(["read", "needs_attention"]);
    const html = renderToStaticMarkup(createElement(DocumentStatusPanel, { rows }));
    expect(html).toContain("1 of 2 files read, 1 could not be read");
    expect(html).toContain("Nothing from it is in the report");
    expect(html).toContain("Very blurry.");
  });
});

describe("next steps", () => {
  const qs = Array.from({ length: 8 }, (_, i) => item(`q${i}`, { kind: "interpretation", text: `Question ${i}?` }));
  it("shows at most five questions and an urgent warning only when the assessment raised one", () => {
    const warn = item("idoc_warn_1", { kind: "interpretation", text: "Sudden severe pain needs same-day review.", meta: { urgency: "urgent_review" } });
    const routine = item("idoc_warn_2", { kind: "interpretation", text: "Routine point.", meta: { urgency: "routine" } });
    const steps = buildNextSteps(report({ 9: qs, 7: [warn, routine] }));
    expect(steps.questions).toHaveLength(5);
    expect(steps.warnings.map((w) => w.id)).toEqual(["idoc_warn_1"]);
    const html = renderToStaticMarkup(createElement(NextStepsPanel, { steps }));
    expect(html).toContain('role="alert"');
    expect(html).toContain("not a diagnosis");
  });
  it("shows no warning when none was raised", () => {
    const steps = buildNextSteps(report({ 9: qs.slice(0, 2) }));
    expect(steps.warnings).toEqual([]);
    expect(renderToStaticMarkup(createElement(NextStepsPanel, { steps }))).not.toContain("alert");
  });
});

describe("responsive layout rules", () => {
  it("declutters crowded time-line labels but still names every event in the list", () => {
    const events = Array.from({ length: 10 }, (_, i) => ({
      id: `e${i}`,
      date: `2026-03-${String(i + 1).padStart(2, "0")}`,
      precision: "day",
      title: `Visit ${i}`,
      detail: "",
      factId: `f${i}`,
    }));
    const html = renderToStaticMarkup(createElement(JourneyTimelineStrip, { model: buildTimelineModel({ events, gaps: [], checks: [] } as never) }));
    const drawnTitles = (html.match(/<text[^>]*text-\[12px\][^>]*>Visit \d</g) ?? []).length;
    expect(drawnTitles).toBeGreaterThan(0);
    expect(drawnTitles).toBeLessThan(10);
    for (let i = 0; i < 10; i++) expect(html).toContain(`· Visit ${i}`); // every event is in the text list
    expect(html).toContain('aria-label="Time line from 2026-03-01 to 2026-03-10');
  });
  it("anchors the first and last date labels inward so they are not clipped", () => {
    const html = renderToStaticMarkup(createElement(LabTrendChart, { series: series() }));
    expect(html).toContain('text-anchor="start"');
    expect(html).toContain('text-anchor="end"');
  });
});

describe("review status consistency", () => {
  it("shows no outcome bar when the categories do not add up to the completed reviews", () => {
    const off = item("spec_counts", { kind: "interpretation", meta: { asked: "10", completed: "10", material_concern: "5", discussion_point: "1" } });
    expect(buildReviewStatus(report({ 7: [off] })).outcomes).toBeUndefined();
    const ok = item("spec_counts", { kind: "interpretation", meta: { asked: "10", completed: "9", material_concern: "5", discussion_point: "1", no_material_concern: "3" } });
    expect(buildReviewStatus(report({ 7: [ok] })).outcomes).toMatchObject({ completed: 9, notCompleted: 1 });
  });
  it("accepts the demo item id that carries a scenario suffix", () => {
    const demo = item("spec_counts_cardiology", { kind: "interpretation", meta: { asked: "2", completed: "2", no_material_concern: "2" } });
    expect(buildReviewStatus(report({ 7: [demo] })).outcomes).toMatchObject({ asked: 2, completed: 2 });
  });
});

describe("the six document states (synthetic)", () => {
  const docs = [
    { id: "a", name: "full.pdf", status: "ready", pages: 2 },
    { id: "b", name: "partly.pdf", status: "partially_read", pages: 3 },
    { id: "c", name: "blurry.jpg", status: "needs_attention" },
    { id: "d", name: "broken.pdf", status: "failed" },
    { id: "e", name: "copy.pdf", status: "duplicate" },
    { id: "f", name: "busy.pdf", status: "processing" },
  ] as DocumentItem[];
  it("keeps each state apart and says what it means for the report", () => {
    const rows = buildDocumentRows(docs);
    expect(rows.map((r) => r.outcome)).toEqual(["read", "partially_read", "needs_attention", "failed", "duplicate", "reading"]);
    const html = renderToStaticMarkup(createElement(DocumentStatusPanel, { rows }));
    expect(html).toContain("1 of 6 files read");
    expect(html).toContain("1 only partly read");
    expect(html).toContain("2 could not be read");
    expect(html).toContain("What is on the other pages is not in the report");
    expect(html).toContain("Reading this file broke with an error");
  });
  it("never lists a partly read or failed file as fully read", () => {
    const rows = buildDocumentRows(docs);
    expect(rows.filter((r) => r.outcome === "read").map((r) => r.name)).toEqual(["full.pdf"]);
  });
});
