/**
 * Staff-only English text: the old 1.x labels that name internal parts (specialists, perspectives, reviews). They are
 * kept apart from `en.ts` because `en.ts` is loaded by every patient page, and `npm run check:bundle` fails the build
 * when a patient page's JavaScript contains such a word. Only operator pages ((ops)/admin) may import this file.
 */
export const staffEn = {
  "kind.interpretation.long": "A reasoned view from a specialist perspective. Not a fact from your records.",
  "flag.disagreement.long": "Specialist perspectives differ. Both are kept and shown.",
  "report.s7": "What the specialist reviews found",
  "run.s6": "Choosing the right specialist perspectives",
  "run.s7": "Reviewing from each specialist view",
  "run.s8": "Comparing the perspectives",
  "cards.viewpoints": "Specialist viewpoints",
  "cards.noViewpoints": "No specialist viewpoints were needed for this case.",
  "sr.perspectives": "Several medical perspectives looked at your case separately. We show what they found and how many finished, not a paragraph for each one.",
  "sr.whichPersp": "Which perspectives",
  "an.perspBody": "We looked at your case from several medical perspectives.",
  "persp.intro": "We looked at your case from several medical perspectives. Open any one to read it. They are kept separate, so differences stay visible.",
  "persp.why": "Why these perspectives?",
  "sum.rubric": "A weighted rubric, not a vote. How many perspectives agree is only ever used to break a tie.",
  "acr.packs": "Specialist packs",
  "aacc.specialists": "Specialists",
  "aacc.noneFlagged": "No specialist is flagged.",
  "kfb.completed": "specialist reviews completed.",
  "cards.lookedOne": "1 specialist looked at your case from their own angle:",
  "cards.lookedMany": "{n} specialists looked at your case from their own angle:",
  "grp.persp": "Specialist perspectives",
  "sec.specialists": "What did the specialists say?",
  "diff.none": "We didn’t find areas where the perspectives disagree.",
  "dl.note.placeholder": "Label for yourself, e.g. \"Dr Mehta - cardiologist\" (the doctor never sees this)",
  "land.perspectives": "AI specialist perspectives, chosen for your case, read your records. A separate AI step brings them together. No doctor has reviewed your report.",
  "kfb.completedN": "{c} of {a} specialist reviews completed.",
  "aacc.specLine": "Right specialist for the case: recall {recall}, precision {precision} over {cases} gold cases. A specialist below {min} precision is flagged.",
  "print.specialists": "Specialist findings ({n})",
  "rsc.specTitle": "Specialist reviews: {c} of {a} completed",
  "rsc.interimTitle": "AI summary reviewer compared with {n} specialist findings",
} as const;

export type StaffKey = keyof typeof staffEn;

/** A staff label, English only, with `{vars}` filled in. */
export function ts(key: StaffKey, vars: Record<string, string | number> = {}): string {
  return staffEn[key].replace(/\{(\w+)\}/g, (_, name: string) => String(vars[name] ?? `{${name}}`));
}
