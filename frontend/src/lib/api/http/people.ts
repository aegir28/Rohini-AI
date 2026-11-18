import { z } from "zod";
import { HealthBookSchema, OtherRelationSchema, PeopleListSchema, PersonPatchSchema, PersonSchema, PregnancySchema, RelationSchema, SexSchema } from "@/domain/schemas";
import type { HealthBook, NewPersonInput, PeopleList, Person, PersonPatch } from "@/domain/types";

/**
 * Wire <-> domain for /people (family members). The wire is snake_case and STRICT, like every other resource: a key the
 * backend should not send fails the parse here instead of being dropped. Optional means ABSENT, never null.
 */
const Iso = z.string().regex(/^\d{4}-\d{2}-\d{2}/);

export const PersonWireSchema = z.strictObject({
  id: z.string().min(1),
  display_name: z.string().min(1),
  relation: RelationSchema,
  is_self: z.boolean(),
  created_at: Iso,
  sex: SexSchema.optional(),
  date_of_birth: z.string().optional(),
  age_years: z.number().int().min(0).max(120).optional(),
  age_months: z.number().int().min(0).max(11).optional(),
  pregnancy_status: PregnancySchema.optional(),
  consent_basis: z.enum(["permission", "guardian"]).optional(),
  consented_at: z.string().optional(),
});

export const PeopleListWireSchema = z.strictObject({
  people: z.array(PersonWireSchema),
  max_others: z.number().int().min(0),
  slots_left: z.number().int().min(0),
});

const TrendWire = z.strictObject({
  name: z.string().min(1),
  unit: z.string().optional(),
  range: z.strictObject({ low: z.number().optional(), high: z.number().optional() }).optional(),
  points: z.array(
    z.strictObject({ date: z.string(), value: z.number(), status: z.enum(["normal", "low", "high", "no_range", "not_classifiable"]), case_id: z.string().min(1) }),
  ),
  change: z.strictObject({ absolute: z.number(), percent: z.number().optional() }),
  versus_printed_range: z.enum(["inside", "closer", "further", "same"]).optional(),
  summary: z.string().min(1),
});

export const HealthBookWireSchema = z.strictObject({
  reports_used: z.number().int().min(0),
  since: z.string().optional(),
  trends: z.array(TrendWire),
  history: z.array(z.strictObject({ date: z.string(), label: z.string().min(1), kind: z.enum(["event", "imaging", "test", "medicine", "symptom"]), case_id: z.string().min(1) })),
  medicines: z.array(z.strictObject({ name: z.string().min(1), case_id: z.string().min(1), seen_on: z.string(), frequency: z.string().optional() })),
  pending_tests: z.array(z.strictObject({ text: z.string().min(1), case_id: z.string().min(1) })),
  to_ask: z.array(z.strictObject({ case_id: z.string().min(1), title: z.string().min(1), open: z.number().int().min(1), total: z.number().int().min(1) })),
  to_collect: z.array(z.strictObject({ text: z.string().min(1), kind: z.enum(["result", "prescription", "images", "report"]), case_id: z.string().min(1) })),
});

export function decodeHealthBook(wire: unknown): HealthBook {
  const w = HealthBookWireSchema.parse(wire);
  return HealthBookSchema.parse({
    reportsUsed: w.reports_used,
    since: w.since,
    trends: w.trends.map((s) => ({
      name: s.name,
      unit: s.unit,
      range: s.range,
      points: s.points.map((p) => ({ date: p.date, value: p.value, status: p.status, caseId: p.case_id })),
      change: s.change,
      versusPrintedRange: s.versus_printed_range,
      summary: s.summary,
    })),
    history: w.history.map((h) => ({ date: h.date, label: h.label, kind: h.kind, caseId: h.case_id })),
    medicines: w.medicines.map((m) => ({ name: m.name, caseId: m.case_id, seenOn: m.seen_on, frequency: m.frequency })),
    pendingTests: w.pending_tests.map((t) => ({ text: t.text, caseId: t.case_id })),
    toAsk: w.to_ask.map((q) => ({ caseId: q.case_id, title: q.title, open: q.open, total: q.total })),
    toCollect: w.to_collect.map((r) => ({ text: r.text, kind: r.kind, caseId: r.case_id })),
  });
}

export function decodePerson(wire: unknown): Person {
  const w = PersonWireSchema.parse(wire);
  return PersonSchema.parse({
    id: w.id,
    displayName: w.display_name,
    relation: w.relation,
    isSelf: w.is_self,
    createdAt: w.created_at,
    sex: w.sex,
    dateOfBirth: w.date_of_birth,
    ageYears: w.age_years,
    ageMonths: w.age_months,
    pregnancyStatus: w.pregnancy_status,
    consentBasis: w.consent_basis,
    consentedAt: w.consented_at,
  });
}

export function decodePeople(wire: unknown): PeopleList {
  const w = PeopleListWireSchema.parse(wire);
  return PeopleListSchema.parse({ people: w.people.map(decodePerson), maxOthers: w.max_others, slotsLeft: w.slots_left });
}

export function encodeNewPerson(input: NewPersonInput): Record<string, unknown> {
  const body: Record<string, unknown> = {
    display_name: input.displayName.trim(),
    relation: OtherRelationSchema.parse(input.relation),
    sex: input.sex,
    // The tick: only ever sent as true; the server derives permission or guardianship from the person's age.
    consent: { accepted: true, version: input.consentVersion },
  };
  if (input.dateOfBirth) body.date_of_birth = input.dateOfBirth;
  else {
    if (input.ageYears !== undefined) body.age_years = input.ageYears;
    if (input.ageMonths !== undefined) body.age_months = input.ageMonths;
  }
  if (input.pregnancyStatus) body.pregnancy_status = input.pregnancyStatus;
  return body;
}

export function encodePersonPatch(input: PersonPatch): Record<string, unknown> {
  const p = PersonPatchSchema.parse(input);
  const body: Record<string, unknown> = {};
  if (p.displayName !== undefined) body.display_name = p.displayName.trim();
  if (p.sex !== undefined) body.sex = p.sex;
  if (p.dateOfBirth !== undefined) body.date_of_birth = p.dateOfBirth;
  else if (p.ageYears !== undefined) {
    body.age_years = p.ageYears;
    if (p.ageMonths !== undefined) body.age_months = p.ageMonths;
  }
  if (p.pregnancyStatus !== undefined) body.pregnancy_status = p.pregnancyStatus;
  return body;
}
