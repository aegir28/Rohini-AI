// @vitest-environment jsdom
import { act, cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { EmailCodeForm } from "@/features/auth/email-code-form";
import type { CodeResult } from "@/features/auth/password-auth";

const EMAIL = "reviewer@example.invalid";
const ok = { ok: true } as const;

beforeEach(() => vi.useFakeTimers({ shouldAdvanceTime: true }));
afterEach(() => {
  cleanup();
  vi.useRealTimers();
});

const setup = (over: { verify?: ReturnType<typeof vi.fn>; resend?: ReturnType<typeof vi.fn> } = {}) => {
  const verify = (over.verify ?? vi.fn().mockResolvedValue(ok)) as (code: string) => Promise<CodeResult>;
  const resend = (over.resend ?? vi.fn().mockResolvedValue(ok)) as () => Promise<CodeResult>;
  render(<EmailCodeForm email={EMAIL} verify={verify} resend={resend} />);
  return { verify, resend, user: userEvent.setup({ advanceTimers: vi.advanceTimersByTime }) };
};

describe("the code screen", () => {
  it("names the email, takes the code and sends the digits", async () => {
    const { verify, user } = setup();
    expect(screen.getByText(EMAIL)).toBeTruthy();
    const confirm = screen.getByRole("button", { name: "Confirm" }) as HTMLButtonElement;
    expect(confirm.disabled).toBe(true);
    await user.type(screen.getByLabelText("Code"), "123 456");
    expect(confirm.disabled).toBe(false);
    await user.click(confirm);
    expect(verify).toHaveBeenCalledWith("123456");
  });

  it("shows the calm problem and clears the box when the code is refused", async () => {
    const verify = vi.fn().mockResolvedValue({ ok: false, message: "That code didn’t work, or it has expired. Check it, or ask for a new one." });
    const { user } = setup({ verify });
    await user.type(screen.getByLabelText("Code"), "111111");
    await user.click(screen.getByRole("button", { name: "Confirm" }));
    expect((await screen.findByRole("alert")).textContent).toMatch(/didn’t work/);
    expect((screen.getByLabelText("Code") as HTMLInputElement).value).toBe("");
  });

  it("makes people wait 60 seconds before a new code, then sends one and waits again", async () => {
    const { resend, user } = setup();
    const again = () => screen.getByRole("button", { name: /Send a new code/ }) as HTMLButtonElement;
    expect(again().disabled).toBe(true);
    expect(again().textContent).toContain("60s");
    await act(async () => { await vi.advanceTimersByTimeAsync(59_000); });
    expect(again().disabled).toBe(true);
    await act(async () => { await vi.advanceTimersByTimeAsync(2_000); });
    await waitFor(() => expect(again().disabled).toBe(false));
    await user.click(again());
    expect(resend).toHaveBeenCalledTimes(1);
    expect((await screen.findByRole("status")).textContent).toMatch(/sent a new code/);
    expect(again().disabled).toBe(true);
    expect(again().textContent).toContain("60s");
  });
});
