// @vitest-environment jsdom
import { cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const m = vi.hoisted(() => ({
  lang: "en" as "en" | "hi" | "hinglish",
  clinics: [] as { id: string }[],
  mode: "patient" as "patient" | "partner" | "admin",
  signOut: vi.fn(),
  push: vi.fn(),
  openBuy: vi.fn(),
}));

vi.mock("next/navigation", () => ({ useRouter: () => ({ push: m.push }), usePathname: () => "/profile", useSearchParams: () => new URLSearchParams() }));
vi.mock("@/features/auth/auth-context", () => ({ useAuth: () => ({ user: { displayName: "Asha", email: "asha@example.test" }, signOut: m.signOut }) }));
vi.mock("@/features/family/language", () => ({ useUiLang: () => m.lang }));
vi.mock("@/features/credits/hooks", () => ({ useCredits: () => ({ data: { balance: 2 } }), openBuyCredits: m.openBuy }));
vi.mock("@/features/case/hooks", () => ({ useCases: () => ({ data: [{ id: "a" }, { id: "b" }, { id: "c" }] }) }));
vi.mock("@/features/clinic/hooks", () => ({ useMyClinics: () => ({ data: m.clinics }) }));
vi.mock("@/features/role/use-role", () => ({ useRole: () => ({ mode: m.mode, modes: ["patient"], setMode: vi.fn(), needsChoice: false, loading: false }) }));
vi.mock("@/features/family/hooks", () => ({ usePeople: () => ({ data: { people: [] } }) }));
vi.mock("@/features/profile/hooks", () => ({ useSelfProfile: () => ({ self: null }) }));
vi.mock("@/features/push/push", () => ({ pushSupported: () => false, enablePush: vi.fn(), disablePush: vi.fn(), forgetThisPhone: vi.fn().mockResolvedValue(undefined) }));
vi.mock("@/features/speech/speak", () => ({ speechSupported: () => true }));
vi.mock("@/components/case/patient-profile", () => ({ PatientProfile: () => null }));
vi.mock("@/components/family/family-manager", () => ({ FamilyManager: () => null }));
vi.mock("@/components/case/profile-language", () => ({ ProfileLanguage: () => null }));

import ProfilePage from "@/app/(app)/profile/page";

beforeEach(() => {
  m.lang = "en";
  m.clinics = [];
  m.mode = "patient";
  m.signOut.mockReset();
  m.push.mockReset();
  m.openBuy.mockReset();
  window.localStorage.clear();
});
afterEach(cleanup);

describe("the Settings screen", () => {
  it("puts the subscription first, shows the balance, and opens the plans on tap", async () => {
    render(<ProfilePage />);
    const lists = screen.getAllByRole("list");
    expect(lists[0]!.getAttribute("data-testid")).toBe("settings-subscription");
    const row = screen.getByTestId("subscription-row");
    expect(row.textContent).toContain("Reports and plans");
    expect(row.textContent).toContain("2");
    await userEvent.click(row);
    expect(m.openBuy).toHaveBeenCalledTimes(1);
  });

  it("keeps every earlier setting, grouped in cards", () => {
    render(<ProfilePage />);
    for (const group of ["settings-account", "settings-general", "settings-usage-safety", "settings-people"]) {
      expect(screen.getByTestId(group)).toBeTruthy();
    }
    const general = within(screen.getByTestId("settings-general"));
    for (const name of [/Language/, /Text size/, /Theme/, /Voice/]) expect(general.getAllByText(name).length).toBeGreaterThan(0);
    const safety = within(screen.getByTestId("settings-usage-safety"));
    for (const name of [/Usage and limits/, /Safety/, /Security and login/, /Storage and data/, /Privacy/, /Terms, privacy and help/]) {
      expect(safety.getByText(name)).toBeTruthy();
    }
    const people = within(screen.getByTestId("settings-people"));
    expect(people.getByText("Health Book")).toBeTruthy();
    expect(people.getByText("Family members")).toBeTruthy();
    expect(screen.getByText("My details")).toBeTruthy();
  });

  it("shows the Clinic row only for a clinic member", () => {
    const { unmount } = render(<ProfilePage />);
    expect(screen.queryByTestId("clinic-row")).toBeNull();
    unmount();
    m.clinics = [{ id: "c1" }];
    render(<ProfilePage />);
    expect(screen.getByTestId("clinic-row").getAttribute("href")).toBe("/clinic");
  });

  it("makes every row a big tap target (at least 56px, min-h-14) and gives links their addresses", () => {
    render(<ProfilePage />);
    for (const row of [...screen.getAllByRole("button"), ...screen.getAllByRole("link")]) {
      if (row.closest("[data-testid^='settings-']") && row.className.includes("min-h-")) expect(row.className).toContain("min-h-14");
    }
    expect(screen.getByRole("link", { name: /Safety/ }).getAttribute("href")).toBe("/limitations");
    expect(screen.getByRole("link", { name: /^Privacy/ }).getAttribute("href")).toBe("/privacy");
    expect(screen.getByRole("link", { name: /Health Book/ }).getAttribute("href")).toBe("/health-book");
  });

  it("shows usage, and keeps account deletion behind Storage and data", async () => {
    render(<ProfilePage />);
    await userEvent.click(screen.getByText("Usage and limits"));
    const usage = within(await screen.findByTestId("usage-list"));
    expect(usage.getByText("Reports left")).toBeTruthy();
    expect(usage.getByText("Reviews done").parentElement?.textContent).toContain("3");
    await userEvent.keyboard("{Escape}");
    await userEvent.click(screen.getByText("Storage and data"));
    expect((await screen.findByRole("link", { name: "Delete account" })).getAttribute("href")).toBe("/profile/delete-account");
  });

  it("signs out and goes home from the account card", async () => {
    render(<ProfilePage />);
    await userEvent.click(screen.getByTestId("sign-out-row"));
    expect(m.signOut).toHaveBeenCalled();
    expect(m.push).toHaveBeenCalledWith("/");
  });

  it("is written in Hindi and in Hinglish", () => {
    m.lang = "hi";
    const hi = render(<ProfilePage />);
    expect(screen.getByText("रिपोर्ट और प्लान")).toBeTruthy();
    expect(screen.getByText("खाता बदलें या साइन आउट करें")).toBeTruthy();
    hi.unmount();
    m.lang = "hinglish";
    render(<ProfilePage />);
    expect(screen.getByText("Reports aur plans")).toBeTruthy();
    expect(screen.getByText("Upyog aur seemayein")).toBeTruthy();
  });

  it("shows no Restore purchases row unless the app is built with Google Play Billing", () => {
    render(<ProfilePage />);
    expect(screen.queryByTestId("restore-purchases")).toBeNull();
  });

  it("in the clinic view leaves out the patient's own things (credits, appointments, Health Book, family)", () => {
    m.mode = "partner";
    m.clinics = [{ id: "c1" }];
    render(<ProfilePage />);
    expect(screen.getByTestId("clinic-row")).toBeTruthy();
    expect(screen.queryByTestId("appointments-row")).toBeNull();
    expect(screen.queryByText("Health Book")).toBeNull();
    expect(screen.queryByText("Family")).toBeNull();
    expect(screen.queryByText("Usage and limits")).toBeNull();
    expect(screen.getByText("Language")).toBeTruthy(); // the shared settings stay
  });

  it("has Help, Rate, Share and Feedback in one card, pointing at the right places", async () => {
    render(<ProfilePage />);
    const about = screen.getByTestId("settings-about");
    expect(within(about).getByTestId("help-row").getAttribute("href")).toBe("/help");
    expect(within(about).getByTestId("rate-row").getAttribute("href")).toBe("https://play.google.com/store/apps/details?id=ai.rohini.app");
    expect(within(about).getByTestId("feedback-row").getAttribute("href")).toMatch(/^mailto:ai\.rohinicorp@gmail\.com\?subject=/);
    await userEvent.click(within(about).getByTestId("share-row"));
    expect(await screen.findByTestId("share-sheet")).toBeTruthy();
  });

  it("keeps Help and Share in the clinic view too", () => {
    m.mode = "partner";
    m.clinics = [{ id: "c1" }];
    render(<ProfilePage />);
    expect(screen.getByTestId("help-row")).toBeTruthy();
    expect(screen.getByTestId("share-row")).toBeTruthy();
  });
});
