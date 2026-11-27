import { z } from "zod";

/**
 * The doctor brief: a one-page, factual summary of a finished case (backend: GET /cases/{id}/doctor-brief, behind the
 * flag ADVISORAI_DOCTOR_BRIEF_ENABLED). Only what the records or the patient wrote, as written. It never carries a
 * possible condition, a verdict on a doctor, a source link or advice. `decodeDoctorBrief` reads the wire shape.
 */
export const BriefResultSchema = z.object({
  name: z.string(),
  value: z.string(),
  /** The range as the lab printed it. */
  range: z.string().nullish().transform((v) => v ?? undefined),
  date: z.string().nullish().transform((v) => v ?? undefined),
});
export type BriefResult = z.infer<typeof BriefResultSchema>;

export type DoctorBrief = {
  /** Why the patient is going, in the patient's words. */
  reason: string[];
  /** Name, dose and form, as written. */
  medicines: string[];
  /** Only as the records state them. */
  conditions: string[];
  allergies: string[];
  /** True when the records state no allergy: the screen says "None known" instead of leaving a blank. */
  allergiesNoneKnown: boolean;
  /** Key abnormal results, with the unit and the printed range. */
  results: BriefResult[];
  done: string[];
  pending: string[];
  /** The patient's top questions, most important first. */
  questions: string[];
};

const WireSchema = z.strictObject({
  reason: z.array(z.string()),
  medicines: z.array(z.string()),
  conditions: z.array(z.string()),
  allergies: z.array(z.string()),
  allergies_none_known: z.boolean(),
  results: z.array(BriefResultSchema),
  done: z.array(z.string()),
  pending: z.array(z.string()),
  questions: z.array(z.string()),
});

export function decodeDoctorBrief(wire: unknown): DoctorBrief {
  const { allergies_none_known, ...rest } = WireSchema.parse(wire);
  return { ...rest, allergiesNoneKnown: allergies_none_known };
}
