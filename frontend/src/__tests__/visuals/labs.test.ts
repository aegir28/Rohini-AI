import { describe, expect, it } from "vitest";
import { buildLabSeries, parseRange, parseValue } from "@/lib/visuals/labs";
import { lab, report } from "./support";

const R = "4.0-5.6";

describe("lab trend mapping (synthetic data)", () => {
  it("plots two dated numeric results with their unit and the stated range, oldest first", () => {
    const s = buildLabSeries(
      report({ 4: [lab("b", { value: "8.2", unit: "%", date: "2026-03-12", range: R }), lab("a", { value: "7.1", unit: "%", date: "2025-09-01", range: R })] }),
    );
    expect(s).toHaveLength(1);
    expect(s[0].chartable).toBe(true);
    expect(s[0].unit).toBe("%");
    expect(s[0].points.map((p) => [p.date, p.value])).toEqual([["2025-09-01", 7.1], ["2026-03-12", 8.2]]);
    expect(s[0].band).toMatchObject({ low: 4, high: 5.6 });
    expect(s[0].points.every((p) => p.position === "above")).toBe(true);
  });

  it("does not draw a trend from one result, and never invents a second point", () => {
    const [s] = buildLabSeries(report({ 4: [lab("a", { value: "8.2", unit: "%", date: "2026-03-12" })] }));
    expect(s.chartable).toBe(false);
    expect(s.points).toHaveLength(1);
  });

  it("keeps a missing measurement separate from a normal one", () => {
    const [s] = buildLabSeries(
      report({ 4: [lab("a", { value: "5.0", unit: "%", date: "2026-01-01", range: R }), lab("b", { date: "2026-02-01", range: R }), lab("c", { value: "5.1", unit: "%", date: "2026-03-01", range: R })] }),
    );
    expect(s.points.map((p) => p.position)).toEqual(["within", "within"]);
    expect(s.notPlotted).toHaveLength(1);
    expect(s.notPlotted[0].position).toBe("missing");
    expect(s.notes.join(" ")).toMatch(/missing measurement, not a normal result/);
  });

  it("never plots a result with no readable date", () => {
    const [s] = buildLabSeries(
      report({ 4: [lab("a", { value: "5.0", unit: "%", date: "2026-01-01" }), lab("b", { value: "5.2", unit: "%" }), lab("c", { value: "5.3", unit: "%", date: "2026-04-01" })] }),
    );
    expect(s.points).toHaveLength(2);
    expect(s.notPlotted.map((p) => p.value)).toEqual([5.2]);
  });

  it("keeps different units as separate series and never converts", () => {
    const out = buildLabSeries(
      report({ 4: [lab("a", { test: "Synthetic Glucose", value: "5.5", unit: "mmol/L", date: "2026-01-01" }), lab("b", { test: "Synthetic Glucose", value: "99", unit: "mg/dL", date: "2026-02-01" })] }),
    );
    expect(out).toHaveLength(2);
    expect(out.every((s) => s.notes.join(" ").includes("more than one unit"))).toBe(true);
  });

  it("does not plot comparator or prose values", () => {
    expect(parseValue("<5", "mg/L")).toBeNull();
    expect(parseValue("negative", undefined)).toBeNull();
    expect(parseValue("8.2 %", "mg/L")).toBeNull(); // two different units: ambiguous
    expect(parseValue("8.2 %", undefined)).toEqual({ value: 8.2, unit: "%" });
  });

  it("draws no band when the stated ranges differ between dates, and none when no range is stated", () => {
    const [a] = buildLabSeries(
      report({ 4: [lab("a", { value: "5", unit: "u", date: "2026-01-01", range: "4-6" }), lab("b", { value: "5", unit: "u", date: "2026-02-01", range: "4-5.5" })] }),
    );
    expect(a.band).toBeUndefined();
    const [b] = buildLabSeries(report({ 4: [lab("a", { value: "5", unit: "u", date: "2026-01-01" }), lab("b", { value: "6", unit: "u", date: "2026-02-01" })] }));
    expect(b.band).toBeUndefined();
    expect(b.points.every((p) => p.position === "unknown")).toBe(true);
  });

  it("parses stated ranges and leaves unparseable text unplotted", () => {
    expect(parseRange("4.0 – 5.6")).toMatchObject({ low: 4, high: 5.6 });
    expect(parseRange("<5.7")).toMatchObject({ high: 5.7 });
    expect(parseRange("normal")).toEqual({ text: "normal" });
  });

  it("ignores everything that is not a lab", () => {
    const imaging = lab("x", { value: "2", unit: "mm", date: "2026-01-01" });
    imaging.meta = { ...imaging.meta, kind: "imaging" };
    expect(buildLabSeries(report({ 4: [imaging] }))).toEqual([]);
  });
});
