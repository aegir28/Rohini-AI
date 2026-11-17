// @vitest-environment jsdom
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { mockApi as MockApi } from "@/mocks/mock-api";
import { decodeCodeChecked, decodeCodeRedeemed } from "@/lib/api/http/partners";

// Partner redemption is global to the (mock) account, not scoped to a case: each test needs a fresh module
// instance (a fresh in-memory store), not just a cleared localStorage key.
let mockApi: typeof MockApi;
beforeEach(async () => {
  localStorage.clear();
  vi.resetModules();
  ({ mockApi } = await import("@/mocks/mock-api"));
});

describe("partner/referral codes (mock)", () => {
  it("checking the demo code shows its offer without redeeming it", async () => {
    const checked = await mockApi.checkPartnerCode("demo2026");
    expect(checked).toEqual({ offer: { label: "Rohini AI demo partner", bonusCredits: 3 } });
  });

  it("checking an unknown code returns no offer, not an error (no oracle)", async () => {
    await expect(mockApi.checkPartnerCode("nosuch1")).resolves.toEqual({});
  });

  it("redeeming the demo code grants its bonus once", async () => {
    const redeemed = await mockApi.redeemPartnerCode("DEMO2026");
    expect(redeemed).toEqual({ label: "Rohini AI demo partner", bonusCredits: 3, balance: 4 });
  });

  it("redeeming a second time, any code, is already-used", async () => {
    await mockApi.redeemPartnerCode("demo2026");
    await expect(mockApi.redeemPartnerCode("demo2026")).rejects.toThrow("PARTNER_CODE_ALREADY_USED");
  });

  it("an invalid code is rejected before any redemption is recorded", async () => {
    await expect(mockApi.redeemPartnerCode("bogus")).rejects.toThrow("PARTNER_CODE_INVALID");
    // the failed attempt did not consume this account's one redemption
    const redeemed = await mockApi.redeemPartnerCode("demo2026");
    expect(redeemed.bonusCredits).toBe(3);
  });

  it("once redeemed, checking any code (even the valid one) shows no offer", async () => {
    await mockApi.redeemPartnerCode("demo2026");
    await expect(mockApi.checkPartnerCode("demo2026")).resolves.toEqual({});
  });
});

describe("partner-code wire decode", () => {
  it("decodes an offer", () => {
    expect(decodeCodeChecked({ offer: { label: "Apollo", bonus_credits: 3 } })).toEqual({
      offer: { label: "Apollo", bonusCredits: 3 },
    });
  });

  it("decodes no offer as an empty object", () => {
    expect(decodeCodeChecked({})).toEqual({});
  });

  it("decodes a redeemed code", () => {
    expect(decodeCodeRedeemed({ label: "Apollo", bonus_credits: 3, balance: 4 })).toEqual({
      label: "Apollo",
      bonusCredits: 3,
      balance: 4,
    });
  });

  it("rejects an unknown wire key", () => {
    expect(() => decodeCodeChecked({ offer: { label: "x", bonus_credits: 1, extra: true } })).toThrow();
  });
});
