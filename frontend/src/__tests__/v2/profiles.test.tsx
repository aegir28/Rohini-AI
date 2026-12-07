// @vitest-environment jsdom
import { cleanup, fireEvent, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ProfileForm, ProfilePicker, canAddProfile, validateProfile } from "@/v2/screens/profiles";
import { MAX_PROFILES } from "@/v2/lib/constants";
import { renderInApp, setup } from "./harness";
import { nav } from "./nav-state";

vi.mock("next/navigation", async () => (await import("./nav-state")).navigationMock());

afterEach(cleanup);

async function withProfiles(total: number) {
  const api = await setup({ path: "/profiles" });
  for (let i = 1; i < total; i++) await api.createProfile({ name: `Person ${i}`, age: 20 + i, sex: "Female" });
  return api;
}

describe("the five-profile cap (owner included)", () => {
  it("is five, and the helper agrees", () => {
    expect(MAX_PROFILES).toBe(5);
    expect(canAddProfile(4)).toBe(true);
    expect(canAddProfile(5)).toBe(false);
  });

  it("offers Add Profile with four profiles", async () => {
    await withProfiles(4);
    renderInApp(<ProfilePicker />);
    const add = await screen.findByRole("button", { name: "Add profile" });
    expect((add as HTMLButtonElement).disabled).toBe(false);
    expect(screen.getByText("4 of 5 used")).toBeTruthy();
    expect(screen.queryByText(/Five profiles is the limit/)).toBeNull();
  });

  it("disables Add Profile at five and says why", async () => {
    await withProfiles(5);
    renderInApp(<ProfilePicker />);
    const add = (await screen.findByRole("button", { name: /Add profile \(unavailable/ })) as HTMLButtonElement;
    expect(add.disabled).toBe(true);
    expect(screen.getByText(/Five profiles is the limit/)).toBeTruthy();
    expect(screen.getByText(/remove a profile you no longer need first/i)).toBeTruthy();
    fireEvent.click(add);
    expect(nav.push).not.toHaveBeenCalledWith("/profiles/new");
  });

  it("the add form refuses a sixth profile even if opened by address", async () => {
    const api = await withProfiles(5);
    nav.path = "/profiles/new";
    const create = vi.spyOn(api, "createProfile");
    renderInApp(<ProfileForm />);
    const submit = (await screen.findByRole("button", { name: "Add profile" })) as HTMLButtonElement;
    expect(submit.disabled).toBe(true);
    expect(screen.getByRole("alert").textContent).toMatch(/Five profiles is the limit/);
    expect(create).not.toHaveBeenCalled();
  });
});

describe("profile form", () => {
  it("validates a name and an age", () => {
    expect(validateProfile("A", "30").name).toMatch(/full name/);
    expect(validateProfile("Asha Verma", "").age).toMatch(/0 and 120/);
    expect(validateProfile("Asha Verma", "121").age).toMatch(/0 and 120/);
    expect(validateProfile("Asha Verma", "42")).toEqual({ name: "", age: "" });
  });

  it("deleting a family profile needs the first name typed out", async () => {
    const api = await setup({ path: "/profiles/edit" });
    const kid = await api.createProfile({ name: "Kabir Verma", age: 9, sex: "Male" });
    nav.search = `id=${kid.id}`;
    renderInApp(<ProfileForm />);
    fireEvent.click(await screen.findByRole("button", { name: /Delete profile/ }));
    const confirm = (await screen.findByRole("button", { name: "Delete permanently" })) as HTMLButtonElement;
    expect(confirm.disabled).toBe(true);
    fireEvent.change(screen.getByLabelText(/Type/), { target: { value: "Kab" } });
    expect(confirm.disabled).toBe(true);
    fireEvent.change(screen.getByLabelText(/Type/), { target: { value: "kabir" } });
    expect(confirm.disabled).toBe(false);
    fireEvent.click(confirm);
    await waitFor(async () => expect((await api.listProfiles()).some((p) => p.id === kid.id)).toBe(false));
  });

  it("never offers to delete the owner's own profile", async () => {
    await setup({ path: "/profiles/edit", search: "id=p-owner" });
    renderInApp(<ProfileForm />);
    await screen.findByText(/This is your own profile/);
    expect(screen.queryByRole("button", { name: /Delete profile/ })).toBeNull();
  });
});
