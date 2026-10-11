/**
 * Case names for the in-browser demo API. Mirrors backend/app/services/case_title.py: a name is built ONLY from words
 * the person wrote, through a fixed vocabulary, so it never carries a name, a date of birth or an unsupported finding;
 * a doubted or negated condition is not stated as a finding; too little information gives the neutral name.
 */
export const NEUTRAL_TITLE = "New Medical Case";
export const MAX_TITLE_CHARS = 80;

const CAUSES: [RegExp, string][] = [
  [/\b(bike|bicycle|cycling|cycle)\b[^.]{0,30}\b(accident|crash|fall|fell)\b|\bfell off (my|a|the) (bike|bicycle)\b/, "Bike Accident"],
  [/\b(motorbike|motorcycle|scooter)\b[^.]{0,30}\b(accident|crash)\b/, "Motorbike Accident"],
  [/\b(car|road|traffic)\b[^.]{0,20}\b(accident|crash|collision)\b/, "Road Accident"],
  [/\b(sport|sports|football|cricket|rugby|basketball|running|gym)\b[^.]{0,30}\b(injury|injured)\b/, "Sports Injury"],
  [/\b(work|workplace|factory)\b[^.]{0,20}\b(accident|injury)\b/, "Work Injury"],
  [/\b(fall|fell|slipped|tripped)\b/, "Fall"],
];
const PARTS: [RegExp, string][] = [
  [/\bfingers?\b/, "Finger"], [/\bthumbs?\b/, "Thumb"], [/\bwrists?\b/, "Wrist"], [/\bhands?\b/, "Hand"],
  [/\belbows?\b/, "Elbow"], [/\bshoulders?\b/, "Shoulder"], [/\barms?\b/, "Arm"], [/\bknees?\b/, "Knee"],
  [/\bankles?\b/, "Ankle"], [/\b(foot|feet)\b/, "Foot"], [/\btoes?\b/, "Toe"], [/\bhips?\b/, "Hip"],
  [/\blegs?\b/, "Leg"], [/\b(back|spine)\b/, "Back"], [/\bneck\b/, "Neck"], [/\bribs?\b/, "Rib"],
  [/\bchest\b/, "Chest"], [/\bhead\b/, "Head"], [/\bskin\b/, "Skin"],
];
const CONDITIONS: [RegExp, string][] = [
  [/\b(fracture[ds]?|broken|broke)\b/, "Fracture"], [/\b(sprain(ed)?|strain(ed)?)\b/, "Sprain"],
  [/\b(wound|cut|laceration)\b/, "Wound"], [/\bburns?\b/, "Burn"], [/\bdiabet\w*\b/, "Diabetes"],
  [/\b(blood pressure|hypertension)\b/, "Blood Pressure"], [/\bcholesterol\b/, "Cholesterol"],
  [/\bthyroid\b/, "Thyroid"], [/\basthma\b/, "Asthma"], [/\b(rash|eczema)\b/, "Skin Rash"],
  [/\binfection\b/, "Infection"], [/\bheadaches?\b|\bmigraines?\b/, "Headache"], [/\bkidney\b/, "Kidney"],
  [/\bpregnan\w*\b/, "Pregnancy"],
];
const WITH_PART = new Set(["Fracture", "Sprain", "Wound", "Burn", "Infection", "Skin Rash"]);
const SYMPTOMS = /\b(pain|painful|ache|aching|sore|swelling|swollen|numb|numbness|stiff|stiffness)\b/;
const DOUBT =
  /\b(no|not|without|never|ruled out|rule out|isn'?t|wasn'?t|doesn'?t|don'?t)\b|\b(worried|worry|suspect\w*|might|maybe|possibl\w*|perhaps|think|thought|wonder\w*|fear\w*|could)\b/;
const FOLLOW_UP = /\b(follow[- ]?up|check[- ]?up|review|after (the )?(cast|surgery|operation)|healing|recovery)\b/;
const SECOND_OPINION = /\bsecond opinion\b/;
const GENERIC_INTENTS = new Set(["my case", "other", "new case", "case", "something else", ""]);

function first(table: [RegExp, string][], text: string): [string, number] | null {
  for (const [re, label] of table) {
    const m = re.exec(text);
    if (m) return [label, m.index];
  }
  return null;
}
const hedged = (text: string, at: number) => DOUBT.test(text.slice(Math.max(0, at - 40), at).split(/\s+/).filter(Boolean).slice(-4).join(" "));

export function suggestTitle(concern: string, intent?: string): string {
  const text = `${concern} ${intent ?? ""}`.toLowerCase().split(/\s+/).filter(Boolean).join(" ");
  const cause = first(CAUSES, text);
  const part = first(PARTS, text);
  const condition = first(CONDITIONS, text);
  let subject = "";
  if (condition && !hedged(text, condition[1])) {
    subject = part && WITH_PART.has(condition[0]) ? `${part[0]} ${condition[0]}` : condition[0];
  } else if (part || condition) {
    const label = (part ?? condition)![0];
    subject = part && SYMPTOMS.test(text) ? `${label} Pain` : `${label} Concern`;
  }
  const follow = subject && FOLLOW_UP.test(text) ? " Follow-up" : "";
  let title: string;
  if (cause && subject) title = `${cause[0]} — ${subject}${follow}`;
  else if (cause) title = `${cause[0]}${FOLLOW_UP.test(text) ? " Follow-up" : ""}`;
  else if (subject) title = `${subject}${follow}`;
  else if (SECOND_OPINION.test(text)) title = "Second Opinion";
  else {
    const label = (intent ?? "").split(/\s+/).filter(Boolean).join(" ");
    if (GENERIC_INTENTS.has(label.toLowerCase()) || label.length > 40) return NEUTRAL_TITLE;
    title = label;
  }
  return title.slice(0, MAX_TITLE_CHARS).trim();
}

/** A person's own name for a case: control characters out, spaces collapsed, length bounded. */
export function cleanTitle(raw: string): string {
  return raw.replace(/[\x00-\x1f\x7f]/g, " ").split(/\s+/).filter(Boolean).join(" ").slice(0, MAX_TITLE_CHARS).trim();
}

const norm = (s: string) => s.toLowerCase().split(/\s+/).filter(Boolean).join(" ");

/** The title, distinguishable from the person's other cases: add the date, then the code, only when needed. */
export function distinctTitle(title: string, taken: readonly string[], created: Date, code: string): string {
  const seen = new Set(taken.map(norm));
  if (!seen.has(norm(title))) return title;
  const day = `${created.getDate()} ${created.toLocaleString("en-GB", { month: "short" })}`;
  const dated = `${title} (${day})`;
  return seen.has(norm(dated)) ? `${title} (${day}, ${code})` : dated;
}
