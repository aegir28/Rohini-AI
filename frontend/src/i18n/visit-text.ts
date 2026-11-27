import type { Lang } from "@/domain/case-report";

/**
 * "This is what the doctor will see": short, plain words. It shows facts as written in the records, never a guess.
 */
type Entry = { en: string; hi: string; hinglish: string };
export const VISIT: Record<string, Entry> = {
  "brief.title": { en: "This is what the doctor will see", hi: "डॉक्टर को यह दिखेगा", hinglish: "Doctor ko yeh dikhega" },
  "brief.intro": {
    en: "Only what is written in your records, and what you told us.",
    hi: "सिर्फ़ वही जो आपके रिकॉर्ड में लिखा है, और जो आपने हमें बताया।",
    hinglish: "Sirf wahi jo aapke records mein likha hai, aur jo aapne humein bataya.",
  },
  "brief.reason": { en: "Why you are going", hi: "आप क्यों जा रहे हैं", hinglish: "Aap kyon ja rahe hain" },
  "brief.medicines": { en: "Medicines", hi: "दवाइयाँ", hinglish: "Dawaiyaan" },
  "brief.conditions": { en: "Conditions in your records", hi: "आपके रिकॉर्ड में लिखी बीमारियाँ", hinglish: "Aapke records mein likhi bimariyaan" },
  "brief.allergies": { en: "Allergies", hi: "एलर्जी", hinglish: "Allergy" },
  "brief.noneKnown": { en: "None known in your records", hi: "आपके रिकॉर्ड में कोई नहीं लिखी", hinglish: "Aapke records mein koi nahin likhi" },
  "brief.results": { en: "Key results", hi: "मुख्य नतीजे", hinglish: "Mukhya nateeje" },
  "brief.range": { en: "printed range {range}", hi: "छपी हुई सीमा {range}", hinglish: "chhapi hui seema {range}" },
  "brief.done": { en: "Done so far", hi: "अब तक हुआ", hinglish: "Ab tak hua" },
  "brief.pending": { en: "Still to come", hi: "अभी बाकी", hinglish: "Abhi baaki" },
  "brief.questions": { en: "Your questions", hi: "आपके सवाल", hinglish: "Aapke sawaal" },
  "brief.empty": { en: "Nothing in your records yet.", hi: "आपके रिकॉर्ड में अभी कुछ नहीं है।", hinglish: "Aapke records mein abhi kuch nahin hai." },
  "brief.details": { en: "Your details", hi: "आपकी जानकारी", hinglish: "Aapki jaankari" },
  "brief.detailsHint": { en: "Tick what the doctor may see.", hi: "जो डॉक्टर देख सकें उसे टिक करें।", hinglish: "Jo doctor dekh sakein use tick karein." },
  "brief.field.name": { en: "Name", hi: "नाम", hinglish: "Naam" },
  "brief.field.age": { en: "Age", hi: "उम्र", hinglish: "Umar" },
  "brief.field.sex": { en: "Sex", hi: "लिंग", hinglish: "Ling" },
  "brief.field.phone": { en: "Phone (optional)", hi: "फ़ोन (वैकल्पिक)", hinglish: "Phone (optional)" },
  "brief.notAdded": { en: "Not added", hi: "जोड़ा नहीं गया", hinglish: "Joda nahin gaya" },
  "brief.share": { en: "Share {field}", hi: "{field} साझा करें", hinglish: "{field} share karein" },
};

export function tv(key: string, vars: Record<string, string | number> = {}, lang: Lang = "en"): string {
  const entry = VISIT[key];
  const template = (lang === "en" ? undefined : entry?.[lang]) ?? entry?.en ?? key;
  return template.replace(/\{(\w+)\}/g, (_, name: string) => String(vars[name] ?? `{${name}}`));
}
