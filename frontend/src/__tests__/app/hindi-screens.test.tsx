// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

const h = vi.hoisted(() => ({ language: "hi" as "hi" | "en" | "hinglish" | "auto" }));
vi.mock("@/features/settings/report-language", async (original) => ({
  ...(await original<typeof import("@/features/settings/report-language")>()),
  readDefaultLanguage: () => h.language,
}));
vi.mock("@/features/case/hooks", () => ({ useCase: () => ({ data: { status: "draft" }, status: "success" }) }));
vi.mock("next/link", () => ({ default: ({ href, children, ...rest }: { href: string; children: React.ReactNode }) => <a href={href} {...rest}>{children}</a> }));

import { en } from "@/i18n/en";
import { hi } from "@/i18n/hi";
import { LocaleBoundary } from "@/i18n/locale-boundary";
import { setLocale, t } from "@/i18n";
import { friendlyAuthError } from "@/lib/auth/credentials";
import { validateFiles } from "@/lib/upload-rules";
import { ResultsGate } from "@/components/case/results-gate";

afterEach(() => {
  cleanup();
  setLocale("en");
  h.language = "hi";
});

function Probe() {
  return <p data-testid="probe">{t("tab.report")}</p>;
}

describe("the app in Hindi", () => {
  it("shows Hindi when the saved language is Hindi, and English otherwise", () => {
    h.language = "hi";
    render(<LocaleBoundary><Probe /></LocaleBoundary>);
    expect(screen.getByTestId("probe").textContent).toBe(hi["tab.report"]);
    cleanup();
    h.language = "en";
    render(<LocaleBoundary><Probe /></LocaleBoundary>);
    expect(screen.getByTestId("probe").textContent).toBe(en["tab.report"]);
    cleanup();
    h.language = "hinglish";
    render(<LocaleBoundary><Probe /></LocaleBoundary>);
    expect(screen.getByTestId("probe").textContent).toBe(en["tab.report"]);
  });

  it("turns errors that the code builds in English into Hindi at the moment they are shown", () => {
    setLocale("hi");
    expect(friendlyAuthError({ code: "invalid_credentials" })).toBe(hi["authmsg.wrong"]);
    expect(friendlyAuthError({ status: 429 })).toBe(hi["authmsg.tooMany"]);
    const file = new File(["x"], "notes.txt", { type: "text/plain" });
    const check = validateFiles([file]);
    expect(check.errors.join(" ")).toMatch(/[ऀ-ॿ]/);
  });

  it("shows the empty and waiting states of a case in Hindi", () => {
    h.language = "hi";
    render(
      <LocaleBoundary>
        <ResultsGate caseId="c1" query={{ status: "success", data: null, error: null, reload: () => undefined }}>{() => null}</ResultsGate>
      </LocaleBoundary>,
    );
    expect(screen.getByText(hi["gate.notStartedTitle"])).toBeTruthy();
  });
});
