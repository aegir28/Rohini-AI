// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

const m = vi.hoisted(() => ({ getMyAppointments: vi.fn() }));
vi.mock("@/lib/api", async () => {
  const actual = await vi.importActual<typeof import("@/lib/api")>("@/lib/api");
  return { ...actual, api: { ...m } };
});
vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn(), replace: vi.fn() }), useSearchParams: () => new URLSearchParams() }));

import AppointmentsPage from "@/app/(app)/appointments/page";
import { SlotPicker } from "@/components/visit/slot-picker";
import { ConsentCard } from "@/components/visit/consent-card";
import { mockSlotsFor } from "@/mocks/visit-patient-mock";

afterEach(() => {
  cleanup();
  vi.unstubAllEnvs();
});

describe("with the flag off the existing flow keeps working", () => {
  it("/appointments shows the old list (day-part requests), not the new bookings", async () => {
    m.getMyAppointments.mockResolvedValue([]);
    render(<AppointmentsPage />);
    expect(await screen.findByRole("heading", { level: 1 })).toBeTruthy();
    expect(screen.queryByTestId("my-bookings")).toBeNull();
    expect(m.getMyAppointments).toHaveBeenCalled();
  });
  it("with the flag on it shows the new bookings and never asks the old list", async () => {
    vi.stubEnv("NEXT_PUBLIC_VISIT_FLOW_ENABLED", "true");
    m.getMyAppointments.mockClear();
    render(<AppointmentsPage />);
    expect(await screen.findByTestId("my-bookings")).toBeTruthy();
    expect(m.getMyAppointments).not.toHaveBeenCalled();
  });
});

describe("accessibility basics", () => {
  it("slot chips are at least 44 px high, are buttons with a pressed state, and groups are labelled", () => {
    const slots = mockSlotsFor("X");
    render(<SlotPicker slots={slots} value={slots[0]!.start} onChange={() => undefined} lang="en" />);
    for (const b of [...screen.getAllByTestId("day-chip"), ...screen.getAllByTestId("time-chip")]) {
      expect(b.tagName).toBe("BUTTON");
      expect(b.className).toContain("min-h-11"); // 44 px
      expect(b.hasAttribute("aria-pressed")).toBe(true);
    }
    expect(screen.getByRole("group", { name: "Day" })).toBeTruthy();
    expect(screen.getByRole("group", { name: "Time" })).toBeTruthy();
  });

  it("the consent ticks are real labelled checkboxes at least 24 px with a 48 px row", () => {
    render(
      <ConsentCard
        lang="en"
        clinic="City Clinic"
        people={[{ id: "me", name: "Asha K", age: 41, sex: "female", isSelf: true }]}
        who={{ id: "me", name: "Asha K", age: 41, sex: "female", isSelf: true }}
        onWho={() => undefined}
        brief={{ status: "loading" }}
        briefOn
        onBriefOn={() => undefined}
        days={30}
        onDays={() => undefined}
        phoneOn={false}
        onPhoneOn={() => undefined}
        agree={false}
        onAgree={() => undefined}
      />,
    );
    const agree = screen.getByLabelText(/I agree to send this request to City Clinic/);
    expect(agree.getAttribute("type")).toBe("checkbox");
    expect(agree.className).toContain("size-6");
    expect(agree.closest("label")!.className).toContain("min-h-12");
    expect(screen.getByLabelText("Also share my one-page brief")).toBeTruthy();
  });
});
