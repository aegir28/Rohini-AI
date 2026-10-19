import type { Lang } from "@/domain/case-report";
import { tf } from "@/i18n/family-text";
import { tp } from "@/i18n/profile-text";
import type { NewPersonInput, Person, PersonPatch, Sex } from "@/domain/types";

/**
 * The few details every review needs about a person: age, sex and (only when it applies) pregnancy. Pure rules, no UI:
 * the onboarding screen, the edit sheet and the Settings page all use them.
 */
export type Pregnancy = "pregnant" | "not_pregnant" | "unknown";
/** What the person can pick. "Other" and "Prefer not to say" are both kept as the server's "X". */
export type SexChoice = "F" | "M" | "other" | "none";

export interface Details {
  years: string;
  months: string;
  sex: SexChoice | null;
  pregnancy: Pregnancy | null;
}

export const EMPTY_DETAILS: Details = { years: "", months: "", sex: null, pregnancy: null };

export const sexToWire = (c: SexChoice): Sex => (c === "F" ? "F" : c === "M" ? "M" : "X");
export const sexFromWire = (s: Sex | undefined): SexChoice | null => (s === "F" ? "F" : s === "M" ? "M" : s === "X" ? "other" : null);

export function detailsFromPerson(p: Person | null | undefined): Details {
  if (!p) return EMPTY_DETAILS;
  return {
    years: p.ageYears === undefined ? "" : String(p.ageYears),
    months: p.ageMonths === undefined ? "" : String(p.ageMonths),
    sex: sexFromWire(p.sex),
    pregnancy: p.pregnancyStatus ?? null,
  };
}

/** Whole years typed, or null when it is empty or not a whole number from 0 to 120. */
export function parseYears(raw: string): number | null {
  if (!/^\d{1,3}$/.test(raw.trim())) return null;
  const n = Number(raw);
  return n >= 0 && n <= 120 ? n : null;
}

/** Months are asked only for a child under 2. */
export const needsMonths = (d: Details): boolean => {
  const y = parseYears(d.years);
  return y !== null && y < 2;
};

/** Pregnancy is asked only of a woman or girl of 12 to 55. */
export const needsPregnancy = (d: Details): boolean => {
  const y = parseYears(d.years);
  return d.sex === "F" && y !== null && y >= 12 && y <= 55;
};

export type DetailsProblem = "age" | "months" | "sex" | null;

export function detailsProblem(d: Details): DetailsProblem {
  if (parseYears(d.years) === null) return "age";
  if (needsMonths(d) && d.months !== "" && !/^(\d|1[01])$/.test(d.months.trim())) return "months";
  if (d.sex === null) return "sex";
  return null;
}

/** What to send to change an existing person (the server keeps the age moving on from the day it is told). */
export function detailsToPatch(d: Details): PersonPatch {
  const years = parseYears(d.years) ?? 0;
  return {
    sex: sexToWire(d.sex ?? "none"),
    ageYears: years,
    ageMonths: years < 2 && d.months !== "" ? Number(d.months) : 0,
    ...(needsPregnancy(d) && d.pregnancy ? { pregnancyStatus: d.pregnancy } : {}),
  };
}

/** What to send to add a person. */
export function detailsToNewPerson(d: Details, rest: Pick<NewPersonInput, "displayName" | "relation" | "consentVersion">): NewPersonInput {
  const patch = detailsToPatch(d);
  return {
    ...rest,
    sex: patch.sex ?? "X",
    ageYears: patch.ageYears,
    ...(patch.ageMonths !== undefined && (patch.ageYears ?? 0) < 2 ? { ageMonths: patch.ageMonths } : {}),
    ...(patch.pregnancyStatus ? { pregnancyStatus: patch.pregnancyStatus } : {}),
  };
}

/** A person whose age and sex are both known can be used for a case. */
export const isComplete = (p: Pick<Person, "ageYears" | "sex"> | null | undefined): boolean =>
  !!p && p.ageYears !== undefined && p.sex !== undefined;

/** "Me · 32 · Male": who the case is for, in one line (a person without details reads "Me · add details"). */
export function detailsLine(p: Person, lang: Lang): string {
  const name = p.isSelf ? tf("family.me", {}, lang) : p.displayName;
  if (!isComplete(p)) return `${name} · ${tp("profile.needDetails", {}, lang)}`;
  const years = p.ageYears as number;
  const age = years < 1 && p.ageMonths !== undefined ? tf("family.ageMonthsOld", { n: p.ageMonths }, lang) : String(years);
  const sex = p.sex === "X" ? tp("profile.sex.other", {}, lang) : tp(`profile.sex.${p.sex}`, {}, lang);
  return `${name} · ${age} · ${sex}`;
}
