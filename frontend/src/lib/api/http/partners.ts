import { z } from "zod";
import type { CodeChecked, CodeRedeemed, NearbyPartner } from "@/domain/partners";

/**
 * Wire <-> domain for partner/referral codes. The wire is snake_case and strict, like every other resource.
 * Optional means ABSENT, never null.
 */
export const PartnerOfferWireSchema = z.strictObject({
  label: z.string().min(1),
  bonus_credits: z.number().int().min(0),
});

export const CodeCheckedWireSchema = z.strictObject({
  offer: PartnerOfferWireSchema.optional(),
});

export const CodeRedeemedWireSchema = z.strictObject({
  label: z.string().min(1),
  bonus_credits: z.number().int().min(0),
  balance: z.number().int().min(0),
});

export function decodeCodeChecked(wire: unknown): CodeChecked {
  const w = CodeCheckedWireSchema.parse(wire);
  return w.offer ? { offer: { label: w.offer.label, bonusCredits: w.offer.bonus_credits } } : {};
}

export function decodeCodeRedeemed(wire: unknown): CodeRedeemed {
  const w = CodeRedeemedWireSchema.parse(wire);
  return { label: w.label, bonusCredits: w.bonus_credits, balance: w.balance };
}

export const NearbyPartnerWireSchema = z.strictObject({
  id: z.string().min(1),
  code: z.string().min(1),
  label: z.string().min(1),
  kind: z.enum(["hospital", "clinic", "lab", "doctor"]),
  city: z.string().optional(),
  specialty: z.string().optional(),
  phone: z.string().optional(),
  booking_url: z.string().optional(),
  address: z.string().optional(),
  // Visit Flow v2: the server no longer returns it to patients and nothing uses it. Accepted if an older server still sends it.
  featured: z.boolean().optional(),
  distance_km: z.number().min(0),
});

export function decodeNearbyPartner(wire: unknown): NearbyPartner {
  const w = NearbyPartnerWireSchema.parse(wire);
  return {
    id: w.id,
    code: w.code,
    label: w.label,
    kind: w.kind,
    city: w.city,
    specialty: w.specialty,
    phone: w.phone,
    bookingUrl: w.booking_url,
    address: w.address,
    featured: w.featured ?? false,
    distanceKm: w.distance_km,
  };
}
