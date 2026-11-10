// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

vi.mock("next/link", () => ({ default: ({ href, children, replace, ...rest }: { href: string; children: React.ReactNode; replace?: boolean }) => <a href={href} data-replace={replace ? "1" : undefined} {...rest}>{children}</a> }));
vi.mock("@/features/auth/auth-context", () => ({ useAuth: () => ({ user: { email: "ravi@example.com", displayName: "Ravi" } }) }));

import { Composer } from "@/components/chat/composer";
import { Switch } from "@/components/ui/switch";
import { AuthTabs } from "@/features/auth/auth-tabs";
import { NOTIFY_KEY_PREFIX, readNotify, saveNotify } from "@/features/settings/notify";

afterEach(() => {
  cleanup();
  window.localStorage.clear();
});

describe("the sign-in tabs", () => {
  it("link the two screens and mark the current one", () => {
    render(<AuthTabs current="signup" />);
    const nav = screen.getByRole("navigation", { name: "Sign in or create an account" });
    const [signIn, create] = within(nav).getAllByRole("link");
    expect(signIn.getAttribute("href")).toBe("/login");
    expect(create.getAttribute("href")).toBe("/signup");
    expect(create.getAttribute("aria-current")).toBe("page");
    expect(signIn.getAttribute("aria-current")).toBeNull();
  });
});

describe("the attach sheet", () => {
  const setup = () => {
    const onFiles = vi.fn();
    render(<Composer value="" onChange={() => undefined} onSend={() => undefined} placeholder="Ask" label="Message" onFiles={onFiles} />);
    return onFiles;
  };

  it("opens from the + button with Scan, Photos and Files", async () => {
    setup();
    expect(screen.queryByTestId("attach-sheet")).toBeNull();
    await userEvent.click(screen.getByTestId("attach-button"));
    const sheet = await screen.findByTestId("attach-sheet");
    for (const name of ["Scan", "Photos", "Files"]) expect(within(sheet).getByRole("button", { name })).toBeTruthy();
    expect(within(sheet).getByText("Photos and PDFs both work.")).toBeTruthy();
  });

  it("closes after a choice, and the file still arrives from the picker that stays mounted", async () => {
    const onFiles = setup();
    await userEvent.click(screen.getByTestId("attach-button"));
    await userEvent.click(within(await screen.findByTestId("attach-sheet")).getByRole("button", { name: "Files" }));
    expect(screen.queryByTestId("attach-sheet")).toBeNull();
    const inputs = Array.from(document.querySelectorAll<HTMLInputElement>('input[type="file"]'));
    expect(inputs).toHaveLength(3);
    const pdf = new File(["x"], "echo.pdf", { type: "application/pdf" });
    fireEvent.change(inputs[0], { target: { files: [pdf] } });
    expect(onFiles).toHaveBeenCalledTimes(1);
    expect(onFiles.mock.calls[0][0].valid.map((f: File) => f.name)).toEqual(["echo.pdf"]);
  });

  it("uses the camera for Scan and the gallery for Photos", () => {
    setup();
    const [files, photos, scan] = Array.from(document.querySelectorAll<HTMLInputElement>('input[type="file"]'));
    expect(files.accept).toContain(".pdf");
    expect(photos.accept).toBe("image/*");
    expect(photos.getAttribute("capture")).toBeNull();
    expect(scan.getAttribute("capture")).toBe("environment");
  });

  it("is not offered when files cannot be added", () => {
    render(<Composer value="" onChange={() => undefined} onSend={() => undefined} placeholder="Ask" label="Message" />);
    expect(screen.queryByTestId("attach-button")).toBeNull();
  });
});

describe("the notifications switch", () => {
  it("is announced as a switch and flips", async () => {
    const change = vi.fn();
    const { rerender } = render(<Switch checked={false} onCheckedChange={change} label="Tell me" />);
    const sw = screen.getByRole("switch", { name: "Tell me" });
    expect(sw.getAttribute("aria-checked")).toBe("false");
    await userEvent.click(sw);
    expect(change).toHaveBeenCalledWith(true);
    rerender(<Switch checked onCheckedChange={change} label="Tell me" />);
    expect(screen.getByRole("switch").getAttribute("aria-checked")).toBe("true");
  });

  it("remembers the choice per account on this phone, and a new account has not been asked", () => {
    window.localStorage.setItem("advisorai.prefs.v1", '{"textSize":"large"}');
    expect(readNotify("ravi@example.com")).toBe("unset");
    saveNotify("Ravi@Example.com", "on");
    expect(readNotify("ravi@example.com")).toBe("on");
    expect(readNotify("asha@example.com")).toBe("unset"); // a second person on this phone is never registered for them
    saveNotify("ravi@example.com", "off");
    expect(readNotify("ravi@example.com")).toBe("off");
    expect(window.localStorage.getItem(`${NOTIFY_KEY_PREFIX}ravi@example.com`)).toBe("off");
    expect(window.localStorage.getItem("advisorai.prefs.v1")).toBe('{"textSize":"large"}');
  });

  it("has no choice without an account", () => {
    saveNotify(null, "on");
    expect(readNotify(null)).toBe("unset");
    expect(window.localStorage.length).toBe(0);
  });
});
