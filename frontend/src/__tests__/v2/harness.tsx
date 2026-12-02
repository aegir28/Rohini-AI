import { render } from "@testing-library/react";
import type { ReactElement, ReactNode } from "react";
import { createMockPatientApi, resetMockPatientData } from "@/v2/lib/api-mock";
import { clearCache } from "@/v2/lib/swr";
import { setPatientApiForTests, type PatientApi } from "@/v2/lib/api";
import { useAccount } from "@/v2/state/account";
import { Providers } from "@/v2/ui/providers";

/** Shared pieces of the screen tests: a signed-in mock session and the real providers. */
export { nav, navigationMock } from "./nav-state";
import { nav } from "./nav-state";

/** Signed in, consent given and tutorial seen: the state in which the app screens are shown. */
export async function setup(opts: { path?: string; search?: string; api?: PatientApi; profileId?: string } = {}): Promise<PatientApi> {
  localStorage.clear();
  sessionStorage.clear();
  clearCache();
  resetMockPatientData();
  nav.push.mockClear();
  nav.replace.mockClear();
  nav.back.mockClear();
  nav.path = opts.path ?? "/new";
  nav.search = opts.search ?? "";
  localStorage.setItem("rohini.v2.session", JSON.stringify({ email: "asha.demo@example.com", name: "Asha Verma" }));
  const api = opts.api ?? createMockPatientApi({ fast: true });
  setPatientApiForTests(api);
  const v = await api.getConsent();
  await api.acceptConsent(v.current.version, v.current.policyVersion);
  await api.completeTutorial();
  localStorage.setItem("rohini.v2.active", opts.profileId ?? "p-owner");
  sessionStorage.setItem("rohini.v2.chosen", "1");
  return api;
}

/** Renders a screen once the account has loaded and a profile is active (what the gates guarantee in the real app). */
function Ready({ children }: { children: ReactNode }) {
  const { gate } = useAccount();
  return gate === null ? <>{children}</> : null;
}
export const renderInApp = (ui: ReactElement) =>
  render(
    <Providers>
      <Ready>{ui}</Ready>
    </Providers>,
  );

/** Swap the API the screens talk to, keeping the signed-in state and stored data. */
export const swapApi = (api: PatientApi): void => setPatientApiForTests(api);

/** Wraps an API so single methods can be replaced (a stalled feed, a failing call) while the rest keeps working. */
export const withOverrides = (api: PatientApi, over: Partial<PatientApi>): PatientApi => ({ ...api, ...over });
