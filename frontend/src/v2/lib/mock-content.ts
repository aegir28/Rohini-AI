/** Synthetic, hand-written content for the in-browser demo. Every person, value and answer here is fictional. */
import { askKind, DECLINED_TEXT } from "./ask-kind";
import { PARTIAL_BANNER } from "./constants";
import type { SummarySource } from "./schemas";
import { broadScreen, urgentReply } from "./urgent";

export interface MockSummaryLine {
  text: string;
  source: SummarySource;
}

export interface MockReportBody {
  title: string;
  summary: MockSummaryLine[];
  questionsCurrentDoctor: string[];
  questionsSecondOpinion: string[];
  partialNote: string | null;
}

type Variant = "cardio" | "thyroid" | "sugar";

export function pickVariant(story: string): Variant {
  return /thyroid|tired|fatigue/i.test(story) ? "thyroid" : /sugar|diabet|hba1c|glucose/i.test(story) ? "sugar" : "cardio";
}

const TITLES: Record<Variant, string> = {
  cardio: "Chest tightness and your recent blood tests",
  thyroid: "Tiredness and your thyroid follow-up",
  sugar: "Rising blood sugar and your family history",
};

/** Each line is tagged with where it comes from. The wording of the documents lines is marked "(sample)": the demo has read nothing. */
const SUMMARY: Record<Variant, MockSummaryLine[]> = {
  cardio: [
    { source: "you", text: "You described tightness in your chest when you climb stairs, and said you have a recent prescription, an ECG photo and blood tests (sample)." },
    { source: "documents", text: "Three things stand out in the sample blood tests. Your LDL cholesterol and your average blood sugar (HbA1c) have both crept up over the last year, and your haemoglobin has slowly come down (sample)." },
    { source: "interpretation", text: "Chest tightness on exertion should be looked at by a doctor soon. If it comes on at rest, lasts more than a few minutes, or comes with sweating, breathlessness or pain spreading to the arm or jaw, call 112 or 108 now. The blood-test changes below are worth raising at the same visit." },
  ],
  thyroid: [
    { source: "you", text: "You told us you have felt tired for months and have thyroid results." },
    { source: "documents", text: "Your thyroid marker (TSH) sits inside the usual range and has been steady across your sample tests (sample)." },
    { source: "interpretation", text: "A TSH in the usual range makes the thyroid a less likely explanation, but it cannot rule out other causes. Please ask your doctor." },
    { source: "interpretation", text: "Tiredness has many possible causes. Your records do not include the tests that would help separate them, so the questions below are a good place to start with your doctor." },
  ],
  sugar: [
    { source: "you", text: "You told us your father has diabetes and your latest check-up shows higher blood sugar than before." },
    { source: "calculated", text: "Your average blood sugar (HbA1c) is above the usual range but below the level generally used to define diabetes, and it has risen across your sample tests (sample)." },
    { source: "interpretation", text: "This is a signal to recheck and to talk to your doctor, not a diagnosis. If you ever feel very thirsty, are passing much more urine than usual, lose weight without trying, or feel unwell with vomiting or breathlessness, get medical help the same day. The questions below are meant to help that conversation." },
  ],
};

const Q_CURRENT: Record<Variant, string[]> = {
  cardio: [
    "Could my chest tightness on stairs be related to my heart, and what test would show it?",
    "My LDL has risen four tests in a row. What target is right for me, and should my treatment change?",
    "Is my HbA1c of 6.1% something to act on now, or to recheck? What would you recheck and when?",
    "Why might my haemoglobin be falling, and should iron studies or B12 be checked?",
    "Which symptoms mean I should seek urgent care rather than wait for my appointment?",
  ],
  thyroid: [
    "My TSH is in range. What else could explain months of tiredness?",
    "Should my haemoglobin, iron, vitamin B12 and vitamin D be checked?",
    "How often should my thyroid be rechecked?",
    "Could my sleep, stress or medicines be contributing?",
  ],
  sugar: [
    "My HbA1c is 6.1%. Should I recheck it, and how soon?",
    "Would a fasting sugar test add anything?",
    "Given my father's diabetes, what should I watch for?",
    "What food and activity changes are most worthwhile for me?",
  ],
};

const Q_SECOND: Record<Variant, string[]> = {
  cardio: [
    "I have the full records of my treatment so far. Based on them, do you agree with the current explanation for my chest tightness on stairs?",
    "Is there any test not yet done, such as a stress test or an echocardiogram, that you would want before deciding on treatment?",
    "My LDL has risen across four tests. Would you set a different target or treatment from my current doctor, and why?",
    "If I wait a few weeks to decide, is there any risk in my case?",
  ],
  thyroid: [
    "Do you agree that my thyroid is a less likely cause of my tiredness, and what else should be ruled out?",
    "Is any test missing from my work-up that you would want first?",
    "Would you change anything about my current plan?",
  ],
  sugar: [
    "Do you agree with a recheck rather than treatment at this stage?",
    "Is anything missing from my work-up that you would check first?",
    "Would you set a different follow-up plan from my current doctor, and why?",
  ],
};

export function makeMockReport(story: string, fileCount: number, partial: boolean): MockReportBody {
  const v = pickVariant(story);
  const echo = story.trim() ? story.trim().slice(0, 200) + (story.trim().length > 200 ? "…" : "") : "";
  const summary = SUMMARY[v].map((l) => ({ ...l }));
  if (echo) summary[0] = { source: "you", text: `You told us: “${echo}” The demo did not read the ${fileCount} document${fileCount === 1 ? "" : "s"} you attached; this report is a sample.` };
  return {
    title: TITLES[v],
    summary,
    questionsCurrentDoctor: Q_CURRENT[v],
    questionsSecondOpinion: Q_SECOND[v],
    partialNote: partial ? PARTIAL_BANNER : null,
  };
}

export const SEED_TITLE_BY_VARIANT = TITLES;

/* ---------- follow-up answers (keyword rules; clearly a demo) ---------- */

export interface MockAnswer {
  text: string;
  topic: string;
  ref?: string;
  urgent?: boolean;
}

/**
 * The urgent words come from the one shared table (lib/urgent.ts: the backend's chat table, English, Hindi and Hinglish).
 * Like the backend, a message that is urgent AND something else gets the urgent text FIRST (callers add it before this answer),
 * and self-harm gets the urgent text and the helpline only.
 */
export function mockUrgentReply(q: string): { text: string; selfHarm: boolean } | null {
  const cat = broadScreen(q);
  return cat ? { text: urgentReply(cat), selfHarm: cat === "self_harm" } : null;
}
/** A request for a diagnosis, or to start / stop / change a medicine, is declined (same rule as the server). */
export const mockDeclined = (q: string): string | null => (askKind(q) ? DECLINED_TEXT : null);

export function mockAnswer(q: string, prevTopic: string | undefined): MockAnswer {
  const s = q.toLowerCase();
  if (/(simpler|simple|easier|plain|layman|eli5|in short|shorter)/.test(s)) {
    const t = prevTopic ?? "report";
    const m: Record<string, string> = {
      ldl: "In simple words: cholesterol is a fatty substance in the blood. LDL is the kind that can slowly build up inside blood vessels. Yours is higher than the usual target and has been rising. Your doctor will decide what to do about it.",
      hba1c: "In simple words: HbA1c is like a three-month average of your blood sugar. Yours is a bit above normal but not in the diabetes range. It is a signal to recheck, not a diagnosis.",
      hb: "In simple words: haemoglobin carries oxygen in your blood. Yours is a little low and has been drifting down. Doctors usually check iron and B12 next.",
      medicine: "In simple words: some medicines change certain test values. Ask your pharmacist to confirm exactly which medicine you take.",
      report: "In simple words: a few blood values moved in the wrong direction over a year. That is worth showing to your doctor soon.",
    };
    return { topic: t, text: m[t] ?? m.report, ref: "Your previous answer" };
  }
  if (/(medicine|medication|tablet|statin|drug|pill|supplement|iron)/.test(s))
    return { topic: "medicine", ref: "Your documents", text: "Medicines can change some test results. For example, a statin usually lowers LDL, and iron supplements can raise haemoglobin over weeks. Please bring your original prescription and ask your doctor or pharmacist. Do not change or stop any medicine on the basis of this report." };
  if (/(ldl|cholesterol|lipid)/.test(s))
    return { topic: "ldl", ref: "Your lab report", text: "Your LDL is 168 mg/dL (sample figure); the usual target on most lab reports is under 100, and lower targets can apply if someone has other heart risk factors. The trend matters too: 142, 151, 160, then 168 over a year. What it means for you, and whether treatment should change, is for your doctor to decide." };
  if (/(hba1c|sugar|glucose|diabet)/.test(s))
    return { topic: "hba1c", ref: "Your lab report", text: "HbA1c reflects your average blood sugar over roughly three months. At 6.1% it sits above the usual range (under 5.7%) and below the level generally used for diabetes (6.5%). A fasting sugar was not in your records, which would help your doctor interpret it." };
  if (/(haemo|hemo|hb|anaemi|anemi|tired)/.test(s))
    return { topic: "hb", ref: "Your lab report", text: "I mentioned haemoglobin because it is 11.4 g/dL, a little under the usual lower limit, and it has fallen at each of the last four tests. Causes are many, and your records do not include iron studies or B12, so I cannot narrow it down." };
  if (/(why did you|why mention|how do you know)/.test(s))
    return { topic: prevTopic ?? "report", ref: "Where it came from", text: "I mention something when it is outside the usual range, when it has changed across your records, or when it connects to something you told me. Each one points back to your own words or a page of a document, so you and your doctor can check it." };
  if (/(doctor|ask|question|discuss|first)/.test(s))
    return { topic: "questions", ref: "Questions for your doctor", text: "If you only have time for three: (1) Could the chest tightness on stairs be heart-related, and what test would check it? (2) My LDL has risen four tests in a row. What target and treatment fit me? (3) Should my haemoglobin and HbA1c be rechecked, and with which tests?" };
  return { topic: "general", text: "I can answer questions about your records, your description and this report. I could not match that to something in your case. Try naming a value, a document or a medicine. Anything about diagnosis or changing treatment is best discussed with your doctor." };
}
