// @vitest-environment jsdom
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const h = vi.hoisted(() => ({ path: "/home/", push: vi.fn(), cases: [] as { status: string }[] }));
vi.mock("next/navigation", () => ({ usePathname: () => h.path, useRouter: () => ({ push: h.push }) }));
vi.mock("next/link", () => ({ default: ({ href, children, ...rest }: { href: string; children: React.ReactNode }) => <a href={href} {...rest}>{children}</a> }));
vi.mock("@/features/family/language", () => ({ useUiLang: () => "en" }));
vi.mock("@/features/auth/auth-context", () => ({ useAuth: () => ({ user: { email: "Asha@Example.test" } }) }));
vi.mock("@/features/case/hooks", () => ({ useCases: () => ({ data: h.cases }) }));

import { FirstRunTour, tourSeen } from "@/components/help/first-run-tour";
import { HelpFaq } from "@/components/help/help-faq";
import { RatePrompt, shouldAskForRating } from "@/components/help/rate-prompt";
import { ShareAppSheet } from "@/components/help/share-app";
import { FEEDBACK_EMAIL, PLAY_LISTING_URL } from "@/lib/links";

const MODE = "rohini.mode.v1:asha@example.test";
beforeEach(() => {
  window.localStorage.clear();
  window.localStorage.setItem(MODE, "patient");
  h.path = "/home/";
  h.push.mockClear();
  h.cases = [];
});
afterEach(cleanup);

describe("the first-use tour", () => {
  it("shows three short steps once, ending in the privacy reassurance, then never again", async () => {
    render(<FirstRunTour />);
    expect(await screen.findByTestId("tour-step")).toHaveProperty("textContent", "Step 1 of 3");
    expect(screen.getByText("Add your reports")).toBeTruthy();
    await userEvent.click(screen.getByRole("button", { name: "Next" }));
    expect(screen.getByText("Get a short answer")).toBeTruthy();
    await userEvent.click(screen.getByRole("button", { name: "Next" }));
    expect(screen.getByText(/only you, and a clinic you choose, can open them/)).toBeTruthy();
    await userEvent.click(screen.getByRole("button", { name: "Get started" }));
    expect(screen.queryByTestId("first-run-tour")).toBeNull();
    expect(tourSeen("asha@example.test")).toBe(true);
    cleanup();
    render(<FirstRunTour />);
    expect(screen.queryByTestId("first-run-tour")).toBeNull();
  });

  it("can be skipped at any step, for good", async () => {
    render(<FirstRunTour />);
    await userEvent.click(await screen.findByRole("button", { name: "Skip" }));
    expect(screen.queryByTestId("first-run-tour")).toBeNull();
    expect(tourSeen("asha@example.test")).toBe(true);
  });

  it("waits for the person to say they are a patient, and stays off every other screen", () => {
    window.localStorage.removeItem(MODE);
    render(<FirstRunTour />);
    expect(screen.queryByTestId("first-run-tour")).toBeNull();
    cleanup();
    window.localStorage.setItem(MODE, "partner");
    render(<FirstRunTour />);
    expect(screen.queryByTestId("first-run-tour")).toBeNull();
    cleanup();
    window.localStorage.setItem(MODE, "patient");
    h.path = "/cases/abc/";
    render(<FirstRunTour />);
    expect(screen.queryByTestId("first-run-tour")).toBeNull();
  });
});

describe("the Help page", () => {
  it("answers the common questions, including that it is not a doctor, and can show the tour again", async () => {
    window.localStorage.setItem("rohini.tour.v1:asha@example.test", "1");
    render(<HelpFaq />);
    expect(screen.getByText("What is Rohini AI?")).toBeTruthy();
    expect(screen.getByText(/It is not a doctor\./)).toBeTruthy();
    expect(screen.getByText(/never prescribes or changes treatment/)).toBeTruthy();
    expect(screen.getByRole("link", { name: FEEDBACK_EMAIL }).getAttribute("href")).toBe(`mailto:${FEEDBACK_EMAIL}`);
    await userEvent.click(screen.getByTestId("replay-tour"));
    expect(tourSeen("asha@example.test")).toBe(false);
    expect(h.push).toHaveBeenCalledWith("/home");
  });
});

describe("sharing the app", () => {
  it("shares the Google Play address, never the phone's own address, on WhatsApp and by copy", async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, "clipboard", { value: { writeText }, configurable: true });
    render(<ShareAppSheet open onOpenChange={() => undefined} />);
    const wa = screen.getByTestId("share-whatsapp").getAttribute("href") ?? "";
    expect(decodeURIComponent(wa)).toContain(PLAY_LISTING_URL);
    expect(wa).not.toContain("localhost");
    await userEvent.click(screen.getByTestId("share-copy"));
    expect(writeText).toHaveBeenCalledWith(PLAY_LISTING_URL);
    expect(await screen.findByText("Copied")).toBeTruthy();
  });

  it("offers the phone's own share sheet only when it has one", () => {
    Object.defineProperty(navigator, "share", { value: undefined, configurable: true });
    const { unmount } = render(<ShareAppSheet open onOpenChange={() => undefined} />);
    expect(screen.queryByText("Share with another app")).toBeNull();
    unmount();
    Object.defineProperty(navigator, "share", { value: vi.fn().mockResolvedValue(undefined), configurable: true });
    render(<ShareAppSheet open onOpenChange={() => undefined} />);
    expect(screen.getByText("Share with another app")).toBeTruthy();
    Object.defineProperty(navigator, "share", { value: undefined, configurable: true });
  });
});

describe("asking for a rating", () => {
  it("asks only after the second finished case, and only once", () => {
    expect(shouldAskForRating(0, false)).toBe(false);
    expect(shouldAskForRating(1, false)).toBe(false);
    expect(shouldAskForRating(2, false)).toBe(true);
    expect(shouldAskForRating(5, true)).toBe(false);
  });

  it("shows one quiet card under the second result and closes for good either way", async () => {
    h.cases = [{ status: "complete" }, { status: "partial" }, { status: "draft" }];
    render(<RatePrompt />);
    const link = await screen.findByRole("link", { name: "Rate on Google Play" });
    expect(link.getAttribute("href")).toBe(PLAY_LISTING_URL);
    await userEvent.click(screen.getByRole("button", { name: "Not now" }));
    expect(screen.queryByTestId("rate-prompt")).toBeNull();
    cleanup();
    render(<RatePrompt />);
    expect(screen.queryByTestId("rate-prompt")).toBeNull(); // never asks again
  });

  it("stays away after the first finished case", () => {
    h.cases = [{ status: "complete" }, { status: "processing" }];
    render(<RatePrompt />);
    expect(screen.queryByTestId("rate-prompt")).toBeNull();
  });
});
