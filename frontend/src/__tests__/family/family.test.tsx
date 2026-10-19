// @vitest-environment jsdom
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { PeopleList, Person } from "@/domain/types";

const mocks = vi.hoisted(() => ({ listPeople: vi.fn(), addPerson: vi.fn(), updatePerson: vi.fn(), removePerson: vi.fn() }));
vi.mock("@/lib/api", async () => {
  const actual = await vi.importActual<typeof import("@/lib/api")>("@/lib/api");
  return { ...actual, api: { ...mocks } };
});

import { AddPersonSheet, isMinor } from "@/components/family/add-person-sheet";
import { FamilyManager } from "@/components/family/family-manager";
import { PersonChips } from "@/components/family/person-chips";
import { FAMILY, tf } from "@/i18n/family-text";

const me: Person = { id: "p-me", displayName: "Me", relation: "self", isSelf: true, createdAt: "2026-10-01T00:00:00Z", ageYears: 30, sex: "F" };
const papa: Person = { id: "p-papa", displayName: "Papa", relation: "parent", isSelf: false, createdAt: "2026-10-02T00:00:00Z", ageYears: 71, sex: "M", consentBasis: "permission" };
const list = (people: Person[], slotsLeft = 3): PeopleList => ({ people, maxOthers: 4, slotsLeft });

beforeEach(() => {
  Object.values(mocks).forEach((m) => m.mockReset());
  mocks.listPeople.mockResolvedValue(list([me, papa]));
  window.localStorage.clear();
});
afterEach(cleanup);

describe("who is this for", () => {
  it("shows the people as chips, marks the chosen one and picks with one tap", async () => {
    const onSelect = vi.fn();
    render(<PersonChips people={[me, papa]} selectedId="p-me" onSelect={onSelect} canAdd maxOthers={4} />);
    expect(screen.getByText("Who is this for?")).toBeTruthy();
    const mine = screen.getByRole("radio", { name: "Me" });
    expect(mine.getAttribute("aria-checked")).toBe("true");
    await userEvent.click(screen.getByRole("radio", { name: "Papa" }));
    expect(onSelect).toHaveBeenCalledWith(papa);
  });

  it("offers + Add only while a place is left", () => {
    const { rerender } = render(<PersonChips people={[me]} selectedId="p-me" onSelect={vi.fn()} canAdd maxOthers={4} />);
    expect(screen.getByRole("button", { name: /Add/ })).toBeTruthy();
    rerender(<PersonChips people={[me]} selectedId="p-me" onSelect={vi.fn()} canAdd={false} maxOthers={4} />);
    expect(screen.queryByRole("button", { name: /Add/ })).toBeNull();
    expect(screen.getByText("You can add up to 4 people.")).toBeTruthy();
  });
});

describe("adding someone", () => {
  it("sends nothing until the permission tick is given", async () => {
    render(<AddPersonSheet open onOpenChange={vi.fn()} onAdded={vi.fn()} />);
    await userEvent.type(screen.getByLabelText(/Name/), "Papa");
    await userEvent.type(screen.getByLabelText("Age in years"), "71");
    await userEvent.click(screen.getByRole("radio", { name: "Male" }));
    await userEvent.click(screen.getByRole("button", { name: "Add person" }));
    expect(await screen.findByText("Please tick the box to continue.")).toBeTruthy();
    expect(mocks.addPerson).not.toHaveBeenCalled();
  });

  it("adds the person with the version of the ticked words, and hands them back", async () => {
    const onAdded = vi.fn();
    mocks.addPerson.mockResolvedValue(papa);
    render(<AddPersonSheet open onOpenChange={vi.fn()} onAdded={onAdded} />);
    await userEvent.type(screen.getByLabelText(/Name/), "Papa");
    await userEvent.type(screen.getByLabelText("Age in years"), "71");
    await userEvent.click(screen.getByRole("radio", { name: "Male" }));
    await userEvent.click(screen.getByText("I have this person's permission to share their health information."));
    await userEvent.click(screen.getByRole("button", { name: "Add person" }));
    await waitFor(() => expect(onAdded).toHaveBeenCalledWith(papa));
    expect(mocks.addPerson).toHaveBeenCalledWith(expect.objectContaining({ displayName: "Papa", relation: "parent", sex: "M", ageYears: 71, consentVersion: "family-v1" }));
  });

  it("asks a parent-or-guardian tick for a child", async () => {
    render(<AddPersonSheet open onOpenChange={vi.fn()} onAdded={vi.fn()} />);
    await userEvent.type(screen.getByLabelText("Age in years"), "6");
    expect(screen.getByText("I am their parent or guardian.")).toBeTruthy();
    expect(isMinor(6, "")).toBe(true);
    expect(isMinor(30, "")).toBe(false);
    expect(isMinor(null, "2000-01-01")).toBe(false);
  });

  it("shows a calm message, never an error text, when adding fails", async () => {
    mocks.addPerson.mockRejectedValue(new Error("PERSON_LIMIT_REACHED 409"));
    render(<AddPersonSheet open onOpenChange={vi.fn()} onAdded={vi.fn()} />);
    await userEvent.type(screen.getByLabelText(/Name/), "Papa");
    await userEvent.type(screen.getByLabelText("Age in years"), "71");
    await userEvent.click(screen.getByRole("radio", { name: "Male" }));
    await userEvent.click(screen.getByText("I have this person's permission to share their health information."));
    await userEvent.click(screen.getByRole("button", { name: "Add person" }));
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toBe("We could not add this person. Please try again.");
  });
});

describe("the family on the profile page", () => {
  it("lists people, edits in a sheet, and removes after a confirmation", async () => {
    mocks.updatePerson.mockResolvedValue({ ...papa, displayName: "Papa ji" });
    mocks.removePerson.mockResolvedValue(undefined);
    render(<FamilyManager />);
    expect(await screen.findByText("Papa")).toBeTruthy();
    await userEvent.click(screen.getAllByRole("button", { name: "Edit" })[1]!);
    const input = await screen.findByLabelText(/Name/);
    await userEvent.clear(input);
    await userEvent.type(input, "Papa ji");
    await userEvent.click(screen.getByRole("button", { name: "Save" }));
    await waitFor(() => expect(mocks.updatePerson).toHaveBeenCalledWith("p-papa", expect.objectContaining({ displayName: "Papa ji" })));
    await userEvent.click(screen.getByRole("button", { name: "Remove" }));
    expect(mocks.removePerson).not.toHaveBeenCalled();
    await userEvent.click(screen.getByRole("button", { name: "Yes, remove" }));
    await waitFor(() => expect(mocks.removePerson).toHaveBeenCalledWith("p-papa"));
  });
});

describe("Hindi and Hinglish", () => {
  it("every family string has Hindi and Hinglish text with the same placeholders", () => {
    for (const [key, entry] of Object.entries(FAMILY)) {
      const names = entry.en.match(/\{\w+\}/g) ?? [];
      for (const lang of ["hi", "hinglish"] as const) {
        expect(entry[lang].length, `${key} ${lang}`).toBeGreaterThan(0);
        for (const n of names) expect(entry[lang], `${key} ${lang}`).toContain(n);
      }
    }
    expect(tf("family.forName", { name: "Papa" }, "hi")).toBe("Papa के लिए");
    expect(tf("family.forName", { name: "Papa" }, "hinglish")).toBe("Papa ke liye");
    expect(tf("family.nope", {}, "hi")).toBe("family.nope");
  });
});
