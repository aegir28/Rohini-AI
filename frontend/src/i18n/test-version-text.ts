import type { Lang } from "@/domain/case-report";

/**
 * The "test version" notice: the app is for sample, fictional records only while it is being tested. English, Hindi and
 * Hinglish like the other app texts. Short on purpose; the same sentence is on the upload screens and in the consent.
 */
type Entry = { en: string; hi: string; hinglish: string };

export const TEST_VERSION: Record<string, Entry> = {
  "tv.banner": {
    en: "Test version: use sample, fictional records only.",
    hi: "परीक्षण संस्करण: केवल नमूना, काल्पनिक रिकॉर्ड इस्तेमाल करें।",
    hinglish: "Test version: sirf sample, kalpanik records istemal karein.",
  },
  "tv.title": {
    en: "This is a test version",
    hi: "यह परीक्षण संस्करण है",
    hinglish: "Yeh test version hai",
  },
  "tv.body": {
    en: "Please use sample, fictional records only. Do not add real medical records, yours or anyone else's.",
    hi: "कृपया केवल नमूना, काल्पनिक रिकॉर्ड इस्तेमाल करें। असली मेडिकल रिकॉर्ड न जोड़ें, न अपने और न किसी और के।",
    hinglish: "Kripya sirf sample, kalpanik records istemal karein. Asli medical records na jodein, na apne na kisi aur ke.",
  },
  "tv.ok": {
    en: "I understand",
    hi: "मैं समझता/समझती हूँ",
    hinglish: "Main samajhta/samajhti hoon",
  },
};

export function ttv(key: keyof typeof TEST_VERSION, lang: Lang = "en"): string {
  const entry = TEST_VERSION[key];
  return (lang === "en" ? undefined : entry?.[lang]) ?? entry.en;
}
