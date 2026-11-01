// @vitest-environment jsdom
import { cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { PlanCards } from "@/components/credits/plan-cards";
import type { CreditPack } from "@/domain/types";

afterEach(cleanup);

const PACKS: CreditPack[] = [
  { id: "pack_1", credits: 1, label: "Single", prices: { INR: 19900, USD: 199 } },
  { id: "pack_5", credits: 5, label: "Family", prices: { INR: 79900, USD: 799 } },
  { id: "pack_20", credits: 20, label: "Care", prices: { INR: 249900, USD: 2499 } },
];
const card = (id: string) => within(screen.getByTestId(id));

describe("the four plan cards", () => {
  it("shows Free, Single, Family and Care in that order, each with its tagline", () => {
    render(<PlanCards packs={PACKS} currency="INR" lang="en" onBuy={() => {}} buyLabel="Buy" />);
    const cards = within(screen.getByTestId("plan-cards")).getAllByRole("article");
    expect(cards).toHaveLength(4);
    expect(cards.map((c) => within(c).getByRole("heading").textContent)).toEqual(["Free", "Single", "Family", "Care"]);
    expect(card("plan-free").getByText("Try Rohini AI")).toBeTruthy();
    expect(card("plan-pack_1").getByText("For one check-up")).toBeTruthy();
    expect(card("plan-pack_5").getByText("For your family")).toBeTruthy();
    expect(card("plan-pack_20").getByText("For ongoing care")).toBeTruthy();
  });

  it("India: exact rupee prices, reports, and the per-report line", () => {
    render(<PlanCards packs={PACKS} currency="INR" lang="en" onBuy={() => {}} buyLabel="Buy" />);
    expect(card("plan-free").getByText("₹0")).toBeTruthy();
    expect(card("plan-free").getByText("1 report on signup")).toBeTruthy();
    expect(card("plan-pack_1").getByText("₹199")).toBeTruthy();
    expect(card("plan-pack_1").getByText("1 report")).toBeTruthy();
    expect(card("plan-pack_1").getByText("₹199 per report")).toBeTruthy(); // every paid plan shows its per-report price
    expect(card("plan-pack_5").getByText("₹799")).toBeTruthy();
    expect(card("plan-pack_5").getByText("5 reports")).toBeTruthy();
    expect(card("plan-pack_5").getByText("₹160 per report")).toBeTruthy();
    expect(card("plan-pack_20").getByText("₹2,499")).toBeTruthy();
    expect(card("plan-pack_20").getByText("20 reports")).toBeTruthy();
    expect(card("plan-pack_20").getByText("₹125 per report")).toBeTruthy();
  });

  it("international: exact dollar prices and no rupee sign or GST wording anywhere", () => {
    const { container } = render(<PlanCards packs={PACKS} currency="USD" lang="en" onBuy={() => {}} buyLabel="Buy" />);
    expect(card("plan-free").getByText("$0")).toBeTruthy();
    expect(card("plan-pack_1").getByText("$1.99")).toBeTruthy();
    expect(card("plan-pack_5").getByText("$7.99")).toBeTruthy();
    expect(card("plan-pack_5").getByText("$1.60 per report")).toBeTruthy();
    expect(card("plan-pack_20").getByText("$24.99")).toBeTruthy();
    expect(card("plan-pack_20").getByText("$1.25 per report")).toBeTruthy();
    expect(container.textContent).not.toMatch(/₹|GST/);
  });

  it("says one-time payment under each paid price, and never subscription or monthly", () => {
    const { container } = render(<PlanCards packs={PACKS} currency="INR" lang="en" onBuy={() => {}} buyLabel="Buy" />);
    for (const id of ["plan-pack_1", "plan-pack_5", "plan-pack_20"]) expect(card(id).getByText("One-time payment")).toBeTruthy();
    expect(card("plan-free").queryByText("One-time payment")).toBeNull();
    expect(container.textContent).not.toMatch(/subscri|monthly|per month|\/mo/i);
  });

  it("marks only the Family card Most popular", () => {
    render(<PlanCards packs={PACKS} currency="INR" lang="en" onBuy={() => {}} buyLabel="Buy" />);
    expect(screen.getAllByText("Most popular")).toHaveLength(1);
    expect(card("plan-pack_5").getByText("Most popular")).toBeTruthy();
  });

  it("has a Buy button on each paid plan only, and the Free card says Included", async () => {
    const onBuy = vi.fn();
    render(<PlanCards packs={PACKS} currency="INR" lang="en" onBuy={onBuy} buyLabel="Buy" />);
    expect(screen.getAllByRole("button", { name: /^Buy / })).toHaveLength(3);
    const included = card("plan-free").getByRole("button", { name: "Included" }) as HTMLButtonElement;
    expect(included.disabled).toBe(true);
    await userEvent.setup().click(screen.getByRole("button", { name: "Buy Family" }));
    expect(onBuy).toHaveBeenCalledWith("pack_5");
  });

  it("disables the Buy buttons while a payment is in progress", () => {
    render(<PlanCards packs={PACKS} currency="INR" lang="en" onBuy={() => {}} buyLabel="Buy" disabled />);
    for (const b of screen.getAllByRole("button", { name: /^Buy / })) expect((b as HTMLButtonElement).disabled).toBe(true);
  });

  it("is information only without onBuy: no Buy button and no link at all", () => {
    render(<PlanCards packs={PACKS} currency="INR" lang="en" />);
    expect(screen.queryAllByRole("button", { name: /buy/i })).toHaveLength(0);
    expect(screen.queryAllByRole("link")).toHaveLength(0);
    expect(card("plan-pack_5").getByText("₹799")).toBeTruthy(); // the plans and prices are still shown
  });

  it("stacks on a phone and goes to four in a row only when there is room (container queries)", () => {
    render(<PlanCards packs={PACKS} currency="INR" lang="en" />);
    const grid = screen.getByTestId("plan-cards");
    expect(grid.className).toContain("grid");
    expect(grid.className).toContain("@3xl:grid-cols-4");
    expect(grid.className).not.toMatch(/(^| )grid-cols-/); // one column by default
  });

  it("shows a plan the server added later under the server's own label", () => {
    const extra: CreditPack = { id: "pack_50", credits: 50, label: "Clinic", prices: { INR: 299900, USD: 14999 } };
    render(<PlanCards packs={[...PACKS, extra]} currency="USD" lang="en" onBuy={() => {}} buyLabel="Buy" />);
    expect(card("plan-pack_50").getByRole("heading").textContent).toBe("Clinic");
    expect(card("plan-pack_50").getByText("$149.99")).toBeTruthy();
    expect(card("plan-pack_50").getByText("50 reports")).toBeTruthy();
  });
});

describe("the words", () => {
  it.each(["en", "hi", "hinglish"] as const)("never say credit in %s", (lang) => {
    const { container } = render(<PlanCards packs={PACKS} currency="INR" lang={lang} onBuy={() => {}} buyLabel="Buy" />);
    expect(container.textContent).not.toMatch(/credit|क्रेडिट/i);
  });

  it("are in Hindi when the screen language is Hindi, with the same prices", () => {
    const { container } = render(<PlanCards packs={PACKS} currency="INR" lang="hi" onBuy={() => {}} buyLabel="खरीदें" />);
    expect(card("plan-pack_5").getByText("फ़ैमिली")).toBeTruthy();
    expect(card("plan-pack_5").getByText("सबसे लोकप्रिय")).toBeTruthy();
    expect(card("plan-pack_5").getByText("5 रिपोर्ट")).toBeTruthy();
    expect(card("plan-pack_5").getByText("₹160 प्रति रिपोर्ट")).toBeTruthy();
    expect(card("plan-pack_1").getByText("एक बार का भुगतान")).toBeTruthy();
    expect(container.textContent).toContain("₹2,499");
  });

  it("let every card show all of its text (nothing is truncated or clipped)", () => {
    const { container } = render(<PlanCards packs={PACKS} currency="INR" lang="hi" onBuy={() => {}} buyLabel="खरीदें" />);
    const html = container.innerHTML;
    expect(html).not.toMatch(/truncate|line-clamp|text-ellipsis|overflow-hidden/);
  });
});
