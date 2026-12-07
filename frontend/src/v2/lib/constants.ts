/** Product constants for the patient app. Server values win wherever the API sends them (limits, counters, prices). */
/** Shown when an analysis failed and the server did not send its own sentence (same wording as the server's). */
export const ANALYSIS_FAILED_FALLBACK = "We couldn't finish your report this time. Your information is saved and your report credit has been returned. You can try again.";
export const MAX_PROFILES = 5;
/** Follow-up questions per analysis. The live number always comes from the server response; this is only the fallback. */
export const QUESTION_LIMIT = 20;
export const MAX_FILES = 10;
export const MAX_FILE_BYTES = 20 * 1024 * 1024;
export const ACCEPTED_FILE_TYPES = ["application/pdf", "image/jpeg", "image/png"] as const;
export const SYNTHETIC_NOTICE = "Rohini is in a test phase. Please use only fictional, synthetic information. Never enter real medical records.";
/** In the in-browser demo the report is written by hand, so it is labelled as fictional wherever it is shown. */
export const DEMO_BANNER = "Demo: this report is fictional and not based on your files. Do not enter real medical records.";
/** Shown with the partial-analysis banner (a document could not be read clearly). */
export const PARTIAL_BANNER = "One or more documents could not be read clearly, so this report is based on the rest. Add a clearer copy or ask your doctor to look at the original.";
export const DISCLAIMER =
  "Rohini provides AI-assisted information to help you prepare for a conversation with a qualified doctor. It is not a diagnosis and does not replace medical care. In an emergency call 112 or 108.";

/** The generic stage codes of the patient-safe progress feed. They describe outcomes for the person, never how the work is done. */
export const STAGE_CODES = ["received", "history", "review", "connect", "prepare", "ready"] as const;
export type StageCode = (typeof STAGE_CODES)[number];

export const STAGE_COPY: Record<StageCode, { title: string; sub: string }> = {
  received: { title: "Your information has been received", sub: "Everything you shared has been received." },
  history: { title: "Understanding your medical history", sub: "Putting your story and records in order." },
  review: { title: "Reviewing the medical information", sub: "Reading your documents." },
  connect: { title: "Connecting the important findings", sub: "Checking what fits together, and what doesn't." },
  prepare: { title: "Preparing your report", sub: "Writing it in plain language." },
  ready: { title: "Your report is ready", sub: "Open it now, or find it any time under Past reports." },
};

/** Reports are sold in three packs; prices are shown in rupees. Payments stay behind the server's `canBuy` flag. */
export const PACK_COPY: Record<string, { name: string; note: string; popular?: boolean }> = {
  single: { name: "Single", note: "One report" },
  family: { name: "Family", note: "Three reports · most popular", popular: true },
  care: { name: "Care", note: "Ten reports · best value" },
};

export const TUTORIAL = [
  { h: "Your health story, in one place.", p: "Rohini helps you organise your medical information and understand your reports, so you can prepare for your next appointment.", k: "meet" },
  { h: "One account. Your whole family.", p: "Add up to five profiles: yours and your family's. Each person's records, reports and conversations are kept separate.", k: "family" },
  { h: "Your story matters.", p: "Just tell Rohini what's happening, the way you'd tell a person. Attach reports and photos right where you type. No long forms.", k: "chat" },
  { h: "Prepare for your next doctor conversation.", p: "Get a plain-language summary and the questions worth asking your doctor, then ask Rohini anything about your report.", k: "report" },
] as const;

export const STARTERS = ["I get chest tightness when I climb stairs", "Help me understand my blood test report", "Prepare me for a second opinion"];
export const SUGGESTED_QUESTIONS = [
  "What does my LDL value mean?",
  "Why did you mention haemoglobin?",
  "Explain that in simpler language.",
  "What should I ask my doctor first?",
];

/** The fictional account behind the simulated Google chooser (mock mode only). */
export const MOCK_ACCOUNT = { name: "Asha Verma", email: "asha.demo@example.com" };
