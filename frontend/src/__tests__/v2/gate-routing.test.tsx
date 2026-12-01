// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { createMockPatientApi, resetMockPatientData } from "@/v2/lib/api-mock";
import { setPatientApiForTests } from "@/v2/lib/api";
import { Tutorial } from "@/v2/screens/onboarding";
import { Gate } from "@/v2/ui/gate";
import { Providers } from "@/v2/ui/providers";
import { renderInApp, setup, swapApi, withOverrides } from "./harness";
import { nav } from "./nav-state";

vi.mock("next/navigation", async () => (await import("./nav-state")).navigationMock());
afterEach(cleanup);

async function fresh(opts: { session?: boolean; consent?: boolean; tutorial?: boolean; chosen?: boolean }) {
  localStorage.clear();
  sessionStorage.clear();
  resetMockPatientData();
  nav.push.mockClear();
  nav.replace.mockClear();
  const api = createMockPatientApi({ fast: true });
  setPatientApiForTests(api);
  if (opts.session) localStorage.setItem("rohini.v2.session", JSON.stringify({ email: "asha.demo@example.com", name: "Asha Verma" }));
  if (opts.consent) { const c = await api.getConsent(); await api.acceptConsent(c.current.version, c.current.policyVersion); }
  if (opts.tutorial) await api.completeTutorial();
  if (opts.chosen) { localStorage.setItem("rohini.v2.active", "p-owner"); sessionStorage.setItem("rohini.v2.chosen", "1"); }
  return api;
}
const show = () => render(<Providers><Gate page="app"><p>INSIDE THE APP</p></Gate></Providers>);

describe("the gates, as the app applies them", () => {
  it("1. not signed in: sign-in", async () => {
    await fresh({});
    show();
    await waitFor(() => expect(nav.replace).toHaveBeenCalledWith("/welcome"));
    expect(screen.queryByText("INSIDE THE APP")).toBeNull();
  });

  it("2. signed in, no consent yet: consent comes first, before the tutorial", async () => {
    await fresh({ session: true });
    show();
    await waitFor(() => expect(nav.replace).toHaveBeenCalledWith("/consent"));
    expect(nav.replace).not.toHaveBeenCalledWith("/tutorial");
  });

  it("3. consent given, tutorial not seen: tutorial", async () => {
    await fresh({ session: true, consent: true });
    show();
    await waitFor(() => expect(nav.replace).toHaveBeenCalledWith("/tutorial"));
  });

  it("4. tutorial seen, nobody chosen: the profile picker", async () => {
    await fresh({ session: true, consent: true, tutorial: true });
    show();
    await waitFor(() => expect(nav.replace).toHaveBeenCalledWith("/profiles"));
  });

  it("5. everything done: the app opens, and consent and tutorial are not asked again", async () => {
    await fresh({ session: true, consent: true, tutorial: true, chosen: true });
    show();
    await screen.findByText("INSIDE THE APP");
    expect(nav.replace).not.toHaveBeenCalled();
  });

  it("a consent version bump asks again, once", async () => {
    const api = await fresh({ session: true, consent: true, tutorial: true, chosen: true });
    const base = await api.getConsent();
    swapApi(withOverrides(api, { getConsent: async () => ({ ...base, needsConsent: true, accepted: { version: "old", acceptedAt: base.accepted!.acceptedAt } }) }));
    show();
    await waitFor(() => expect(nav.replace).toHaveBeenCalledWith("/consent"));
  });
});

describe("the tutorial", () => {
  it("saves its completion on the account (Skip counts), and a replay from Settings saves nothing and returns to Settings", async () => {
    const api = await fresh({ session: true, consent: true });
    const done = vi.spyOn(api, "completeTutorial");
    render(<Providers><Tutorial /></Providers>);
    fireEvent.click(await screen.findByRole("button", { name: "Skip" }));
    await waitFor(() => expect(done).toHaveBeenCalledTimes(1));
    cleanup();
    const api2 = await setup({ path: "/settings/tutorial" });
    const again = vi.spyOn(api2, "completeTutorial");
    renderInApp(<Tutorial replay />);
    fireEvent.click(await screen.findByRole("button", { name: "Skip" }));
    await waitFor(() => expect(nav.replace).toHaveBeenCalledWith("/settings"));
    expect(again).not.toHaveBeenCalled();
  });

  it("has exactly four screens with Next, Back, progress and a final button", async () => {
    await setup();
    renderInApp(<Tutorial />);
    await screen.findByText(/1 of 4/);
    expect(screen.getAllByRole("tab")).toHaveLength(4);
    for (let i = 0; i < 3; i++) { fireEvent.click(screen.getByRole("button", { name: /^Next/ })); await new Promise((r) => setTimeout(r, 400)); }
    await screen.findByText(/4 of 4/);
    expect(screen.getByRole("button", { name: /Get started/ })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Back" }));
    await screen.findByText(/3 of 4/);
  });
});
