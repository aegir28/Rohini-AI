// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const h = vi.hoisted(() => ({ path: "/home/", push: vi.fn() }));
vi.mock("next/navigation", () => ({ usePathname: () => h.path, useRouter: () => ({ push: h.push }) }));
vi.mock("@/features/family/language", () => ({ useUiLang: () => "en" }));
vi.mock("@/features/auth/auth-context", () => ({ useAuth: () => ({ user: { email: "Asha@Example.test" } }) }));
const KEY = "rohini.mode.v1:asha@example.test"; // remembered per account, lower-cased

import { NearbyFirstRunPrompt } from "@/components/nearby/first-run-prompt";

beforeEach(() => {
  window.localStorage.clear();
  window.localStorage.setItem(KEY, "patient"); // the person has already said they are a patient
  window.localStorage.setItem("rohini.tour.v1:asha@example.test", "1"); // ...and seen the quick tour
  h.push.mockClear();
  h.path = "/home/";
});
afterEach(cleanup);

describe("the first-run location prompt", () => {
  it("shows once on Home and sends 'Show nearby care' to Nearby, ready to ask the phone", async () => {
    render(<NearbyFirstRunPrompt />);
    await userEvent.click(await screen.findByRole("button", { name: "Show nearby care" }));
    expect(h.push).toHaveBeenCalledWith("/nearby/?locate=1");
    cleanup();
    render(<NearbyFirstRunPrompt />);
    expect(screen.queryByTestId("nearby-first-run")).toBeNull(); // never asks twice
  });

  it("'Not now' closes it for good and goes nowhere", async () => {
    render(<NearbyFirstRunPrompt />);
    await userEvent.click(await screen.findByRole("button", { name: "Not now" }));
    expect(h.push).not.toHaveBeenCalled();
    expect(screen.queryByTestId("nearby-first-run")).toBeNull();
    cleanup();
    render(<NearbyFirstRunPrompt />);
    expect(screen.queryByTestId("nearby-first-run")).toBeNull();
  });

  it("waits until the person has said how they use the app, and never shows to a clinic", () => {
    window.localStorage.removeItem(KEY);
    render(<NearbyFirstRunPrompt />);
    expect(screen.queryByTestId("nearby-first-run")).toBeNull();
    cleanup();
    window.localStorage.setItem(KEY, "partner");
    render(<NearbyFirstRunPrompt />);
    expect(screen.queryByTestId("nearby-first-run")).toBeNull();
  });

  it("waits until the quick tour is out of the way", () => {
    window.localStorage.removeItem("rohini.tour.v1:asha@example.test");
    render(<NearbyFirstRunPrompt />);
    expect(screen.queryByTestId("nearby-first-run")).toBeNull();
  });

  it("stays out of the way on any other screen", () => {
    h.path = "/cases/abc/";
    render(<NearbyFirstRunPrompt />);
    expect(screen.queryByTestId("nearby-first-run")).toBeNull();
  });
});
