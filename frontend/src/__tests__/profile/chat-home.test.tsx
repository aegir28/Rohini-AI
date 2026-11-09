// @vitest-environment jsdom
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { PeopleList, Person } from "@/domain/types";

const m = vi.hoisted(() => ({
  listPeople: vi.fn(),
  updatePerson: vi.fn(),
  safetyCheck: vi.fn(),
  createCase: vi.fn(),
  uploadDocument: vi.fn(),
  startAnalysis: vi.fn(),
  push: vi.fn(),
}));
vi.mock("@/lib/api", async () => {
  const actual = await vi.importActual<typeof import("@/lib/api")>("@/lib/api");
  return { ...actual, api: { listPeople: m.listPeople, updatePerson: m.updatePerson, safetyCheck: m.safetyCheck, createCase: m.createCase, uploadDocument: m.uploadDocument, startAnalysis: m.startAnalysis, addPerson: vi.fn() } };
});
vi.mock("next/navigation", () => ({ useRouter: () => ({ push: m.push }) }));
vi.mock("@/features/auth/auth-context", () => ({ useAuth: () => ({ user: { email: "me@example.test", displayName: "Akshat Gupta", consentedAt: "2026-10-01T00:00:00Z" } }) }));

import { ChatHome } from "@/components/chat/chat-home";

const me: Person = { id: "p-me", displayName: "Me", relation: "self", isSelf: true, createdAt: "2026-10-01T00:00:00Z", ageYears: 32, sex: "M" };
const papa: Person = { id: "p-papa", displayName: "Papa", relation: "parent", isSelf: false, createdAt: "2026-10-02T00:00:00Z", ageYears: 71, sex: "M" };
const list = (people: Person[]): PeopleList => ({ people, maxOthers: 4, slotsLeft: 3 });

beforeEach(() => {
  Element.prototype.scrollIntoView = vi.fn();
  Object.values(m).forEach((f) => f.mockReset());
  m.listPeople.mockResolvedValue(list([me, papa]));
  m.safetyCheck.mockResolvedValue({ redFlag: false });
  m.createCase.mockResolvedValue({ id: "case-1" });
  m.startAnalysis.mockResolvedValue({ runId: "run-1" });
  window.localStorage.clear();
});
afterEach(cleanup);

describe("the start screen", () => {
  it("shows no 'who is this for' section, no details line and no age or sex form to someone with only themselves", async () => {
    m.listPeople.mockResolvedValue(list([me]));
    render(<ChatHome />);
    await screen.findByRole("textbox");
    expect(screen.queryByText("Who is this for?")).toBeNull();
    expect(screen.queryByTestId("person-summary")).toBeNull();
    expect(screen.queryByLabelText("Age")).toBeNull();
    expect(screen.queryByLabelText("Months")).toBeNull();
    expect(screen.queryByLabelText("Age group")).toBeNull();
    expect(screen.queryByRole("radiogroup", { name: "Sex" })).toBeNull();
    expect(screen.queryByTestId("beta-notice")).toBeNull();
  });

  it("asks who it is for only when the account has family members, in a sheet, and never shows a details line", async () => {
    render(<ChatHome />);
    // Closed: just the "For: Me" pill above the box.
    await userEvent.click(await screen.findByRole("button", { name: /For: Me/ }));
    expect(await screen.findByRole("radio", { name: "Me" })).toBeTruthy();
    expect(screen.getByRole("radio", { name: "Papa" })).toBeTruthy();
    expect(screen.queryByTestId("person-summary")).toBeNull();
  });

  it("greets by first name and time of day, and asks one question", async () => {
    vi.useFakeTimers({ toFake: ["Date"] });
    vi.setSystemTime(new Date(2026, 9, 28, 19, 30));
    try {
      render(<ChatHome />);
      expect((await screen.findByTestId("greeting")).textContent).toBe("Good evening, Akshat");
      expect(screen.getByText("What would you like to understand today?")).toBeTruthy();
    } finally {
      vi.useRealTimers();
    }
  });

  it("fills the box from a suggestion and never sends by itself", async () => {
    m.listPeople.mockResolvedValue(list([me]));
    render(<ChatHome />);
    await userEvent.click(await screen.findByRole("button", { name: "Explain my blood report" }));
    expect((screen.getByRole("textbox") as HTMLTextAreaElement).value).toBe("Please explain my blood report in simple words.");
    expect(m.safetyCheck).not.toHaveBeenCalled();
    expect(m.createCase).not.toHaveBeenCalled();
  });

  it("starts a case for just the owner from their saved age and sex", async () => {
    m.listPeople.mockResolvedValue(list([me]));
    render(<ChatHome />);
    await userEvent.type(await screen.findByRole("textbox"), "My doctor suggested a knee replacement.");
    await userEvent.click(screen.getByRole("button", { name: /send/i }));
    await waitFor(() => expect(m.createCase).toHaveBeenCalled());
    expect(m.createCase.mock.calls[0]![0]).toMatchObject({ personId: "p-me", ageYears: 32, sex: "M" });
  });

  it("starts the case from the selected person's saved age and sex, never from anything typed", async () => {
    render(<ChatHome />);
    await userEvent.click(await screen.findByRole("button", { name: /For: Me/ }));
    await userEvent.click(await screen.findByRole("radio", { name: "Papa" }));
    await userEvent.type(screen.getByRole("textbox"), "My doctor suggested a knee replacement.");
    await userEvent.click(screen.getByRole("button", { name: /send/i }));
    await waitFor(() => expect(m.createCase).toHaveBeenCalled());
    expect(m.createCase.mock.calls[0]![0]).toMatchObject({ personId: "p-papa", ageYears: 71, sex: "M" });
    expect(m.createCase.mock.calls[0]![0]).not.toHaveProperty("ageGroup");
    await waitFor(() => expect(m.push).toHaveBeenCalledWith("/cases/case-1"));
  });

  it("asks for the missing details instead of sending, when a person has none", async () => {
    m.listPeople.mockResolvedValue(list([{ ...me, ageYears: undefined, sex: undefined }]));
    render(<ChatHome />);
    await userEvent.type(await screen.findByRole("textbox"), "My doctor suggested a knee replacement.");
    await userEvent.click(screen.getByRole("button", { name: /send/i }));
    expect(await screen.findByTestId("edit-person-sheet")).toBeTruthy();
    expect(m.safetyCheck).not.toHaveBeenCalled();
  });
});

describe("danger signs", () => {
  const typeAndSend = async () => {
    m.listPeople.mockResolvedValue(list([me]));
    render(<ChatHome />);
    await userEvent.type(await screen.findByRole("textbox"), "I have chest pain and cannot breathe properly.");
    await userEvent.click(screen.getByRole("button", { name: /send/i }));
  };

  it("shows a calm card with 112 and 108 and sends nothing until the person chooses", async () => {
    m.safetyCheck.mockResolvedValue({ redFlag: true, matched: ["chest pain"], category: "cardiac" });
    await typeAndSend();
    const card = await screen.findByTestId("safety-card");
    expect(card.textContent).toContain("112");
    expect(card.textContent).toContain("108");
    expect(m.createCase).not.toHaveBeenCalled();
    expect(m.startAnalysis).not.toHaveBeenCalled();
  });

  it("goes on only after 'Continue anyway', without checking again", async () => {
    m.safetyCheck.mockResolvedValue({ redFlag: true, matched: ["chest pain"], category: "cardiac" });
    await typeAndSend();
    await userEvent.click(await screen.findByRole("button", { name: "Continue anyway" }));
    await waitFor(() => expect(m.createCase).toHaveBeenCalled());
    expect(m.safetyCheck).toHaveBeenCalledTimes(1);
    expect(m.startAnalysis).toHaveBeenCalledWith("case-1");
  });
});

describe("sending starts the review by itself", () => {
  const send = async () => {
    m.listPeople.mockResolvedValue(list([me]));
    render(<ChatHome />);
    await userEvent.type(await screen.findByRole("textbox"), "My doctor suggested a knee replacement.");
    await userEvent.click(screen.getByRole("button", { name: /send/i }));
  };

  it("starts the analysis for the new case, then opens it, with no extra tap", async () => {
    await send();
    await waitFor(() => expect(m.push).toHaveBeenCalledWith("/cases/case-1"));
    expect(m.startAnalysis).toHaveBeenCalledWith("case-1");
    expect(m.startAnalysis.mock.invocationCallOrder[0]).toBeLessThan(m.push.mock.invocationCallOrder[0]!);
  });

  it("still opens the case when the review cannot start (for example no credits)", async () => {
    m.startAnalysis.mockRejectedValue(Object.assign(new Error("You are out of reports"), { code: "INSUFFICIENT_CREDITS", status: 402 }));
    await send();
    await waitFor(() => expect(m.push).toHaveBeenCalledWith("/cases/case-1"));
  });
});

describe("an age written in the story that is not the saved age", () => {
  const story = "My father is a 52-year-old man with chest heaviness when he climbs stairs.";
  const start = async () => {
    m.listPeople.mockResolvedValue(list([{ ...me, ageYears: 25 }]));
    render(<ChatHome />);
    await userEvent.type(await screen.findByRole("textbox"), story);
  };

  it("asks which age to use and does not send until the person chooses", async () => {
    await start();
    expect((await screen.findByTestId("age-mismatch")).textContent).toContain("52");
    expect(screen.getByTestId("age-mismatch").textContent).toContain("25");
    await userEvent.click(screen.getByRole("button", { name: /send/i }));
    expect((await screen.findByRole("alert")).textContent).toContain("choose which age");
    expect(m.createCase).not.toHaveBeenCalled();
  });

  it("uses the written age for this review when chosen, and the saved age otherwise", async () => {
    await start();
    await userEvent.click(await screen.findByRole("button", { name: "Use 52 for this review" }));
    await userEvent.click(screen.getByRole("button", { name: /send/i }));
    await waitFor(() => expect(m.createCase).toHaveBeenCalled());
    expect(m.createCase.mock.calls[0]![0]).toMatchObject({ ageYears: 52, personId: "p-me" });
  });

  it("keeps the saved age when asked to", async () => {
    await start();
    await userEvent.click(await screen.findByRole("button", { name: "Keep 25" }));
    await userEvent.click(screen.getByRole("button", { name: /send/i }));
    await waitFor(() => expect(m.createCase).toHaveBeenCalled());
    expect(m.createCase.mock.calls[0]![0]).toMatchObject({ ageYears: 25 });
  });

  it("does not ask when the story gives only durations", async () => {
    m.listPeople.mockResolvedValue(list([{ ...me, ageYears: 25 }]));
    render(<ChatHome />);
    await userEvent.type(await screen.findByRole("textbox"), "Diabetes for 8 years and knee pain for 3 weeks.");
    expect(screen.queryByTestId("age-mismatch")).toBeNull();
  });
});
