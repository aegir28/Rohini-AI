import type { Lang } from "@/domain/case-report";

/** The one-line beta notice on the start screen and the sign-in page, in the three report languages. */
const BETA: Record<Lang, string> = {
  en: "Beta: please don't upload real medical records yet.",
  hi: "बीटा: कृपया अभी असली मेडिकल रिकॉर्ड अपलोड न करें।",
  hinglish: "Beta: kripya abhi asli medical records upload na karein.",
};

export const betaNotice = (lang: Lang): string => BETA[lang];
