import { z } from "zod";
import type { HttpClient } from "./client";

/** GET /api/v1/me and POST /api/v1/me/consent: the signed-in user's own profile. Strict wire shape. */
export const MeWireSchema = z.strictObject({
  user_id: z.string().min(1),
  display_name: z.string().optional(),
  locale: z.string(),
  consented_at: z.string().optional(),
  consent_version: z.string().optional(),
  patient_age_years: z.number().int().min(0).max(120).optional(),
  patient_age_months: z.number().int().min(0).max(11).optional(),
  patient_age_group: z.string().optional(),
  patient_sex: z.string().optional(),
  data_mode: z.literal("synthetic_only"),
});

export interface Me {
  userId: string;
  displayName: string | null;
  locale: string;
  consentedAt: string | null;
  consentVersion: string | null;
  patientAgeYears: number | null;
  patientAgeMonths: number | null;
  patientAgeGroup: string | null;
  patientSex: string | null;
}

export function decodeMe(wire: unknown): Me {
  const w = MeWireSchema.parse(wire);
  return {
    userId: w.user_id,
    displayName: w.display_name ?? null,
    locale: w.locale,
    consentedAt: w.consented_at ?? null,
    consentVersion: w.consent_version ?? null,
    patientAgeYears: w.patient_age_years ?? null,
    patientAgeMonths: w.patient_age_months ?? null,
    patientAgeGroup: w.patient_age_group ?? null,
    patientSex: w.patient_sex ?? null,
  };
}

export async function fetchMe(client: HttpClient, timeoutMs?: number): Promise<Me> {
  return decodeMe(await client.request("GET", "/me", timeoutMs ? { timeoutMs } : {}));
}

export async function postConsent(client: HttpClient, version: string): Promise<Me> {
  return decodeMe(await client.request("POST", "/me/consent", { body: { version } }));
}

export async function updatePatientProfile(client: HttpClient, input: { patientAgeYears?: number; patientAgeMonths?: number; patientAgeGroup?: string; patientSex?: string }): Promise<Me> {
  return decodeMe(await client.request("PUT", "/me/patient-profile", { body: { patient_age_years: input.patientAgeYears ?? null, patient_age_months: input.patientAgeMonths ?? null, patient_age_group: input.patientAgeGroup ?? null, patient_sex: input.patientSex ?? null } }));
}
