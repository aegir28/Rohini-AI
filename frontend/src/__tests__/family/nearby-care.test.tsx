// @vitest-environment jsdom
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const m = vi.hoisted(() => ({
  getNearbyPartners: vi.fn(),
  recordPartnerLead: vi.fn(),
  reportPartner: vi.fn(),
}));
vi.mock("@/lib/api", async () => {
  const actual = await vi.importActual<typeof import("@/lib/api")>("@/lib/api");
  return { ...actual, api: { ...m } };
});

import { NearbyCare } from "@/components/nearby/nearby-care";

const PARTNER = {
  id: "p1",
  code: "NARAYANABGLR",
  label: "Narayana Health City",
  kind: "hospital" as const,
  city: "Bengaluru",
  specialty: "Cardiology",
  phone: "+91 80 7122 2222",
  bookingUrl: undefined,
  featured: true,
  distanceKm: 4.2,
};

function mockGeolocation(behavior: "success" | "denied") {
  Object.defineProperty(global.navigator, "geolocation", {
    configurable: true,
    value: {
      getCurrentPosition: (ok: PositionCallback, err?: PositionErrorCallback) => {
        if (behavior === "success") ok({ coords: { latitude: 12.97, longitude: 77.59 } } as GeolocationPosition);
        else err?.({ code: 1, message: "denied" } as GeolocationPositionError);
      },
    },
  });
}

beforeEach(() => {
  m.getNearbyPartners.mockReset();
  m.recordPartnerLead.mockReset().mockResolvedValue(undefined);
  m.reportPartner.mockReset().mockResolvedValue(undefined);
});
afterEach(() => {
  cleanup();
  Reflect.deleteProperty(global.navigator, "geolocation");
});

describe("NearbyCare", () => {
  it("starts with the opt-in prompt and asks for no data before it is tapped", () => {
    render(<NearbyCare />);
    expect(screen.getByRole("button", { name: "Show nearby care" })).toBeTruthy();
    expect(m.getNearbyPartners).not.toHaveBeenCalled();
  });

  it("shows distance-sorted partners once location is granted", async () => {
    mockGeolocation("success");
    m.getNearbyPartners.mockResolvedValue([PARTNER]);
    render(<NearbyCare />);
    await userEvent.click(screen.getByRole("button", { name: "Show nearby care" }));
    expect(await screen.findByText("Narayana Health City")).toBeTruthy();
    expect(screen.queryByText("Partner")).toBeNull(); // no "Featured"/"Partner" badge: nothing implies paid ranking
    expect(screen.queryByText(/featured/i)).toBeNull();
    expect(screen.getByText("4.2 km away")).toBeTruthy();
    expect(m.getNearbyPartners).toHaveBeenCalledWith(12.97, 77.59);
  });

  it("lists nearest first even if the server sends a featured one first", async () => {
    mockGeolocation("success");
    m.getNearbyPartners.mockResolvedValue([
      { ...PARTNER, id: "far", label: "Far Hospital", featured: true, distanceKm: 9 },
      { ...PARTNER, id: "near", label: "Near Clinic", featured: false, distanceKm: 1 },
    ]);
    render(<NearbyCare />);
    await userEvent.click(screen.getByRole("button", { name: "Show nearby care" }));
    await screen.findByText("Near Clinic");
    const names = screen.getAllByTestId("nearby-partner-card").map((c) => c.textContent ?? "");
    expect(names[0]).toContain("Near Clinic");
    expect(names[1]).toContain("Far Hospital");
  });

  it("falls back to a default area and says so when location is denied", async () => {
    mockGeolocation("denied");
    m.getNearbyPartners.mockResolvedValue([PARTNER]);
    render(<NearbyCare />);
    await userEvent.click(screen.getByRole("button", { name: "Show nearby care" }));
    expect(await screen.findByText(/Location is off/)).toBeTruthy();
    expect(m.getNearbyPartners).toHaveBeenCalled();
  });

  it("shows an empty state when nothing is nearby", async () => {
    mockGeolocation("success");
    m.getNearbyPartners.mockResolvedValue([]);
    render(<NearbyCare />);
    await userEvent.click(screen.getByRole("button", { name: "Show nearby care" }));
    expect(await screen.findByText(/No tied-up care found nearby yet/)).toBeTruthy();
  });

  it("records a lead when the doctor's directions link is tapped", async () => {
    mockGeolocation("success");
    m.getNearbyPartners.mockResolvedValue([PARTNER]);
    render(<NearbyCare />);
    await userEvent.click(screen.getByRole("button", { name: "Show nearby care" }));
    await screen.findByText("Narayana Health City");
    await userEvent.click(screen.getByRole("link", { name: /Directions/ }));
    await waitFor(() => expect(m.recordPartnerLead).toHaveBeenCalledWith("p1", "directions"));
  });

  it("passes a chosen case and its run, and the clinic phone, to each Request appointment link", async () => {
    mockGeolocation("success");
    m.getNearbyPartners.mockResolvedValue([PARTNER]);
    render(<NearbyCare pick={{ caseId: "c1", runId: "r1" }} />);
    await userEvent.click(screen.getByRole("button", { name: /./ }));
    const link = await screen.findByTestId("request-appointment-link");
    expect(link.getAttribute("href")).toMatch(/^\/appointment\/?\?code=NARAYANABGLR&phone=%2B918071222222&case=c1&run=r1$/);
  });

  it("records a viewed lead once the list renders, without the person doing anything", async () => {
    mockGeolocation("success");
    m.getNearbyPartners.mockResolvedValue([PARTNER]);
    render(<NearbyCare />);
    await userEvent.click(screen.getByRole("button", { name: "Show nearby care" }));
    await screen.findByText("Narayana Health City");
    await waitFor(() => expect(m.recordPartnerLead).toHaveBeenCalledWith("p1", "viewed"));
  });

  it("lets a person report a listing, and says thank you", async () => {
    mockGeolocation("success");
    m.getNearbyPartners.mockResolvedValue([PARTNER]);
    render(<NearbyCare />);
    await userEvent.click(screen.getByRole("button", { name: "Show nearby care" }));
    await screen.findByText("Narayana Health City");
    expect(m.reportPartner).not.toHaveBeenCalled(); // nothing is sent until a reason is chosen
    await userEvent.click(screen.getByRole("button", { name: "Report a problem" }));
    await userEvent.click(screen.getByRole("button", { name: "Nobody answered" }));
    await waitFor(() => expect(m.reportPartner).toHaveBeenCalledWith("p1", "no_answer"));
    expect(await screen.findByText("Thank you. We will check this listing.")).toBeTruthy();
  });
});
