// @vitest-environment jsdom
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { PeopleList, Person } from "@/domain/types";

const h = vi.hoisted(() => ({
  listPeople: vi.fn(),
  updatePerson: vi.fn(),
  acceptConsent: vi.fn(),
  auth: { status: "authed" as const, user: { email: "me@example.test", displayName: "Me", consentedAt: "2026-10-01T00:00:00Z" as string | null }, wakeup: "idle" as const, retry: vi.fn() },
}));

vi.mock("@/lib/api", async () => {
  const actual = await vi.importActual<typeof import("@/lib/api")>("@/lib/api");
  return { ...actual, api: { listPeople: h.listPeople, updatePerson: h.updatePerson } };
});
vi.mock("next/navigation", () => ({ usePathname: () => "/home", useSearchParams: () => new URLSearchParams(), useRouter: () => ({ replace: vi.fn(), push: vi.fn() }) }));
vi.mock("@/features/auth/auth-context", () => ({ useAuth: () => ({ ...h.auth, acceptConsent: h.acceptConsent }) }));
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
  window.localStorage.clear();
  window.localStorage.setItem("sevoai.testNoticeAck.v1", "1"); // the first-run notice is tested below
  window.localStorage.setItem("rohini.mode.v1", "patient"); // so the role chooser never replaces the page mid-test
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
});

describe("the test-version notice (first run)", () => {
  beforeEach(() => window.localStorage.removeItem("sevoai.testNoticeAck.v1"));

  it("comes before everything else, in English, and is remembered once accepted", async () => {
    h.listPeople.mockResolvedValue(list(self({ ageYears: 32, sex: "M" })));
    renderShell();
    const screenEl = await screen.findByTestId("test-version-first-run");
    expect(screenEl.textContent).toMatch(/test version/i);
    expect(screenEl.textContent).toMatch(/sample, fictional records only/i);
    expect(screen.queryByText("home page")).toBeNull();
    await userEvent.click(screen.getByRole("button", { name: "I understand" }));
    expect(await screen.findByText("home page")).toBeTruthy();
    expect(window.localStorage.getItem("sevoai.testNoticeAck.v1")).toBe("1");
  });

  it("is in Hindi for a Hindi reader", async () => {
    window.localStorage.setItem("sevoai.reportLanguage.v1", "hi");
    h.listPeople.mockResolvedValue(list(self({ ageYears: 32, sex: "M" })));
    renderShell();
    const screenEl = await screen.findByTestId("test-version-first-run");
    await waitFor(() => expect(screenEl.textContent).toMatch(/परीक्षण संस्करण/));
    expect(screenEl.textContent).toMatch(/काल्पनिक रिकॉर्ड/);
  });

  it("is shown before the consent screen on a first sign-in", async () => {
    h.auth.user.consentedAt = null;
    h.listPeople.mockResolvedValue(list(self()));
    renderShell();
    expect(await screen.findByTestId("test-version-first-run")).toBeTruthy();
    expect(screen.queryByTestId("onboarding")).toBeNull();
    await userEvent.click(screen.getByRole("button", { name: "I understand" }));
    expect(await screen.findByTestId("onboarding")).toBeTruthy();
    expect(screen.getByTestId("test-version-banner").textContent).toMatch(/sample, fictional records only/i);
  });
});
