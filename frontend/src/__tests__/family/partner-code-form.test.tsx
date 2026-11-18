// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "@/lib/api/http/client";

const m = vi.hoisted(() => ({ redeemPartnerCode: vi.fn() }));
vi.mock("@/lib/api", async () => {
  const actual = await vi.importActual<typeof import("@/lib/api")>("@/lib/api");
  return { ...actual, api: { redeemPartnerCode: m.redeemPartnerCode } };
});

import { PartnerCodeForm } from "@/components/credits/partner-code-form";

beforeEach(() => m.redeemPartnerCode.mockReset());
afterEach(cleanup);

describe("PartnerCodeForm", () => {
  it("is collapsed until the link is tapped", () => {
    render(<PartnerCodeForm lang="en" />);
    expect(screen.getByRole("button", { name: "Have a partner code?" })).toBeTruthy();
    expect(screen.queryByTestId("partner-code-form")).toBeNull();
  });

  it("applies a code and shows the bonus and new balance", async () => {
    m.redeemPartnerCode.mockResolvedValue({ label: "Apollo Hospitals", bonusCredits: 3, balance: 4 });
    render(<PartnerCodeForm lang="en" />);
    await userEvent.click(screen.getByRole("button", { name: "Have a partner code?" }));
    await userEvent.type(screen.getByPlaceholderText("Enter code"), "apollo2026");
    await userEvent.click(screen.getByRole("button", { name: "Apply" }));
    expect(m.redeemPartnerCode).toHaveBeenCalledWith("apollo2026");
    expect(await screen.findByText(/3 extra reports added from Apollo Hospitals\. New balance: 4\./)).toBeTruthy();
  });

  it("shows a clear message when a code was already used on this account", async () => {
    m.redeemPartnerCode.mockRejectedValueOnce(new ApiError(409, "PARTNER_CODE_ALREADY_USED", "x", "req-1"));
    render(<PartnerCodeForm lang="en" />);
    await userEvent.click(screen.getByRole("button", { name: "Have a partner code?" }));
    await userEvent.type(screen.getByPlaceholderText("Enter code"), "apollo2026");
    await userEvent.click(screen.getByRole("button", { name: "Apply" }));
    expect(await screen.findByText("A partner code has already been used on this account.")).toBeTruthy();
  });

  it("shows a clear message for an invalid code", async () => {
    m.redeemPartnerCode.mockRejectedValueOnce(new ApiError(404, "PARTNER_CODE_INVALID", "x", "req-1"));
    render(<PartnerCodeForm lang="en" />);
    await userEvent.click(screen.getByRole("button", { name: "Have a partner code?" }));
    await userEvent.type(screen.getByPlaceholderText("Enter code"), "bogus");
    await userEvent.click(screen.getByRole("button", { name: "Apply" }));
    expect(await screen.findByText("That code is not valid.")).toBeTruthy();
  });

  it("does not call the API for a blank code", async () => {
    render(<PartnerCodeForm lang="en" />);
    await userEvent.click(screen.getByRole("button", { name: "Have a partner code?" }));
    expect((screen.getByRole("button", { name: "Apply" }) as HTMLButtonElement).disabled).toBe(true);
  });
});
