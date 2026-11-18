// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

const push = vi.hoisted(() => vi.fn());
vi.mock("next/navigation", () => ({ useRouter: () => ({ push }) }));

import SendCodePage from "@/app/(app)/send/page";

afterEach(() => {
  cleanup();
  push.mockReset();
});

describe("the clinic code screen", () => {
  it("continues only with a code that could be real, cleaned up as it is typed", async () => {
    render(<SendCodePage />);
    const go = screen.getByRole("button", { name: "Continue" }) as HTMLButtonElement;
    expect(go.disabled).toBe(true);
    await userEvent.type(screen.getByLabelText("Clinic code"), "ab");
    expect(go.disabled).toBe(true);
    await userEvent.type(screen.getByLabelText("Clinic code"), "c-d 1!");
    expect((screen.getByLabelText("Clinic code") as HTMLInputElement).value).toBe("ABCD1");
    expect(go.disabled).toBe(false);
    await userEvent.click(go);
    expect(push).toHaveBeenCalledWith("/send/ABCD1");
  });
});
