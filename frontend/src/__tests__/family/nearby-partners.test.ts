// @vitest-environment jsdom
import { afterEach, describe, expect, it } from "vitest";
import { mockApi } from "@/mocks/mock-api";
import { decodeNearbyPartner } from "@/lib/api/http/partners";
import { NEARBY } from "@/i18n/nearby-text";

afterEach(() => {
  localStorage.clear();
});

describe("nearby partner discovery (mock)", () => {
  it("returns tied-up partners within the radius, featured first", async () => {
    // Narayana Health City (the seeded featured partner) sits at 12.8151, 77.6479.
    const results = await mockApi.getNearbyPartners(12.8151, 77.6479, 25);
    expect(results.length).toBeGreaterThan(0);
    expect(results[0].featured).toBe(true);
    for (let i = 1; i < results.length; i++) {
      expect(results[i - 1].distanceKm).toBeLessThanOrEqual(results[i].distanceKm + 0.0001);
    }
  });

  it("excludes partners outside the given radius", async () => {
    const wide = await mockApi.getNearbyPartners(12.8151, 77.6479, 1000);
    const tight = await mockApi.getNearbyPartners(12.8151, 77.6479, 0.001);
    expect(tight.length).toBeLessThan(wide.length);
  });

  it("a point far from every partner returns an empty list, not an error", async () => {
    // Mumbai: far enough from the Bengaluru-area seed data to clear a 25km radius.
    await expect(mockApi.getNearbyPartners(19.076, 72.8777, 25)).resolves.toEqual([]);
  });

  it("recording a lead does not throw for an unknown partner id", async () => {
    await expect(mockApi.recordPartnerLead("not-a-real-partner", "viewed")).resolves.toBeUndefined();
  });
});

describe("nearby partner wire decode", () => {
  it("decodes a full partner", () => {
    expect(
      decodeNearbyPartner({
        id: "p1",
        code: "APOLLOBGLR",
        label: "Apollo",
        kind: "hospital",
        city: "Bengaluru",
        specialty: "Cardiology",
        phone: "+91 9900011122",
        booking_url: "https://apollo.example.com/book",
        featured: true,
        distance_km: 4.2,
      }),
    ).toEqual({
      id: "p1",
      code: "APOLLOBGLR",
      label: "Apollo",
      kind: "hospital",
      city: "Bengaluru",
      specialty: "Cardiology",
      phone: "+91 9900011122",
      bookingUrl: "https://apollo.example.com/book",
      featured: true,
      distanceKm: 4.2,
    });
  });

  it("decodes a partner with only the required fields", () => {
    expect(
      decodeNearbyPartner({ id: "p2", code: "LABONE", label: "Lab One", kind: "lab", featured: false, distance_km: 1 }),
    ).toEqual({
      id: "p2",
      code: "LABONE",
      label: "Lab One",
      kind: "lab",
      city: undefined,
      specialty: undefined,
      phone: undefined,
      bookingUrl: undefined,
      featured: false,
      distanceKm: 1,
    });
  });

  it("rejects an unknown wire key", () => {
    expect(() => decodeNearbyPartner({ id: "p3", code: "X", label: "X", kind: "clinic", featured: false, distance_km: 1, extra: true })).toThrow();
  });
});

describe("the words", () => {
  it("every line exists in all three languages", () => {
    for (const [key, entry] of Object.entries(NEARBY)) {
      expect(entry.en, key).toBeTruthy();
      expect(entry.hi, key).toBeTruthy();
      expect(entry.hinglish, key).toBeTruthy();
    }
  });
});
