// @vitest-environment jsdom
import { cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const h = vi.hoisted(() => ({
  push: vi.fn(),
  setMode: vi.fn(),
  role: { mode: "patient" as "patient" | "partner" | "admin", modes: ["patient"] as ("patient" | "partner" | "admin")[], needsChoice: false, loading: false },
}));
vi.mock("next/navigation", () => ({ usePathname: () => "/clinic/", useRouter: () => ({ push: h.push, replace: vi.fn() }) }));
vi.mock("next/link", () => ({ default: ({ href, children, onClick, ...rest }: { href: string; children: React.ReactNode; onClick?: () => void }) => <a href={href} onClick={onClick} {...rest}>{children}</a> }));
vi.mock("@/features/role/use-role", () => ({ useRole: () => ({ ...h.role, setMode: h.setMode }) }));
vi.mock("@/features/family/language", () => ({ useUiLang: () => "en" }));
vi.mock("@/features/auth/auth-context", () => ({ useAuth: () => ({ user: { displayName: "Dr Rao", email: "rao@example.com" } }) }));
vi.mock("@/components/layout/theme-switch", () => ({ ThemeFlip: () => null }));
vi.mock("@/components/layout/logo", () => ({ Logo: () => <span>logo</span> }));
vi.mock("@/components/layout/avatar", () => ({ Avatar: () => null }));

import { ModeSidebar, RoleChooser, SwitchRows } from "@/components/role/role-parts";

beforeEach(() => {
  h.push.mockClear();
  h.setMode.mockClear();
  h.role = { mode: "patient", modes: ["patient"], needsChoice: false, loading: false };
});
afterEach(() => cleanup());

describe("the first-run chooser", () => {
  it("sends a patient to Home and a clinic to registration, remembering the choice", async () => {
    render(<RoleChooser />);
    await userEvent.click(screen.getByTestId("choose-patient"));
    expect(h.setMode).toHaveBeenCalledWith("patient");
    expect(h.push).not.toHaveBeenCalled();
    await userEvent.click(screen.getByTestId("choose-partner"));
    expect(h.setMode).toHaveBeenCalledWith("partner");
    expect(h.push).toHaveBeenCalledWith("/clinic/apply");
  });
});

describe("moving between views", () => {
  it("a plain patient is offered a way in for clinics, never the other views", async () => {
    render(<SwitchRows current="patient" />);
    expect(screen.queryByTestId("switch-partner")).toBeNull();
    expect(screen.queryByTestId("switch-admin")).toBeNull();
    const link = screen.getByTestId("for-clinics");
    expect(link.getAttribute("href")).toBe("/clinic/apply");
    await userEvent.click(link);
    expect(h.setMode).toHaveBeenCalledWith("partner");
  });

  it("a clinic member can open their clinic, and the owner can open the owner console", async () => {
    h.role = { mode: "patient", modes: ["patient", "partner", "admin"], needsChoice: false, loading: false };
    render(<SwitchRows current="patient" />);
    expect(screen.queryByTestId("for-clinics")).toBeNull(); // already has a clinic: no pitch
    await userEvent.click(screen.getByTestId("switch-partner"));
    expect(h.setMode).toHaveBeenCalledWith("partner");
    expect(h.push).toHaveBeenCalledWith("/clinic");
    await userEvent.click(screen.getByTestId("switch-admin"));
    expect(h.push).toHaveBeenCalledWith("/admin/partners");
  });
});

describe("the clinic and owner menus", () => {
  it("the clinic menu holds clinic things only, and a way back to the patient view", async () => {
    h.role = { mode: "partner", modes: ["patient", "partner"], needsChoice: false, loading: false };
    render(<ModeSidebar mode="partner" />);
    const menu = screen.getByTestId("sidebar-partner");
    expect(within(menu).getByText("Clinic view")).toBeTruthy();
    expect(within(menu).getByRole("link", { name: /My clinic/ }).getAttribute("href")).toBe("/clinic");
    expect(within(menu).getByRole("link", { name: /Register a clinic/ }).getAttribute("href")).toBe("/clinic/apply");
    for (const patientThing of [/Health Book/, /Nearby/, /New case/, /credits/i, /report/i]) expect(within(menu).queryByText(patientThing)).toBeNull();
    await userEvent.click(within(menu).getByTestId("switch-patient"));
    expect(h.push).toHaveBeenCalledWith("/home");
  });

  it("the owner menu holds the owner's pages", () => {
    h.role = { mode: "admin", modes: ["patient", "admin"], needsChoice: false, loading: false };
    render(<ModeSidebar mode="admin" />);
    const menu = screen.getByTestId("sidebar-admin");
    expect(within(menu).getByText("Owner view")).toBeTruthy();
    expect(within(menu).getByRole("link", { name: /Clinics and doctors/ }).getAttribute("href")).toBe("/admin/partners");
    expect(within(menu).getByRole("link", { name: /Errors/ })).toBeTruthy();
  });
});
