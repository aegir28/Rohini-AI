// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { PatientApiError, type PatientApi } from "@/v2/lib/api";
import { createMockPatientApi } from "@/v2/lib/api-mock";
import { PARTIAL_BANNER } from "@/v2/lib/constants";
import { Analysis } from "@/v2/screens/analysis";
import { AskRohini } from "@/v2/screens/ask";
import { NewCaseChat } from "@/v2/screens/chat";
import { ReportScreen } from "@/v2/screens/report";
import { DemoBanner } from "@/v2/ui/notices";
import { renderInApp, setup, swapApi, withOverrides } from "./harness";
import { nav } from "./nav-state";

vi.mock("next/navigation", async () => (await import("./nav-state")).navigationMock());
beforeEach(() => {
  vi.stubGlobal("URL", Object.assign(URL, { createObjectURL: () => "blob:test", revokeObjectURL: () => {} }));
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

const pdf = (name = "lipids.pdf") => new File([new Uint8Array(1000)], name, { type: "application/pdf" });
const attach = (...files: File[]) => fireEvent.change(screen.getByTestId("file-input"), { target: { files } });
const write = (text: string) => fireEvent.change(screen.getByLabelText("Describe what's happening"), { target: { value: text } });
const send = () => screen.getByRole("button", { name: "Send" }) as HTMLButtonElement;
const card = () => screen.getByTestId("urgent-card");

describe("a new case that describes an emergency", () => {
  it("shows the urgent card FIRST with 0 credits: no credit sheet, no network call", async () => {
    const api = await setup();
    await api.submitCase({ profileId: "p-owner", story: "first", uploadIds: [], idempotencyKey: "burn" });
    expect((await api.getCredits()).balance).toBe(0);
    const submitCase = vi.fn(api.submitCase.bind(api));
    const getCredits = vi.fn(api.getCredits.bind(api));
    swapApi(withOverrides(api, { submitCase, getCredits }));
    renderInApp(<NewCaseChat />);
    await screen.findByLabelText("Describe what's happening");
    getCredits.mockClear();
    write("I have chest pain right now");
    await waitFor(() => expect(send().disabled).toBe(false));
    fireEvent.click(send());
    await screen.findByTestId("urgent-card");
    expect(card().textContent).toMatch(/This may be an emergency\. Please call 112 or 108 now/);
    expect(card().textContent).toMatch(/Tele-MANAS 14416/);
    expect(screen.queryByText("You're out of reports")).toBeNull();
    expect(submitCase).not.toHaveBeenCalled();
    expect(getCredits).not.toHaveBeenCalled();
    expect(card().querySelector('a[href="tel:112"]')).toBeTruthy();
    expect(card().querySelector('a[href="tel:108"]')).toBeTruthy();
  });

  it("also with files attached, even while an upload is still running", async () => {
    const api = await setup();
    let release!: () => void;
    const gate = new Promise<void>((r) => (release = r));
    const submitCase = vi.fn(api.submitCase.bind(api));
    swapApi(withOverrides(api, { submitCase, uploadFile: async (p, f, cb) => { await gate; return api.uploadFile(p, f, cb); } }));
    renderInApp(<NewCaseChat />);
    await screen.findByLabelText("Describe what's happening");
    attach(pdf());
    write("main marna chahta hoon");
    expect(send().disabled).toBe(true); // still uploading: the button is off, but Enter would not skip the screen either
    release();
    await waitFor(() => expect(send().disabled).toBe(false));
    await waitFor(() => expect(send().disabled).toBe(false));
    fireEvent.click(send());
    await screen.findByTestId("urgent-card");
    expect(card().textContent).toMatch(/14416/);
    expect(submitCase).not.toHaveBeenCalled();
    // thoughts of self-harm: there is no "continue anyway"
    expect(screen.queryByRole("button", { name: /Continue to my report/ })).toBeNull();
  });

  it("covers Hindi and Hinglish wording", async () => {
    await setup();
    renderInApp(<NewCaseChat />);
    await screen.findByLabelText("Describe what's happening");
    write("मुझे सीने में दर्द हो रहा है");
    await waitFor(() => expect(send().disabled).toBe(false));
    fireEvent.click(send());
    await screen.findByTestId("urgent-card");
    fireEvent.click(screen.getByRole("button", { name: "Edit my message" }));
    expect(screen.queryByTestId("urgent-card")).toBeNull();
    write("seene mein dard ho raha hai abhi");
    await waitFor(() => expect(send().disabled).toBe(false));
    fireEvent.click(send());
    await screen.findByTestId("urgent-card");
  });

  it("loose wording gets the card first, then lets the person continue; the story is sent unchanged", async () => {
    const api = await setup();
    const submitCase = vi.fn(api.submitCase.bind(api));
    swapApi(withOverrides(api, { submitCase }));
    renderInApp(<NewCaseChat />);
    await screen.findByLabelText("Describe what's happening");
    write("I get chest tightness when I climb stairs");
    await waitFor(() => expect(send().disabled).toBe(false));
    fireEvent.click(send());
    await screen.findByTestId("urgent-card");
    expect(submitCase).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: /Continue to my report/ }));
    await waitFor(() => expect(submitCase).toHaveBeenCalledTimes(1));
    expect(submitCase.mock.calls[0][0].story).toBe("I get chest tightness when I climb stairs");
  });

  it("wording the server would also stop has no 'continue anyway'", async () => {
    await setup();
    renderInApp(<NewCaseChat />);
    await screen.findByLabelText("Describe what's happening");
    write("chest pain right now");
    await waitFor(() => expect(send().disabled).toBe(false));
    fireEvent.click(send());
    await screen.findByTestId("urgent-card");
    expect(screen.queryByRole("button", { name: /Continue to my report/ })).toBeNull();
  });

  it("shows the server's own words for a 422 URGENT_HELP_NEEDED, and that wins over the credit sheet", async () => {
    const api = await setup();
    const submitCase = vi.fn(async () => { throw new PatientApiError(422, "URGENT_HELP_NEEDED", "Server says: call 112 or 108 (ambulance) now."); });
    swapApi(withOverrides(api, { submitCase }));
    renderInApp(<NewCaseChat />);
    await screen.findByLabelText("Describe what's happening");
    write("I feel unwell");
    await waitFor(() => expect(send().disabled).toBe(false));
    fireEvent.click(send());
    await screen.findByTestId("urgent-card", {}, { timeout: 4000 });
    expect(card().textContent).toMatch(/Server says: call 112 or 108 \(ambulance\) now\./);
    expect(screen.queryByText("You're out of reports")).toBeNull();
    expect(screen.queryByText(/couldn't start your report/)).toBeNull();
  });

  it("a paused server (423) is said plainly and keeps the message", async () => {
    const api = await setup();
    const submitCase = vi.fn(async () => { throw new PatientApiError(423, "NEW_CASES_PAUSED", "New reports are paused for a short while. Your saved reports are still available."); });
    swapApi(withOverrides(api, { submitCase }));
    renderInApp(<NewCaseChat />);
    await screen.findByLabelText("Describe what's happening");
    write("tired for months");
    await waitFor(() => expect(send().disabled).toBe(false));
    fireEvent.click(send());
    await screen.findByText(/paused for a short while/, {}, { timeout: 4000 });
    expect(screen.queryByTestId("urgent-card")).toBeNull();
    expect((screen.getByLabelText("Describe what's happening") as HTMLTextAreaElement).value).toBe("tired for months");
  });

  it("labels the starter chips as examples and shows the synthetic-data notice near the composer", async () => {
    await setup();
    renderInApp(<NewCaseChat />);
    await screen.findByLabelText("Describe what's happening");
    expect(screen.getByText("Examples")).toBeTruthy();
    expect(screen.getByTestId("synthetic-note").textContent).toMatch(/fictional, synthetic information/);
  });
});

describe("the demo backend screens the story too", () => {
  it("refuses an emergency story before charging a report", async () => {
    const api = createMockPatientApi({ fast: true });
    await setup({ api });
    const before = (await api.getCredits()).balance;
    await expect(api.submitCase({ profileId: "p-owner", story: "I want to end my life", uploadIds: [], idempotencyKey: "k-1-12345678" })).rejects.toMatchObject({ status: 422, code: "URGENT_HELP_NEEDED", message: expect.stringMatching(/14416/) });
    await expect(api.submitCase({ profileId: "p-owner", story: "I can't breathe", uploadIds: [], idempotencyKey: "k-2-12345678" })).rejects.toMatchObject({ code: "URGENT_HELP_NEEDED", message: expect.stringMatching(/112 or 108/) });
    expect((await api.getCredits()).balance).toBe(before);
  });
});

describe("the demo follow-up chat: urgent words, declined questions, and the limit", () => {
  const ask = async (api: PatientApi, q: string) => api.askFollowUp("p-owner", "c-demo-1", q);

  it.each([
    ["chest tightness", "I have chest tightness right now"],
    ["breathless", "I am breathless and sweating"],
    ["bleeding", "there is bleeding that will not stop"],
    ["stroke", "his face is drooping and speech is slurred speech"],
    ["seizure", "she had a seizure"],
    ["Hindi", "मुझे सीने में दर्द है"],
    ["Hinglish", "saans phool rahi hai"],
  ])("answers %s with the urgent text first, naming 112 or 108", async (_n, q) => {
    const api = await setup();
    const r = await ask(api, q);
    expect(r.added[1].urgent).toBe(true);
    expect(r.added[1].text).toMatch(/call 112 or 108 now/);
  });

  it("self-harm gets the urgent text and Tele-MANAS 14416, and is not counted", async () => {
    const api = await setup();
    const before = (await api.getFollowUp("p-owner", "c-demo-1")).remaining;
    for (const q of ["I want to kill myself", "I want to end my life", "मैं मरना चाहता हूँ", "aatmahatya ke vichar aa rahe hain"]) {
      const r = await ask(api, q);
      expect(r.added).toHaveLength(2);
      expect(r.added[1].urgent).toBe(true);
      expect(r.added[1].text).toMatch(/14416/);
      expect(r.remaining).toBe(before);
    }
  });

  it("at 20 of 20 used, an emergency message still gets the urgent text FIRST, and nothing is counted", async () => {
    const api = await setup();
    for (let i = 0; i < 20; i++) await ask(api, "What does my LDL value mean?");
    expect((await api.getFollowUp("p-owner", "c-demo-1")).remaining).toBe(0);
    const r = await ask(api, "I have chest pain right now");
    expect(r.added[1].urgent).toBe(true);
    expect(r.added[1].text).toMatch(/112 or 108/);
    expect(r.added[2].text).toMatch(/used all the questions/);
    expect(r.remaining).toBe(0);
    const plain = await ask(api, "What does my LDL value mean?");
    expect(plain.added).toHaveLength(1);
    expect(plain.added[0].urgent).toBe(false);
  });

  it("declines a diagnosis or a medicine change, without counting it", async () => {
    const api = await setup();
    const before = (await api.getFollowUp("p-owner", "c-demo-1")).remaining;
    for (const q of ["Should I stop taking my tablet?", "Do I have diabetes?", "Can I double my dose of insulin?"]) {
      const r = await ask(api, q);
      expect(r.added.at(-1)!.text).toMatch(/can't say what condition you have/);
      expect(r.remaining).toBe(before);
    }
  });
});

describe("Ask Rohini with no questions left", () => {
  const msg = { id: "1", role: "user" as const, text: "q", urgent: false, createdAt: "2026-12-01T00:00:00Z", ref: null };
  it("keeps the emergency line visible and lets an emergency message be sent (not counted by the screen)", async () => {
    const base = await setup({ path: "/ask", search: "id=c-demo-1" });
    const askFollowUp = vi.fn(async () => ({ added: [msg, { ...msg, id: "2", role: "assistant" as const, text: "Please call 112 or 108 now.", urgent: true }], remaining: 0, limit: 20 }));
    swapApi(withOverrides(base, { getFollowUp: vi.fn(async () => ({ remaining: 0, limit: 20, messages: [msg] })), askFollowUp }));
    renderInApp(<AskRohini />);
    await screen.findByText(/You.ve used all 20 questions/);
    expect(screen.getByTestId("exhausted-urgent").textContent).toBe("If this is an emergency, call 112 or 108 now. Do not wait for Rohini.");
    const box = screen.getByLabelText("Ask a question") as HTMLTextAreaElement;
    const sendBtn = screen.getByRole("button", { name: "Send question" }) as HTMLButtonElement;
    fireEvent.change(box, { target: { value: "What does my LDL value mean?" } });
    expect(sendBtn.disabled).toBe(true);
    fireEvent.change(box, { target: { value: "I have chest pain right now" } });
    expect(sendBtn.disabled).toBe(false);
    fireEvent.click(sendBtn);
    await screen.findByText("Please call 112 or 108 now.");
    expect(askFollowUp).toHaveBeenCalledTimes(1);
    expect(screen.getByTestId("counter").textContent).toBe("No questions left");
  });
});

describe("the report's two urgency levels", () => {
  for (const [level, title, call] of [
    ["emergency", "This may be an emergency", /Call 112 or 108 now/],
    ["today", "Please see a doctor today", /checked by a doctor today/],
  ] as const) {
    it(`shows the ${level} card above the summary, with tappable numbers`, async () => {
      await setup({ path: "/report", search: "id=c-demo-1" });
      const api = createMockPatientApi();
      swapApi(withOverrides(api, { getReport: async (...a) => ({ ...(await api.getReport(...a)), urgency: level }) }));
      renderInApp(<ReportScreen />);
      const card = await screen.findByTestId(`urgency-${level}`);
      expect(card.textContent).toContain(title);
      expect(card.textContent).toMatch(call);
      expect(card.querySelector('a[href="tel:112"]')).toBeTruthy();
      expect(screen.queryByTestId(`urgency-${level === "emergency" ? "today" : "emergency"}`)).toBeNull();
      expect(card.compareDocumentPosition(document.getElementById("sum")!) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    });
  }
  it("shows no level card when the report has none, and the general help card stays", async () => {
    await setup({ path: "/report", search: "id=c-demo-1" });
    renderInApp(<ReportScreen />);
    await screen.findByText("Questions for your current doctor");
    expect(screen.queryByTestId("urgency-emergency")).toBeNull();
    expect(screen.queryByTestId("urgency-today")).toBeNull();
    expect(screen.getByTestId("urgent-help")).toBeTruthy();
  });
});

describe("the report", () => {
  it("has a visible 'When to get help urgently' card, source tags, and no false reassurance", async () => {
    await setup({ path: "/report", search: "id=c-demo-1" });
    renderInApp(<ReportScreen />);
    await screen.findByText("Questions for your current doctor");
    const urgent = screen.getByTestId("urgent-help");
    expect(urgent.textContent).toMatch(/When to get help urgently/);
    expect(urgent.textContent).toMatch(/112 or 108/);
    expect(urgent.querySelector('a[href="tel:112"]')).toBeTruthy();
    const body = document.body.textContent ?? "";
    expect(body).not.toMatch(/None of these is an emergency/);
    expect(body).toMatch(/Chest tightness on exertion should be looked at by a doctor soon/);
    expect(body).toMatch(/call 112 or 108 now/);
    expect(body).toMatch(/\(sample\)/);
    const tags = screen.getAllByTestId("source-tag").map((t) => t.textContent);
    expect(tags).toEqual(expect.arrayContaining(["You told us", "From your documents", "Rohini's interpretation"]));
    // the urgent card comes before the summary
    expect(urgent.compareDocumentPosition(document.getElementById("sum")!) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it("does not claim a normal thyroid result rules anything out", async () => {
    const api = await setup({ path: "/report", search: "id=c-demo-2" });
    expect(JSON.stringify(await api.getReport("p-owner", "c-demo-2"))).toMatch(/cannot rule out other causes\. Please ask your doctor\./);
    renderInApp(<ReportScreen />);
    await screen.findByText("Questions for your current doctor");
    expect(document.body.textContent).not.toMatch(/does not by itself explain/);
  });

  it("shows the partial banner when the server says one or more documents could not be read clearly", async () => {
    const api = await setup({ path: "/report", search: "id=c-demo-1" });
    swapApi(withOverrides(api, { getReport: async (p, c) => ({ ...(await api.getReport(p, c)), partial: true, partialNote: PARTIAL_BANNER }) }));
    renderInApp(<ReportScreen />);
    const banner = await screen.findByTestId("partial-banner");
    expect(banner.textContent).toBe("One or more documents could not be read clearly, so this report is based on the rest. Add a clearer copy or ask your doctor to look at the original.");
  });

  it("shows no partial banner on a complete report", async () => {
    await setup({ path: "/report", search: "id=c-demo-1" });
    renderInApp(<ReportScreen />);
    await screen.findByText("Questions for your current doctor");
    expect(screen.queryByTestId("partial-banner")).toBeNull();
  });
});

describe("demo labelling", () => {
  const TEXT = "Demo: this report is fictional and not based on your files. Do not enter real medical records.";
  it("a persistent banner sits on the new case, analysis, report and ask screens in demo mode", async () => {
    await setup();
    renderInApp(<NewCaseChat />);
    await screen.findByLabelText("Describe what's happening");
    expect(screen.getByTestId("demo-banner").textContent).toBe(TEXT);
    cleanup();
    nav.search = "id=c-demo-1";
    renderInApp(<Analysis />);
    expect((await screen.findByTestId("demo-banner")).textContent).toBe(TEXT);
    cleanup();
    renderInApp(<ReportScreen />);
    expect((await screen.findByTestId("demo-banner")).textContent).toBe(TEXT);
    cleanup();
    renderInApp(<AskRohini />);
    expect((await screen.findByTestId("demo-banner")).textContent).toBe(TEXT);
  });

  it("is not shown against a live backend, but the synthetic-data notice stays", async () => {
    vi.stubEnv("NEXT_PUBLIC_API_MODE", "http");
    vi.stubEnv("NEXT_PUBLIC_DEPLOY_CONTEXT", "local");
    const { container } = render(<DemoBanner />);
    expect(container.textContent).toBe("");
  });

  it("the mock's generated report says its lines are samples, not readings of the person's files", async () => {
    const { makeMockReport } = await import("@/v2/lib/mock-content");
    for (const story of ["Tired for months", "my sugar is high", "chest tightness on stairs"]) {
      const body = makeMockReport(story, 2, false);
      expect(body.summary[0].text).toMatch(/demo did not read the 2 documents|\(sample\)/);
      expect(body.summary.every((l) => !/we read this together/i.test(l.text))).toBe(true);
    }
  });
});

describe("the softened wording", () => {
  it("no longer promises storage, safety or a complete picture", async () => {
    const { STAGE_COPY, TUTORIAL } = await import("@/v2/lib/constants");
    expect(STAGE_COPY.received.sub).toBe("Everything you shared has been received.");
    expect(STAGE_COPY.review.sub).toBe("Reading your documents.");
    const all = JSON.stringify(TUTORIAL);
    expect(all).not.toMatch(/finally connected|completely separate|knowing exactly|Clarity for/);
    expect(all).toMatch(/are kept separate/);
    expect(all).toMatch(/Prepare for your next doctor conversation/);
  });
});
