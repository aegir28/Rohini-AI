// ROHINI AI 2.0 — DESIGN PREVIEW. All people, values and answers below are fictional, hand-written and deterministic.
import type { Case, Doc, Finding, Lab, Profile, Report } from "./types";

export const MAX_PROFILES = 5;
export const QUESTION_LIMIT = 20;
export const POLICY_VERSION = "2.0-preview";
export const CONSENT_VERSION = "C-2026.12";

export const SAMPLE_PROFILES: Profile[] = [
  { id: "p-asha", name: "Asha Verma", age: 42, sex: "Female", hue: 168, owner: true },
  { id: "p-rohan", name: "Rohan Verma", age: 45, sex: "Male", hue: 38 },
  { id: "p-meera", name: "Meera Verma", age: 71, sex: "Female", hue: 330 },
  { id: "p-kabir", name: "Kabir Verma", age: 9, sex: "Male", hue: 205 },
  { id: "p-lata", name: "Lata Iyer", age: 68, sex: "Female", hue: 280 },
];

export const PACKS = [
  { id: "free", name: "Free", reports: 1, price: 0, label: "₹0", note: "Included when you join", sku: "" },
  { id: "single", name: "Single", reports: 1, price: 99, label: "₹99", note: "One report", sku: "rohini_single" },
  { id: "family", name: "Family", reports: 3, price: 499, label: "₹499", note: "₹166 per report · most popular", sku: "rohini_family" },
  { id: "care", name: "Care", reports: 10, price: 1399, label: "₹1,399", note: "₹140 per report", sku: "rohini_care" },
] as const;

/** Patient-facing stages. These describe outcomes, not how the work is done. */
export const STAGES = [
  { title: "Your information has been received", sub: "Everything you shared is safely stored." },
  { title: "Understanding your medical history", sub: "Putting your story and records in order." },
  { title: "Reviewing the medical information", sub: "Reading each document carefully." },
  { title: "Connecting the important findings", sub: "Checking what fits together, and what doesn't." },
  { title: "Preparing your report", sub: "Writing it in plain language." },
] as const;

export const SAMPLE_FILES = [
  { name: "lipid-profile-nov-2026.pdf", size: "412 KB", kind: "pdf" as const },
  { name: "ecg-photo.jpg", size: "1.8 MB", kind: "image" as const },
  { name: "prescription-oct.jpg", size: "2.4 MB", kind: "image" as const },
  { name: "thyroid-panel.pdf", size: "286 KB", kind: "pdf" as const },
  { name: "discharge-summary-2025.pdf", size: "1.1 MB", kind: "pdf" as const },
];

const D = (m: string, y = "2026") => `${m} ${y}`;

const DOCS: Doc[] = [
  { id: "d1", name: "Lipid profile (Nov 2026)", pages: 2, type: "Laboratory report", quality: "clear" },
  { id: "d2", name: "ECG photograph", pages: 1, type: "Photograph", quality: "partly-unclear" },
  { id: "d3", name: "Prescription (Oct 2026)", pages: 1, type: "Photograph", quality: "partly-unclear" },
];

const LABS: Lab[] = [
  { name: "LDL cholesterol", value: 168, unit: "mg/dL", ref: "< 100", flag: "high", history: [142, 151, 160, 168], dates: ["Nov 25", "Mar 26", "Jul 26", "Nov 26"] },
  { name: "HDL cholesterol", value: 41, unit: "mg/dL", ref: "> 50", flag: "low", history: [46, 44, 42, 41], dates: ["Nov 25", "Mar 26", "Jul 26", "Nov 26"] },
  { name: "HbA1c", value: 6.1, unit: "%", ref: "< 5.7", flag: "high", history: [5.7, 5.8, 6.0, 6.1], dates: ["Nov 25", "Mar 26", "Jul 26", "Nov 26"] },
  { name: "TSH", value: 3.2, unit: "mIU/L", ref: "0.4 – 4.0", flag: "ok", history: [3.0, 3.4, 3.1, 3.2], dates: ["Nov 25", "Mar 26", "Jul 26", "Nov 26"] },
  { name: "Haemoglobin", value: 11.4, unit: "g/dL", ref: "12.0 – 15.5", flag: "low", history: [12.6, 12.2, 11.8, 11.4], dates: ["Nov 25", "Mar 26", "Jul 26", "Nov 26"] },
];

const FINDINGS: Finding[] = [
  {
    id: "f1", title: "LDL cholesterol is above the usual target", level: "important",
    plain: "Your LDL (the “bad” cholesterol) is 168 mg/dL. Most labs list under 100 as the target for people with other heart risks. It has risen across four tests.",
    detail: "LDL 168 mg/dL (reference < 100). Prior values 142 → 151 → 160 → 168 mg/dL over twelve months. The direction of change is more informative than a single value.",
    kind: "document", source: { doc: "Lipid profile (Nov 2026)", page: 1, quote: "LDL-C (calculated) 168 mg/dL" },
  },
  {
    id: "f2", title: "Blood sugar markers are drifting upward", level: "important",
    plain: "HbA1c — your average blood sugar over about three months — is 6.1%. This is above the usual range but below the level usually used to define diabetes. Your doctor decides what it means for you.",
    detail: "HbA1c 6.1% (reference < 5.7%). Prior 5.7 → 5.8 → 6.0. A fasting sugar value was not found in the records provided.",
    kind: "document", source: { doc: "Lipid profile (Nov 2026)", page: 2, quote: "HbA1c 6.1 %" },
  },
  {
    id: "f3", title: "Haemoglobin has fallen slowly", level: "notable",
    plain: "Haemoglobin is 11.4 g/dL, a little under the lower limit, and has gone down at each test. Many things can cause this; it is worth asking about.",
    detail: "Hb 12.6 → 12.2 → 11.8 → 11.4 g/dL. Iron studies and B12 are not in the records provided.",
    kind: "calculated", source: { doc: "Lipid profile (Nov 2026)", page: 2 },
  },
  {
    id: "f4", title: "You described chest tightness on climbing stairs", level: "notable",
    plain: "You told us the tightness comes on with effort and settles within a few minutes of rest. We have recorded this as your description — it is not something a document confirmed.",
    detail: "Patient-reported: exertional chest tightness for about six weeks; resolves with rest; no episodes at rest reported.",
    kind: "patient", source: { doc: "Your description", page: 1 },
  },
  {
    id: "f5", title: "The ECG photo is only partly readable", level: "notable",
    plain: "Part of the ECG photograph is blurred, so we have not drawn any conclusion from it. A clearer copy, or the original printout, would help your doctor.",
    detail: "Image quality: lower third of the tracing out of focus; lead labels partly cropped. No measurements were taken.",
    kind: "interpretation", source: { doc: "ECG photograph", page: 1 },
  },
  {
    id: "f6", title: "TSH is within the usual range", level: "normal",
    plain: "Your thyroid marker (TSH) is 3.2 mIU/L, inside the usual range and stable across tests.",
    detail: "TSH 3.0 → 3.4 → 3.1 → 3.2 mIU/L (reference 0.4 – 4.0).",
    kind: "document", source: { doc: "Lipid profile (Nov 2026)", page: 2 },
  },
];

export function makeReport(variant: "cardio" | "thyroid" | "sugar", story = "", fileNames: string[] = [], partial = false): Report {
  const title =
    variant === "cardio" ? "Chest tightness and your recent blood tests" : variant === "thyroid" ? "Tiredness and your thyroid follow-up" : "Rising blood sugar and your family history";
  const docs = fileNames.length
    ? fileNames.map((n, i) => ({ id: `d${i + 1}`, name: n, pages: n.endsWith(".pdf") ? 2 : 1, type: n.endsWith(".pdf") ? "Document" : "Photograph", quality: (partial && i === fileNames.length - 1 ? "partly-unclear" : "clear") as Doc["quality"] }))
    : DOCS;
  const echo = story.trim() ? story.trim().slice(0, 220) + (story.trim().length > 220 ? "…" : "") : "";
  return {
    title,
    summary: [
      echo
        ? `You told us: “${echo}” We read this together with the ${docs.length} document${docs.length === 1 ? "" : "s"} you shared.`
        : "You described tightness in your chest when you climb stairs, and shared your latest blood tests, an ECG photo and a recent prescription.",
      "Three things stand out. Your LDL cholesterol and your average blood sugar (HbA1c) have both crept up over the last year, and your haemoglobin has slowly come down.",
      "None of these is an emergency on its own. Together with the chest tightness you described, they are worth bringing to your doctor soon, with the questions below.",
    ],
    findings: FINDINGS,
    meaning: [
      "A rising LDL and HbA1c can both raise the long-term risk to the heart and blood vessels. Whether that applies to you depends on things only your doctor can weigh — your age, blood pressure, family history and examination.",
      "Chest tightness that appears with effort and eases with rest is something doctors usually want to look at in person. This report cannot tell you what is causing it.",
      "A slowly falling haemoglobin has many possible explanations. The records do not include the tests that would help separate them.",
    ],
    uncertain: [
      "The ECG photograph is partly blurred, so it has not been interpreted.",
      "The prescription photo shows one medicine name we could not read with confidence (“…statin 10”). We have not guessed it.",
      "We do not have your blood pressure, weight or family history.",
    ],
    changes: [
      { label: "LDL cholesterol", before: "142 mg/dL (Nov 2025)", after: "168 mg/dL (Nov 2026)", note: "Up 26 mg/dL in a year" },
      { label: "HbA1c", before: "5.7 % (Nov 2025)", after: "6.1 % (Nov 2026)", note: "Up 0.4 points" },
      { label: "Haemoglobin", before: "12.6 g/dL (Nov 2025)", after: "11.4 g/dL (Nov 2026)", note: "Down 1.2 g/dL" },
    ],
    questions: [
      "Could my chest tightness on stairs be related to my heart, and what test would show it?",
      "My LDL has risen four tests in a row. What target is right for me, and should my treatment change?",
      "Is my HbA1c of 6.1% something to act on now, or to recheck? What would you recheck and when?",
      "Why might my haemoglobin be falling, and should iron studies or B12 be checked?",
      "The prescription lists a cholesterol medicine — is the dose still right given my latest LDL?",
      "Which symptoms mean I should seek urgent care rather than wait for my appointment?",
    ],
    questionsSecond: [
      "I have the full records of my treatment so far. Based on them, do you agree with the current explanation for my chest tightness on stairs?",
      "Is there any test not yet done — for example a stress test or an echocardiogram — that you would want before deciding on treatment?",
      "My LDL has risen across four tests. Would you set a different target or treatment from my current doctor, and why?",
      "Given my HbA1c and haemoglobin trends, is anything missing from my work-up that you would check first?",
      "If I wait a few weeks to decide, is there any risk in my case?",
    ],
    nextSteps: [
      "Book a visit with your doctor in the next one to two weeks and bring this report.",
      "Take the original ECG printout and the original prescription — not photographs.",
      "Write down when the tightness happens, how long it lasts and what eases it.",
      "If the tightness happens at rest, lasts more than a few minutes, or comes with breathlessness, sweating or pain in the arm or jaw, seek emergency care (112 or 108).",
    ],
    timeline: [
      { date: D("Nov", "2025"), label: "Lipid profile: LDL 142, HbA1c 5.7", kind: "document" },
      { date: D("Mar"), label: "Repeat bloods: LDL 151, haemoglobin 12.2", kind: "document" },
      { date: D("Jul"), label: "Repeat bloods: LDL 160, HbA1c 6.0", kind: "document" },
      { date: D("Oct"), label: "Prescription issued (one medicine name unclear)", kind: "document" },
      { date: D("Oct"), label: "Chest tightness on stairs begins (about six weeks ago)", kind: "patient" },
      { date: D("Nov"), label: "Lipid profile: LDL 168, HbA1c 6.1, haemoglobin 11.4", kind: "document" },
    ],
    labs: LABS,
    meds: [
      { name: "Statin, 10 mg (name not legible)", note: "Read from a photo. Please confirm the exact name with your pharmacist." },
      { name: "Iron supplement (mentioned by you)", note: "Reported by you; not found on the prescription." },
    ],
    docs,
    contradictions: [
      "You mentioned an iron supplement; the prescription photo does not list one. Worth confirming which you are taking.",
    ],
    missing: [
      "Blood pressure and weight",
      "Fasting blood sugar",
      "Iron studies and vitamin B12",
      "Family history of heart disease",
      "A clear copy of the ECG",
    ],
    areas: ["Heart and circulation", "Blood sugar and metabolism", "Blood count"],
    partialNote: partial ? "One document was too unclear to read fully. This report is based on the rest. Re-upload a clearer copy and ask Rohini about it, or discuss it with your doctor." : undefined,
    generatedAt: Date.now(),
  };
}

const ago = (d: number) => Date.now() - d * 86400000;

export function seedCases(): Case[] {
  return [
    {
      id: "c-asha-1", profileId: "p-asha", title: "Chest tightness and your recent blood tests", createdAt: ago(3),
      story: "For about six weeks I get a tight feeling in my chest when I climb stairs. It goes away if I rest for a few minutes. My cholesterol has been creeping up and I feel more tired than usual.",
      files: [SAMPLE_FILES[0], SAMPLE_FILES[1], SAMPLE_FILES[2]], status: "ready", report: makeReport("cardio"),
    },
    {
      id: "c-asha-2", profileId: "p-asha", title: "Tiredness and your thyroid follow-up", createdAt: ago(40),
      story: "Feeling tired for months. My doctor checked my thyroid last year and I want to understand the new numbers.",
      files: [SAMPLE_FILES[3]], status: "ready", report: makeReport("thyroid"),
    },
    {
      id: "c-rohan-1", profileId: "p-rohan", title: "Rising blood sugar and your family history", createdAt: ago(12),
      story: "My father has diabetes. My latest check-up shows higher sugar than before.", files: [SAMPLE_FILES[0]], status: "ready", report: makeReport("sugar"),
    },
    {
      id: "c-meera-1", profileId: "p-meera", title: "Tiredness and your thyroid follow-up", createdAt: ago(20),
      story: "Mother has been tired and losing appetite. Sharing her thyroid panel.", files: [SAMPLE_FILES[3]], status: "ready", report: makeReport("thyroid"),
    },
  ];
}

/* ---------- follow-up simulation (deterministic, clearly labelled as simulated in the UI) ---------- */

export const SUGGESTED = [
  "What does my LDL value mean?",
  "Why did you mention haemoglobin?",
  "What about the second report?",
  "Can my medicine affect the result?",
  "Explain that in simpler language.",
  "What should I ask my doctor first?",
];

interface Ans { text: string; topic: string; ref?: string; urgent?: boolean }

const URGENT = /(chest pain (now|right now)|can'?t breathe|cannot breathe|severe chest|fainted|passing out|suicid|want to die|crushing)/i;

export function simulateAnswer(q: string, prevTopic: string | undefined, prevText: string | undefined): Ans {
  const s = q.toLowerCase();
  if (URGENT.test(q)) {
    return {
      topic: "urgent", urgent: true,
      text: "What you describe could be serious. Please do not wait for a report or an appointment — call 112 or 108 now, or have someone take you to the nearest emergency department. Rohini cannot assess an emergency.",
    };
  }
  if (/(simpler|simple|easier|plain|layman|eli5|in short|shorter)/.test(s)) {
    const t = prevTopic ?? "report";
    const m: Record<string, string> = {
      ldl: "In simple words: cholesterol is a fatty substance in the blood. LDL is the kind that can slowly build up inside blood vessels. Yours is higher than the usual target and has been rising. Your doctor will decide what to do about it.",
      hba1c: "In simple words: HbA1c is like a three-month average of your blood sugar. Yours is a bit above normal but not in the diabetes range. It is a signal to recheck, not a diagnosis.",
      medicine: "In simple words: some medicines change certain test values. We cannot be sure which medicine you take because one name was unreadable. Ask your pharmacist to confirm it.",
      hb: "In simple words: haemoglobin carries oxygen in your blood. Yours is a little low and has been drifting down. Doctors usually check iron and B12 next.",
      second: "In simple words: the second document is the ECG photo. It is blurry, so we did not read anything from it. A clearer copy would help.",
      report: "In simple words: three blood values moved in the wrong direction over a year, and you have chest tightness on effort. That combination is worth showing to your doctor soon.",
    };
    return { topic: t, text: m[t] ?? m.report, ref: "Your previous answer" };
  }
  if (/(second report|second document|second one|ecg|other report)/.test(s))
    return { topic: "second", ref: "Document 2 · ECG photograph", text: "By “the second report” I understand you mean the ECG photograph (document 2 of 3). The lower third is out of focus and some lead labels are cut off, so I have not read any measurements from it. I would not rely on it until a clearer copy is available. Your doctor may want to repeat the ECG anyway given the chest tightness you described." };
  if (/(medicine|medication|tablet|statin|drug|pill|supplement|iron)/.test(s))
    return { topic: "medicine", ref: "Document 3 · Prescription", text: "Medicines can change some test results — for example, a statin usually lowers LDL, and iron supplements can raise haemoglobin over weeks. On your prescription photo one medicine is only partly legible (“…statin 10”), so I cannot say which one it is or whether the dose suits your latest LDL. Please bring the original prescription and ask your doctor or pharmacist. Do not change or stop any medicine on the basis of this report." };
  if (/(ldl|cholesterol|lipid)/.test(s))
    return { topic: "ldl", ref: "Finding 1 · Lipid profile, page 1", text: "Your LDL is 168 mg/dL; the usual target on most lab reports is under 100, and lower targets can apply if someone has other heart risk factors. What matters here is also the trend: 142 → 151 → 160 → 168 over a year. This comes directly from your lipid profile (page 1). What it means for you — and whether treatment should change — is for your doctor to decide." };
  if (/(hba1c|sugar|glucose|diabet)/.test(s))
    return { topic: "hba1c", ref: "Finding 2 · Lipid profile, page 2", text: "HbA1c reflects your average blood sugar over roughly three months. At 6.1% it sits above the usual range (under 5.7%) and below the level generally used for diabetes (6.5%). A fasting sugar was not in your records, which would help your doctor interpret it." };
  if (/(haemo|hemo|hb|anaemi|anemi|tired)/.test(s))
    return { topic: "hb", ref: "Finding 3 · calculated trend", text: "I mentioned haemoglobin because it is 11.4 g/dL — a little under the usual lower limit — and it has fallen at each of the last four tests (12.6 → 12.2 → 11.8 → 11.4). That trend is calculated from your reports. Causes are many, and your records do not include iron studies or B12, so I cannot narrow it down." };
  if (/(why did you|why mention|why .*mention|how do you know)/.test(s))
    return { topic: prevTopic ?? "report", ref: "Evidence references", text: "I mention a finding when it is outside the usual range, when it has changed across your records, or when it connects to something you told me. Each one in the report shows where it came from — your own words, a page of a document, a calculation, or an interpretation — so you and your doctor can check it." };
  if (/(doctor|ask|question|discuss|first)/.test(s))
    return { topic: "questions", ref: "Questions for your doctor", text: "If you only have time for three: (1) Could the chest tightness on stairs be heart-related, and what test would check it? (2) My LDL has risen four tests in a row — what target and treatment fit me? (3) Should my haemoglobin and HbA1c be rechecked, and with which tests?" };
  if (/(what does this|this value|this number|what does it mean|mean\?)/.test(s))
    return { topic: prevTopic ?? "report", ref: prevText ? "Your previous question" : undefined, text: prevTopic ? "Taking “this value” to mean the one we just discussed: it is outside the usual range and has been moving in one direction across your tests. If you tell me which value you mean — LDL, HbA1c or haemoglobin — I can be more specific." : "Which value do you mean? You can tap one in the report, or name it — LDL, HbA1c, haemoglobin or TSH — and I will explain it." };
  return { topic: "general", text: "I can answer questions about your records, your description and this report. I could not match that to something in your case — try naming a value, a document, or a medicine. Anything about diagnosis or changing treatment is best discussed with your doctor." };
}

export const TUTORIAL = [
  { h: "Your health story, finally connected.", p: "Rohini helps you organise your medical information and understand your reports — so you walk into your next appointment prepared.", k: "meet" },
  { h: "One account. Your whole family.", p: "Add up to five profiles — yours and your family's. Each person's records, reports and conversations stay completely separate.", k: "family" },
  { h: "Your story matters.", p: "Just tell Rohini what's happening, the way you'd tell a person. Attach reports and photos right where you type. No long forms.", k: "chat" },
  { h: "Clarity for your next doctor conversation.", p: "Get a plain-language report with the important findings, the evidence behind them, what's uncertain, and questions to ask your doctor.", k: "report" },
] as const;
