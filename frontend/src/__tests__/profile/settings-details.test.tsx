// @vitest-environment jsdom
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Person } from "@/domain/types";

const m = vi.hoisted(() => ({ listPeople: vi.fn(), updatePerson: vi.fn() }));
vi.mock("@/lib/api", async () => {
  const actual = await vi.importActual<typeof import("@/lib/api")>("@/lib/api");
  return { ...actual, api: { listPeople: m.listPeople, updatePerson: m.updatePerson } };
});

import { PatientProfile } from "@/components/case/patient-profile";

const me: Person = { id: "p-me", displayName: "Me", relation: "self", isSelf: true, createdAt: "2026-10-01T00:00:00Z", ageYears: 32, sex: "M" };

beforeEach(() => {
  Object.values(m).forEach((f) => f.mockReset());
  m.listPeople.mockResolvedValue({ people: [me], maxOthers: 4, slotsLeft: 4 });
  window.localStorage.clear();
});
afterEach(cleanup);

describe("Settings: my details", () => {
  it("shows the saved details and edits them in a sheet", async () => {
    m.updatePerson.mockResolvedValue({ ...me, ageYears: 33 });
    render(<PatientProfile />);
    expect(await screen.findByText("Me · 32 · Male")).toBeTruthy();
    await userEvent.click(screen.getByRole("button", { name: "Edit details" }));
    const age = (await screen.findByLabelText("Age (years)")) as HTMLInputElement;
    await userEvent.clear(age);
    await userEvent.type(age, "33");
    await userEvent.click(screen.getByRole("button", { name: "Save" }));
    await waitFor(() => expect(m.updatePerson).toHaveBeenCalledWith("p-me", { sex: "M", ageYears: 33, ageMonths: 0 }));
  });
});
