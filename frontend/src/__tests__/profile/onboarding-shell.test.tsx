// @vitest-environment jsdom
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { PeopleList, Person } from "@/domain/types";

const h = vi.hoisted(() => ({
  listPeople: vi.fn(),
  updatePerson: vi.fn(),
  acceptConsent: vi.fn(),
  role: { mode: "patient" as "patient" | "partner" | "admin", modes: ["patient"], needsChoice: false, loading: false },
  auth: { status: "authed" as const, user: { email: "me@example.test", displayName: "Me", consentedAt: "2026-10-01T00:00:00Z" as string | null }, wakeup: "idle" as const, retry: vi.fn() },
}));

vi.mock("@/lib/api", async () => {
  const actual = await vi.importActual<typeof import("@/lib/api")>("@/lib/api");
  return { ...actual, api: { listPeople: h.listPeople, updatePerson: h.updatePerson } };
});
vi.mock("next/navigation", () => ({ usePathname: () => "/home", useSearchParams: () => new URLSearchParams(), useRouter: () => ({ replace: vi.fn(), push: vi.fn() }) }));
vi.mock("@/features/auth/auth-context", () => ({ useAuth: () => ({ ...h.auth, acceptConsent: h.acceptConsent }) }));
vi.mock("@/features/role/use-role", () => ({ useRole: () => ({ ...h.role, setMode: vi.fn() }) }));
vi.mock("@/components/layout/sidebar", () => ({ Sidebar: () => <nav>sidebar</nav> }));
vi.mock("@/components/credits/buy-credits-dialog", () => ({ BuyCreditsDialog: () => null }));
vi.mock("@/components/layout/disclaimer-bar", () => ({ DisclaimerNote: () => null }));

import { AppShell } from "@/components/layout/app-shell";
import { invalidateQueries } from "@/lib/use-query";

const self = (over: Partial<Person> = {}): Person => ({ id: "p-me", displayName: "Me", relation: "self", isSelf: true, createdAt: "2026-10-01T00:00:00Z", ...over });
const list = (p: Person): PeopleList => ({ people: [p], maxOthers: 4, slotsLeft: 4 });
const renderShell = () => render(<AppShell><p>home page</p></AppShell>);

beforeEach(() => {
  Object.values({ a: h.listPeople, b: h.updatePerson, c: h.acceptConsent }).forEach((m) => m.mockReset());
  h.auth.user.consentedAt = "2026-10-01T00:00:00Z";
  h.role = { mode: "patient", modes: ["patient"], needsChoice: false, loading: false };
  window.localStorage.clear();
});
afterEach(cleanup);

describe("the one-time 'about you' screen", () => {
  it("is skipped for someone whose details are complete", async () => {
    h.listPeople.mockResolvedValue(list(self({ ageYears: 32, sex: "M" })));
    renderShell();
    expect(await screen.findByText("home page")).toBeTruthy();
    expect(screen.queryByTestId("onboarding")).toBeNull();
  });

  it("is shown once to an existing user whose age or sex is missing, then never again", async () => {
    let saved: Person = self();
    h.listPeople.mockImplementation(async () => list(saved));
    h.updatePerson.mockImplementation(async (_id: string, patch: { ageYears: number; sex: "F" | "M" | "X" }) => {
      saved = self({ ageYears: patch.ageYears, sex: patch.sex });
      return saved;
    });
    renderShell();
    expect(await screen.findByTestId("onboarding")).toBeTruthy();
    expect(screen.queryByText("home page")).toBeNull();
    expect(screen.queryByText(/not medical advice/i)).toBeNull(); // consent already given: nothing else to tick
    await userEvent.type(screen.getByLabelText("Age (years)"), "32");
    await userEvent.click(screen.getByRole("radio", { name: "Male" }));
    await userEvent.click(screen.getByRole("button", { name: "Continue" }));
    await waitFor(() => expect(h.updatePerson).toHaveBeenCalledWith("p-me", { sex: "M", ageYears: 32, ageMonths: 0 }));
    invalidateQueries();
    expect(await screen.findByText("home page")).toBeTruthy();
    expect(screen.queryByTestId("onboarding")).toBeNull();
  });

  it("keeps consent on the same screen for a first sign-in, and sends nothing until both are given", async () => {
    h.auth.user.consentedAt = null;
    h.listPeople.mockResolvedValue(list(self()));
    h.updatePerson.mockResolvedValue(self({ ageYears: 30, sex: "F" }));
    renderShell();
    expect(await screen.findByTestId("onboarding")).toBeTruthy();
    await userEvent.type(screen.getByLabelText("Age (years)"), "30");
    await userEvent.click(screen.getByRole("radio", { name: "Female" }));
    expect(screen.getByText("Are you pregnant? (optional)")).toBeTruthy();
    await userEvent.click(screen.getByRole("button", { name: "Continue" }));
    expect(await screen.findByText("Please tick the box to continue.")).toBeTruthy();
    expect(h.updatePerson).not.toHaveBeenCalled();
    await userEvent.click(screen.getByRole("checkbox"));
    await userEvent.click(screen.getByRole("button", { name: "Continue" }));
    await waitFor(() => expect(h.updatePerson).toHaveBeenCalledWith("p-me", { sex: "F", ageYears: 30, ageMonths: 0 }));
    await waitFor(() => expect(h.acceptConsent).toHaveBeenCalledTimes(1));
  });

  it("asks months only under 2 years and refuses an empty form", async () => {
    h.listPeople.mockResolvedValue(list(self()));
    renderShell();
    await screen.findByTestId("onboarding");
    expect(screen.queryByLabelText("Months")).toBeNull();
    await userEvent.type(screen.getByLabelText("Age (years)"), "1");
    expect(screen.getByLabelText("Months")).toBeTruthy();
    await userEvent.clear(screen.getByLabelText("Age (years)"));
    await userEvent.click(screen.getByRole("button", { name: "Continue" }));
    expect(await screen.findByText("Please enter an age from 0 to 120.")).toBeTruthy();
    expect(h.updatePerson).not.toHaveBeenCalled();
  });

  it("asks a brand-new account how it will use the app BEFORE any patient form", async () => {
    h.auth.user.consentedAt = null;
    h.role = { mode: "patient", modes: ["patient"], needsChoice: true, loading: false };
    h.listPeople.mockResolvedValue(list(self()));
    renderShell();
    expect(await screen.findByTestId("role-chooser")).toBeTruthy();
    expect(screen.queryByTestId("onboarding")).toBeNull();
    expect(screen.queryByLabelText("Age (years)")).toBeNull();
  });

  it("never shows a clinic or doctor the patient's age and sex form", async () => {
    h.auth.user.consentedAt = null;
    h.role = { mode: "partner", modes: ["patient", "partner"], needsChoice: false, loading: false };
    h.listPeople.mockResolvedValue(list(self())); // no age, no sex, no consent: a patient would be stopped here
    renderShell();
    expect(await screen.findByText("home page")).toBeTruthy();
    expect(screen.queryByTestId("onboarding")).toBeNull();
  });

  it("still asks a patient for the details the review needs, once they have chosen", async () => {
    h.auth.user.consentedAt = null;
    h.role = { mode: "patient", modes: ["patient"], needsChoice: false, loading: false };
    h.listPeople.mockResolvedValue(list(self()));
    renderShell();
    expect(await screen.findByTestId("onboarding")).toBeTruthy();
  });
});
