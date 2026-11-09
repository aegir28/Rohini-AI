import { pick, type CaseReport, type Lang } from "@/domain/case-report";

/** The most lines the overview shows, and the most words in one line. */
export const OVERVIEW_MAX_LINES = 8;
export const OVERVIEW_MAX_WORDS = 32;

/** One line, cut at a sentence or clause end that fits, never mid-phrase and never with a dangling connecting word. */
export function clipWords(text: string, max = OVERVIEW_MAX_WORDS): string {
  const clean = text.replace(/\s+/g, " ").trim();
  const words = clean.split(" ");
  if (words.length <= max) return clean;
  const parts = clean.split(/(?<=[.;:!?])\s+/);
  let out = "";
  for (const part of parts) {
    const next = out ? `${out} ${part}` : part;
    if (next.split(" ").length > max) break;
    out = next;
  }
  if (!out) out = words.slice(0, max).join(" ");
  out = out.replace(/\s+(and|or|with|because|but|which|that|for|of|to|the|a|an)[\s,;:]*$/i, "");
  return /[.!?]$/.test(out) ? out : `${out.replace(/[\s,;:]+$/, "")}.`;
}

const norm = (s: string) => s.toLowerCase().replace(/[^\p{L}\p{N}]+/gu, " ").trim();

/** The first sentence only: a lab line is "CRP: High (38 mg/L). Like a smoke alarm ..."; the analogy is for the details. */
const firstSentence = (text: string) => text.replace(/\s+/g, " ").trim().split(/(?<=[.!?])\s+/)[0] ?? "";

const LABEL: Record<Lang, { meds: string; consider: string; notDiagnosis: string; more: (n: number) => string }> = {
  en: { meds: "Medicines on the prescription:", consider: "Doctors usually consider", notDiagnosis: "(to discuss with a doctor, not a diagnosis)", more: (n) => ` and ${n} more` },
  hi: { meds: "पर्ची की दवाइयाँ:", consider: "डॉक्टर आमतौर पर इन पर विचार करते हैं:", notDiagnosis: "(डॉक्टर से चर्चा के लिए, निदान नहीं)", more: (n) => ` और ${n} और` },
  hinglish: { meds: "Parchi ki dawaiyan:", consider: "Doctor aam taur par yeh dekhte hain:", notDiagnosis: "(doctor se baat karne ke liye, diagnosis nahin)", more: (n) => ` aur ${n} aur` },
};

/**
 * The short result: 4 to 8 plain lines, most important first, drawn from what the review already found.
 *   1. the case in one sentence (what the person is going through, and the question they came with);
 *   2. the main problems and for how long;
 *   3. what the review team found (the specialists' verified findings);
 *   4. the results that need attention (one sentence each), or that all are normal;
 *   5. the medicines on the prescription, with any course status;
 *   6. what doctors usually consider, as one line marked "to discuss, not a diagnosis";
 *   7. what to do next.
 * Lines never say where a fact was found ("in your papers"): the person and the next doctor read what is going on.
 * Nothing is invented here: every line is a line the report already holds, shortened and put in order.
 */
export function buildOverview(report: CaseReport | null, caseSentence: string, lang: Lang): string[] {
  const lines: string[] = [];
  const add = (text: string | undefined | null) => {
    const line = clipWords(text ?? "");
    if (!line || line === ".") return;
    const key = norm(line);
    if (lines.some((l) => norm(l) === key || norm(l).includes(key) || key.includes(norm(l)))) return;
    if (lines.length < OVERVIEW_MAX_LINES) lines.push(line);
  };

  add(caseSentence);
  if (!report) return lines;

  if (report.in_short[0]) add(pick(report.in_short[0].text, lang)); // the main problems, with how long
  for (const f of report.team_findings.default.slice(0, 3)) add(pick(f.text, lang));
  for (const t of report.tests_short.attention.slice(0, 2)) add(firstSentence(pick(t.text, lang)));
  if (!report.tests_short.attention.length && report.tests_short.normal_line) add(pick(report.tests_short.normal_line, lang));

  const l = LABEL[lang];
  const meds = report.rx_lines.map((m) => m.name).filter((n): n is string => !!n);
  if (meds.length) {
    const more = meds.length > 4 ? l.more(meds.length - 4) : "";
    const status = report.rx_status ? ` ${pick(report.rx_status, lang)}` : "";
    add(`${l.meds} ${meds.slice(0, 4).join(", ")}${more}.${status}`);
  } else if (report.rx_lines[0]) {
    add(pick(report.rx_lines[0].text, lang));
  }

  const considered = report.conditions.slice(0, 2).map((c) => pick(c.short ?? c.text, lang).trim()).filter(Boolean);
  if (considered.length) add(`${l.consider} ${considered.join(lang === "en" ? " or " : ", ")} ${l.notDiagnosis}.`);
  if (report.next_steps_short[0]) add(firstSentence(pick(report.next_steps_short[0].text, lang)));
  return lines;
}
