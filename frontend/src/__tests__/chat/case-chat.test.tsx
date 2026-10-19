// @vitest-environment jsdom
import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { ChatHistory, ChatMessage } from "@/domain/types";

const mocks = vi.hoisted(() => ({ getCaseChat: vi.fn(), askAboutCase: vi.fn(), getCase: vi.fn() }));
vi.mock("@/lib/api", async () => {
  const actual = await vi.importActual<typeof import("@/lib/api")>("@/lib/api");
  return { ...actual, api: { ...mocks } };
});
vi.mock("next/link", () => ({ default: ({ href, children, ...rest }: { href: string; children: React.ReactNode }) => <a href={href} {...rest}>{children}</a> }));

import { CaseChatSheet } from "@/components/chat/case-chat-sheet";
import { CHAT, questionsLeft, tc } from "@/i18n/chat-text";

const msg = (over: Partial<ChatMessage>): ChatMessage => ({ id: "m1", role: "assistant", kind: "answer", text: "x", createdAt: "2026-10-19T00:00:00Z", language: "en", sources: [], ...over });
const history = (messages: ChatMessage[], remaining = 20): ChatHistory => ({ messages, remaining, limit: 20 });
const theCase = (lang: "en" | "hi" | "hinglish" = "en") => ({ id: "c1", code: "AC-1", ageYears: 30, sex: "F", concern: "c", status: "complete", documentCount: 0, updatedAt: "2026-10-19T00:00:00Z", reportLanguage: lang });

beforeEach(() => {
  Object.values(mocks).forEach((m) => m.mockReset());
  mocks.getCase.mockResolvedValue(theCase());
  mocks.getCaseChat.mockResolvedValue(history([]));
  window.localStorage.clear();
});
afterEach(cleanup);

const open = () => render(<CaseChatSheet caseId="c1" open onOpenChange={vi.fn()} />);

describe("the chat sheet", () => {
  it("says what it is, offers three questions and shows how many are left", async () => {
    open();
    expect(await screen.findByText("Agent Jenny helps you prepare for your doctor. It is not a doctor.")).toBeTruthy();
    expect(screen.getByRole("button", { name: "What are my main findings?" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "What is each medicine in my prescription for?" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "What should I ask my doctor?" })).toBeTruthy();
    await waitFor(() => expect(screen.getByTestId("chat-left").textContent).toBe("20 questions left"));
  });

  it("shows the earlier conversation", async () => {
    mocks.getCaseChat.mockResolvedValue(history([msg({ id: "q", role: "user", kind: "question", text: "How long is my fever?" }), msg({ id: "a", text: "Three days.\n\nFrom your report: Your symptoms" })], 18));
    open();
    expect(await screen.findByText("How long is my fever?")).toBeTruthy();
    expect(screen.getByText(/From your report: Your symptoms/)).toBeTruthy();
    await waitFor(() => expect(screen.getByTestId("chat-left").textContent).toBe("18 questions left"));
  });

  it("asks a suggested question in the case's language and appends the reply", async () => {
    mocks.askAboutCase.mockResolvedValue(history([msg({ id: "q", role: "user", kind: "question", text: "What are my main findings?" }), msg({ id: "a", text: "A fever.\n\nFrom your report: In short" })], 19));
    open();
    await userEvent.click(await screen.findByRole("button", { name: "What are my main findings?" }));
    await waitFor(() => expect(mocks.askAboutCase).toHaveBeenCalledWith("c1", "What are my main findings?", "en"));
    expect(await screen.findByText(/From your report: In short/)).toBeTruthy();
    expect(screen.getByTestId("chat-left").textContent).toBe("19 questions left");
  });

  it("sends a typed question with Enter and clears the box", async () => {
    mocks.askAboutCase.mockResolvedValue(history([msg({ id: "q", role: "user", kind: "question", text: "Is it serious?" }), msg({ id: "a", kind: "not_in_case", text: "Your report does not say. (This is not in your report. Please ask your doctor.)" })], 19));
    open();
    const box = await screen.findByRole("textbox");
    await userEvent.type(box, "Is it serious?{Enter}");
    await waitFor(() => expect(mocks.askAboutCase).toHaveBeenCalledWith("c1", "Is it serious?", "en"));
    await waitFor(() => expect((box as HTMLTextAreaElement).value).toBe(""));
  });

  it("shows the urgent message as an alert", async () => {
    mocks.askAboutCase.mockResolvedValue(history([msg({ id: "q", role: "user", kind: "question", text: "I have chest pain" }), msg({ id: "u", kind: "urgent", text: "This may be an emergency. Please get urgent medical help now: call 112." })]));
    open();
    await userEvent.type(await screen.findByRole("textbox"), "I have chest pain{Enter}");
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toContain("call 112");
  });

  it("never shows an error: a failed question gives one calm sentence and keeps the text", async () => {
    mocks.askAboutCase.mockRejectedValue(new Error("TypeError: Failed to fetch 500 gateway_timeout"));
    open();
    const box = (await screen.findByRole("textbox")) as HTMLTextAreaElement;
    await userEvent.type(box, "How long is my fever?{Enter}");
    const note = await screen.findByText("Please try again in a moment.");
    expect(note.textContent).not.toMatch(/error|fetch|500|timeout|gateway/i);
    expect(box.value).toBe("How long is my fever?");
  });

  it("falls back to the keyword matcher: it points to the right part of the report when it can", async () => {
    mocks.askAboutCase.mockRejectedValue(new Error("offline"));
    open();
    await userEvent.type(await screen.findByRole("textbox"), "What should I ask my doctor? Any questions?{Enter}");
    const link = await screen.findByRole("link", { name: "Questions for your doctor" });
    expect(link.getAttribute("href")).toBe("/cases/c1/questions");
  });

  it("says plainly when no questions are left", async () => {
    mocks.getCaseChat.mockResolvedValue(history([], 0));
    open();
    await waitFor(() => expect(screen.getByTestId("chat-left").textContent).toBe("No questions left for this case"));
  });

  it("speaks the case's language: Hindi and Hinglish frames", async () => {
    mocks.getCase.mockResolvedValue(theCase("hi"));
    const { unmount } = open();
    expect(await screen.findByText("Agent Jenny आपको डॉक्टर से मिलने की तैयारी में मदद करता है। यह डॉक्टर नहीं है।")).toBeTruthy();
    unmount();
    mocks.getCase.mockResolvedValue(theCase("hinglish"));
    open();
    expect(await screen.findByText("Agent Jenny aapko doctor se milne ki taiyaari mein madad karta hai. Yeh doctor nahin hai.")).toBeTruthy();
  });

  it("shows the general background an answer used", async () => {
    mocks.getCaseChat.mockResolvedValue(history([msg({ id: "a", sources: [{ id: "kb.inf-dengue", title: "Dengue (draft)" }] })]));
    open();
    const bubble = await screen.findByText(/General background \(draft\): Dengue \(draft\)/);
    expect(within(bubble.parentElement as HTMLElement)).toBeTruthy();
  });
});

describe("the chat words", () => {
  it("every string has Hindi and Hinglish text with the same placeholders, and the counter reads right", () => {
    for (const [key, entry] of Object.entries(CHAT)) {
      const names = entry.en.match(/\{\w+\}/g) ?? [];
      for (const lang of ["hi", "hinglish"] as const) {
        expect(entry[lang].length, `${key} ${lang}`).toBeGreaterThan(0);
        for (const n of names) expect(entry[lang], `${key} ${lang}`).toContain(n);
      }
    }
    expect(questionsLeft(0, "en")).toBe("No questions left for this case");
    expect(questionsLeft(1, "hinglish")).toBe("1 sawaal baaki");
    expect(questionsLeft(7, "hi")).toBe("7 सवाल बाकी");
    expect(tc("chat.nope", {}, "hi")).toBe("chat.nope");
  });

  it("no string uses a technical word", () => {
    for (const entry of Object.values(CHAT)) for (const text of Object.values(entry)) expect(text).not.toMatch(/\b(error|exception|timeout|server|json|api|token)\b/i);
  });
});
