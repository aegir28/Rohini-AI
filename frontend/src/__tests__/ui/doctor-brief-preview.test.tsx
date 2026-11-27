// @vitest-environment jsdom
import { cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { DoctorBriefPreview } from "@/components/visit/doctor-brief-preview";
import { decodeDoctorBrief, type DoctorBrief } from "@/domain/doctor-brief";

afterEach(cleanup);

const BRIEF: DoctorBrief = {
  reason: ["Fever", "Cough"],
  medicines: ["Metformin 500 mg tablet"],
  conditions: ["Type 2 diabetes"],
  allergies: [],
  allergiesNoneKnown: true,
  results: [{ name: "HbA1c", value: "7.9 %", range: "4-5.6 %", date: "12 Mar 2026" }],
  done: ["HbA1c (12 Mar 2026)"],
  pending: ["Follow-up date written: 12 Apr 2026"],
  questions: ["Do I need a chest X-ray?"],
};
const DETAILS = { name: "Asha Test", age: "42", sex: "Female" };
const TICKS = { name: true, age: true, sex: false, phone: false };

function show(over: Partial<Parameters<typeof DoctorBriefPreview>[0]> = {}) {
  const onTick = vi.fn();
  render(<DoctorBriefPreview brief={BRIEF} lang="en" details={DETAILS} ticks={TICKS} onTick={onTick} {...over} />);
  return onTick;
}

describe("This is what the doctor will see", () => {
  it("shows the brief in short blocks, facts as written, with units and the printed range", () => {
    show();
    expect(screen.getByRole("heading", { name: "This is what the doctor will see" })).toBeTruthy();
    expect(screen.getByTestId("brief-reason").textContent).toContain("Fever");
    expect(screen.getByTestId("brief-medicines").textContent).toContain("Metformin 500 mg tablet");
    expect(screen.getByTestId("brief-results").textContent).toContain("HbA1c 7.9 % (printed range 4-5.6 %) · 12 Mar 2026");
    expect(screen.getByTestId("brief-questions").textContent).toContain("Do I need a chest X-ray?");
  });

  it("says None known when the records state no allergy", () => {
    show();
    expect(screen.getByTestId("brief-allergies").textContent).toContain("None known in your records");
  });

  it("lists the allergy the records state instead", () => {
    show({ brief: { ...BRIEF, allergies: ["Penicillin allergy"], allergiesNoneKnown: false } });
    const text = screen.getByTestId("brief-allergies").textContent ?? "";
    expect(text).toContain("Penicillin allergy");
    expect(text).not.toContain("None known");
  });

  it("leaves out an empty block but never the allergies block", () => {
    show({ brief: { ...BRIEF, conditions: [], done: [], pending: [] } });
    expect(screen.queryByTestId("brief-conditions")).toBeNull();
    expect(screen.queryByTestId("brief-done")).toBeNull();
    expect(screen.getByTestId("brief-allergies")).toBeTruthy();
  });

  it("gives each detail field its own tick and reports it", async () => {
    const onTick = show();
    const box = (name: string) => within(screen.getByTestId("brief-details")).getByRole("checkbox", { name }) as HTMLInputElement;
    expect(box("Share Name").checked).toBe(true);
    expect(box("Share Sex").checked).toBe(false);
    await userEvent.click(box("Share Sex"));
    expect(onTick).toHaveBeenCalledWith("sex", true);
    await userEvent.click(box("Share Name"));
    expect(onTick).toHaveBeenCalledWith("name", false);
    expect(screen.getAllByRole("checkbox")).toHaveLength(3); // no phone row unless a phone is given
  });

  it("shows the optional phone with its own tick only when a phone is passed", () => {
    show({ details: { ...DETAILS, phone: "+91 90000 00000" }, ticks: { ...TICKS, phone: true } });
    expect(screen.getByTestId("detail-phone").textContent).toContain("+91 90000 00000");
    expect(screen.getByRole("checkbox", { name: "Share Phone (optional)" })).toBeTruthy();
    expect(screen.getAllByRole("checkbox")).toHaveLength(4);
  });

  it("cannot tick a field that has no value", () => {
    show({ details: { ...DETAILS, age: "" }, ticks: { ...TICKS, age: true } });
    const age = screen.getByRole("checkbox", { name: "Share Age" }) as HTMLInputElement;
    expect(age.disabled).toBe(true);
    expect(age.checked).toBe(false);
    expect(screen.getByTestId("detail-age").textContent).toContain("Not added");
  });

  it("has no links, no source chips and no WhatsApp", () => {
    show();
    const root = screen.getByTestId("doctor-brief-preview");
    expect(root.querySelector("a")).toBeNull();
    expect(root.textContent).not.toMatch(/whatsapp|possible|diagnos/i);
  });

  it("speaks Hindi and Hinglish", () => {
    const { unmount } = render(<DoctorBriefPreview brief={BRIEF} lang="hi" details={DETAILS} ticks={TICKS} onTick={vi.fn()} />);
    expect(screen.getByRole("heading", { name: "डॉक्टर को यह दिखेगा" })).toBeTruthy();
    expect(screen.getByTestId("brief-allergies").textContent).toContain("आपके रिकॉर्ड में कोई नहीं लिखी");
    unmount();
    render(<DoctorBriefPreview brief={BRIEF} lang="hinglish" details={DETAILS} ticks={TICKS} onTick={vi.fn()} />);
    expect(screen.getByRole("heading", { name: "Doctor ko yeh dikhega" })).toBeTruthy();
  });
});

describe("decodeDoctorBrief", () => {
  const wire = {
    reason: [], medicines: ["A 1 mg"], conditions: [], allergies: [], allergies_none_known: true,
    results: [{ name: "CRP", value: "48 mg/L", range: null, date: null }], done: [], pending: [], questions: [],
  };
  it("reads the endpoint's shape", () => {
    const b = decodeDoctorBrief(wire);
    expect(b.allergiesNoneKnown).toBe(true);
    expect(b.results[0]).toEqual({ name: "CRP", value: "48 mg/L", range: undefined, date: undefined });
  });
  it("refuses a field it does not know (for example a possible-conditions list)", () => {
    expect(() => decodeDoctorBrief({ ...wire, possible_conditions: ["x"] })).toThrow();
  });
});
