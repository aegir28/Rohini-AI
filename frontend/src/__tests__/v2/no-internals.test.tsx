// @vitest-environment jsdom
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { STAGE_CODES } from "@/v2/lib/constants";
import type { ProgressFeed } from "@/v2/lib/schemas";
import { Analysis } from "@/v2/screens/analysis";
import { AskRohini } from "@/v2/screens/ask";
import { NewCaseChat } from "@/v2/screens/chat";
import { CreditHistory, Credits } from "@/v2/screens/credits";
import { Consent, Tutorial, Welcome } from "@/v2/screens/onboarding";
import { FamilySettings, ProfilePicker } from "@/v2/screens/profiles";
import { ReportScreen, ReportsList } from "@/v2/screens/report";
import { Account, ConsentHistory, DeleteAccount, ExportData, Help, Language, NotifPrefs, Privacy, Settings } from "@/v2/screens/settings";
import { AppShell } from "@/v2/ui/shell";
import { Providers } from "@/v2/ui/providers";
import { renderInApp, setup, swapApi, withOverrides } from "./harness";
import { nav } from "./nav-state";

vi.mock("next/navigation", async () => (await import("./nav-state")).navigationMock());
afterEach(cleanup);

/**
 * Patients must never see how the work is done: no specialist or agent names or counts, no "perspectives", "differences"
 * or run-stage views, and no model or provider names. This checks every patient screen as it renders (text and
 * accessible names), the data the report and follow-up endpoints return, and the source of all patient code.
 */
export const FORBIDDEN =
  /specialist|\bagents?\b|multi-?agent|perspective|\bdifferences?\b|run[ -]stages?|cross-?review|\bdebate|\bswarm|\borchestrat|gemini|claude|\bgpt|openai|anthropic|vertex|\bllm\b|\bmodels?\b|\bprovider|cardiolog|nephrolog|neurolog|endocrinolog|\bpass[ -][ab]\b|challenger/i;

/** In code the word "Provider" is React's (context providers); a vendor name or "model" would still be caught. */
const FORBIDDEN_IN_CODE = new RegExp(FORBIDDEN.source.replace("|\\bprovider", ""), "i");

const pageText = () => {
  const names = [...document.querySelectorAll("[aria-label],[alt],[title],[placeholder]")].map((e) => ["aria-label", "alt", "title", "placeholder"].map((a) => e.getAttribute(a) ?? "").join(" "));
  return `${document.body.textContent}\n${names.join("\n")}`;
};
const expectClean = (where: string) => expect(pageText().match(FORBIDDEN)?.[0] ?? null, where).toBeNull();

const feed = (upTo: number, over: Partial<ProgressFeed> = {}): ProgressFeed => ({
  caseId: "c1", state: "running", notice: null, percent: null, failureMessage: null, events: STAGE_CODES.slice(0, upTo + 1).map((stage, i) => ({ seq: i + 1, stage, at: new Date().toISOString() })), ...over,
});

describe("sanity: the filter catches what it should", () => {
  it.each(["the cardiology specialist", "2 agents", "three perspectives", "model: gemini", "Claude said", "run stage 3", "differences between runs"])("%s", (t) => {
    expect(FORBIDDEN.test(t)).toBe(true);
  });
  it.each(["Reviewing the medical information", "Connecting the important findings", "Questions for your current doctor", "Summary"])("lets “%s” through", (t) => {
    expect(FORBIDDEN.test(t)).toBe(false);
  });
});

describe("rendered patient screens", () => {
  it("sign-in, consent and the four tutorial screens", async () => {
    localStorage.clear();
    render(<Providers><Welcome /></Providers>);
    await screen.findByRole("button", { name: /Continue with Google/ });
    fireEvent.click(screen.getByRole("button", { name: /Continue with Google/ }));
    await screen.findByRole("dialog");
    expectClean("welcome");
    cleanup();
    await setup();
    localStorage.removeItem("rhmock.v2");
    render(<Providers><Consent /></Providers>);
    await screen.findByText("Before we begin");
    expectClean("consent");
    cleanup();
    render(<Providers><Tutorial /></Providers>);
    for (let i = 0; i < 4; i++) {
      await screen.findByText(new RegExp(`${i + 1} of 4`));
      expectClean(`tutorial ${i + 1}`);
      if (i < 3) { fireEvent.click(screen.getByRole("button", { name: /^Next/ })); await new Promise((r) => setTimeout(r, 450)); }
    }
  });

  it("profile picker, chat (with the attach sheet), reports, credits and the menu", async () => {
    const api = await setup();
    await api.createProfile({ name: "Kabir Verma", age: 9, sex: "Male" });
    renderInApp(<ProfilePicker />);
    await screen.findByText("Who's using Rohini?");
    expectClean("profiles");
    cleanup();
    renderInApp(<NewCaseChat />);
    fireEvent.click(await screen.findByRole("button", { name: "Attach documents or photos" }));
    await screen.findByRole("dialog");
    expectClean("chat + attach sheet");
    cleanup();
    renderInApp(<ReportsList />);
    await screen.findByText(/Reports for/);
    await screen.findByText(/Chest tightness/);
    expectClean("reports");
    cleanup();
    renderInApp(<><Credits /></>);
    await screen.findByText("Reports available");
    expectClean("credits");
    cleanup();
    renderInApp(<CreditHistory />);
    await screen.findByText("Credit history");
    expectClean("credit history");
    cleanup();
    renderInApp(<AppShell><div /></AppShell>);
    fireEvent.click(await screen.findByRole("button", { name: "Menu" }));
    await screen.findByText(/Past reports/);
    expectClean("menu");
  });

  it("every analysis state", async () => {
    const base = await setup({ path: "/analysis", search: "id=c1" });
    for (const [label, f] of [["stage 0", feed(0)], ["stage 3", feed(3)], ["partial warning", feed(2, { notice: "partial" })], ["failed", feed(2, { state: "failed" })], ["done", feed(5, { state: "complete" })]] as const) {
      swapApi(withOverrides(base, { getProgress: async () => f }));
      renderInApp(<Analysis />);
      await waitFor(() => expect(document.querySelectorAll("li.stage").length).toBeGreaterThan(0));
      expectClean(`analysis ${label}`);
      cleanup();
    }
  });

  it("the report, the questions chat, and every settings screen", async () => {
    const api = await setup({ path: "/report", search: "id=c-demo-1" });
    renderInApp(<ReportScreen />);
    await screen.findByText("Questions for your current doctor");
    screen.getByText("Questions for a second-opinion doctor");
    screen.getByText("Summary");
    expectClean("report");
    // the report is only a summary and two lists of questions (plus the Ask entry and the disclaimer)
    expect([...document.querySelectorAll("h2")].map((h) => h.textContent)).toEqual(["When to get help urgently", "Questions for your current doctor", "Questions for a second-opinion doctor"]);
    cleanup();
    await api.askFollowUp("p-owner", "c-demo-1", "What does my LDL value mean?");
    nav.search = "id=c-demo-1";
    renderInApp(<AskRohini />);
    await screen.findByText(/Refers to/);
    expectClean("ask");
    cleanup();
    for (const [name, C] of [["settings", Settings], ["account", Account], ["privacy", Privacy], ["consent history", ConsentHistory], ["export", ExportData], ["delete", DeleteAccount], ["notifications", NotifPrefs], ["language", Language], ["help", Help], ["family", FamilySettings]] as const) {
      renderInApp(<C />);
      await waitFor(() => expect(document.body.textContent!.length).toBeGreaterThan(40));
      expectClean(name);
      cleanup();
    }
  });
});

describe("what the API hands the screens", () => {
  it("the report and follow-up answers carry none of it", async () => {
    const api = await setup();
    const report = await api.getReport("p-owner", "c-demo-1");
    expect(JSON.stringify(report).match(FORBIDDEN)?.[0] ?? null).toBeNull();
    for (const q of ["What does my LDL value mean?", "chest pain right now", "explain simply", "which doctor and which model are you?"]) {
      const r = await api.askFollowUp("p-owner", "c-demo-1", q);
      expect(JSON.stringify(r.added.filter((m) => m.role === "assistant")).match(FORBIDDEN)?.[0] ?? null, q).toBeNull();
    }
    const stages = (await api.getProgress("p-owner", "c-demo-1")).events.map((e) => e.stage);
    expect(stages.every((s) => (STAGE_CODES as readonly string[]).includes(s))).toBe(true);
  });
});

describe("the source of the patient app", () => {
  const SRC = join(__dirname, "..", "..");
  const walk = (dir: string, out: string[] = []): string[] => {
    for (const n of readdirSync(dir)) {
      const p = join(dir, n);
      if (statSync(p).isDirectory()) walk(p, out);
      else if (/\.(ts|tsx|css)$/.test(n)) out.push(p);
    }
    return out;
  };
  const files = [...walk(join(SRC, "v2")), ...walk(join(SRC, "app", "(rh)"))];

  it("has patient code to scan", () => expect(files.length).toBeGreaterThan(30));

  it("names no internal part, specialist, agent or model/provider anywhere", () => {
    for (const f of files) {
      // comments may explain the rule; only code and strings count
      const code = readFileSync(f, "utf8").split("\n").filter((l) => !/^\s*(\/\/|\/\*|\*)/.test(l)).map((l) => l.replace(/\/\*.*?\*\//g, "")).join("\n");
      expect(code.match(FORBIDDEN_IN_CODE)?.[0] ?? null, f).toBeNull();
    }
  });

  it("imports nothing from the internal analysis code (the long-standing API client, domain schemas or mock scenarios)", () => {
    for (const f of files) {
      const text = readFileSync(f, "utf8");
      expect(text, f).not.toMatch(/from "@\/(domain|mocks)\b|from "@\/lib\/api["/]|from "@\/lib\/api\/(http\/index|index)|from "@\/i18n/);
    }
  });
});
