// @vitest-environment jsdom
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { decodePersonTrends } from "@/lib/api/http/people";

const m = vi.hoisted(() => ({ getPersonTrends: vi.fn() }));
vi.mock("@/lib/api", async () => {
  const actual = await vi.importActual<typeof import("@/lib/api")>("@/lib/api");
  return { ...actual, api: { getPersonTrends: m.getPersonTrends } };
});

import { PersonTrends } from "@/components/family/person-trends";

const wire = {
  series: [
    {
      name: "Haemoglobin",
      unit: "g/dL",
      range: { low: 12, high: 15 },
      points: [
        { date: "2026-01-10", value: 9.1, status: "low", case_id: "c1" },
        { date: "2026-05-12", value: 10.4, status: "low", case_id: "c2" },
      ],
      change: { absolute: 1.3, percent: 14.3 },
      versus_printed_range: "closer",
      summary: "Haemoglobin went up from 9.1 to 10.4 g/dL between 2026-01-10 and 2026-05-12.",
    },
  ],
  reports_used: 2,
};

describe("decodePersonTrends", () => {
  it("reads the wire into camelCase", () => {
    const d = decodePersonTrends(wire);
    expect(d.reportsUsed).toBe(2);
    expect(d.series[0].points[1]).toMatchObject({ caseId: "c2", value: 10.4 });
    expect(d.series[0].versusPrintedRange).toBe("closer");
  });
  it("refuses a key the backend should not send", () => {
    expect(() => decodePersonTrends({ ...wire, extra: 1 })).toThrow();
  });
});

describe("PersonTrends", () => {
  beforeEach(() => { m.getPersonTrends.mockReset(); });
  afterEach(cleanup);
  it("shows each series with its sentence, the printed range and the not-advice note", async () => {
    m.getPersonTrends.mockResolvedValue(decodePersonTrends(wire));
    render(<PersonTrends personId="p1" />);
    expect(await screen.findByTestId("person-trends")).toBeTruthy();
    expect(screen.getByText(/went up from 9.1 to 10.4/)).toBeTruthy();
    expect(screen.getByText(/printed range: 12 to 15/)).toBeTruthy();
    expect(screen.getByText(/not advice/)).toBeTruthy();
  });
  it("says there is nothing to compare yet", async () => {
    m.getPersonTrends.mockResolvedValue({ series: [], reportsUsed: 1 });
    render(<PersonTrends personId="p1" />);
    await waitFor(() => expect(screen.getByText(/Nothing to compare yet/)).toBeTruthy());
  });
  it("says so when it cannot load", async () => {
    m.getPersonTrends.mockRejectedValue(new Error("x"));
    render(<PersonTrends personId="p1" />);
    await waitFor(() => expect(screen.getByRole("alert")).toBeTruthy());
  });
});
