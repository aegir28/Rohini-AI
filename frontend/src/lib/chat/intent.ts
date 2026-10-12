/**
 * Inside a case conversation the message box does not talk to a model: there is no chat endpoint. A typed message
 * is matched to the part of the case the person is asking about, and that part is shown again in the thread. A
 * message that matches nothing is answered honestly with the list of what can be shown.
 */

export type CaseSection = "summary" | "specialists" | "evidence" | "report" | "questions" | "secondOpinion" | "documents";

/** Order matters: the first rule that matches wins, most specific first. */
const RULES: readonly { section: CaseSection; words: RegExp }[] = [
  { section: "secondOpinion", words: /\b(second|another|other)\b.*\b(opinion|doctor)\b|\bcompare|\bcomparison|\bdiffers?\b|\bdifferences?\b/i },
  { section: "questions", words: /\bquestions?\b|\bwhat (should|do) i ask\b|\bask (my|the) doctor\b/i },
  { section: "report", words: /\breport\b|\bpdf\b|\bdownload\b|\bprint\b/i },
  { section: "specialists", words: /\bspecialists?\b|\bviewpoints?\b|\bperspectives?\b|\bwho (looked|reviewed)\b|\bsynthesis\b|\bput(ting)? it together\b/i },
  { section: "evidence", words: /\bevidence\b|\bsources?\b|\bcitations?\b|\bproof\b|\bwhere (did|does) (this|that)\b/i },
  { section: "documents", words: /\bdocuments?\b|\bfiles?\b|\buploads?\b|\bmy reports\b|\bscans?\b/i },
  { section: "summary", words: /\bsummary\b|\bfindings?\b|\banalysis\b|\bresults?\b|\bwhat did you find\b|\bunclear\b/i },
];

export function routeIntent(text: string): CaseSection | null {
  const s = text.trim();
  if (!s) return null;
  return RULES.find((r) => r.words.test(s))?.section ?? null;
}

/** The chips offered when a message matches nothing, or after the review finishes. */
export const SECTION_CHIPS: readonly { section: CaseSection; label: string }[] = [
  { section: "summary", label: "What did you find?" },
  { section: "specialists", label: "What did the specialists say?" },
  { section: "evidence", label: "Show the evidence" },
  { section: "questions", label: "Questions for my doctor" },
  { section: "report", label: "My report" },
  { section: "secondOpinion", label: "Compare with a second opinion" },
];

/** Typing "re-analyse", "reanalyze", "re analyse" ... opens the re-analyse dialog instead of showing a section. */
export function isReanalyseRequest(text: string): boolean {
  return /\bre[-\s]?analy[sz]e\b/i.test(text.trim());
}
