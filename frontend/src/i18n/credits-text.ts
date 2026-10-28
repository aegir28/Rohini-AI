import type { Lang } from "@/domain/case-report";

/**
 * The words of credits (balance, buying, and running out), in the three languages the report uses. Plain words, never
 * technical ones; English is the fallback. A payment problem never shows a code or a provider's message.
 */
type Entry = { en: string; hi: string; hinglish: string };
export const CREDITS: Record<string, Entry> = {
  "credits.balance.one": { en: "1 credit", hi: "1 क्रेडिट", hinglish: "1 credit" },
  "credits.balance.many": { en: "{n} credits", hi: "{n} क्रेडिट", hinglish: "{n} credits" },
  "credits.balance.none": { en: "No credits", hi: "कोई क्रेडिट नहीं", hinglish: "Koi credit nahin" },
  "credits.close": { en: "Close", hi: "बंद करें", hinglish: "Band karein" },
  "credits.included": { en: "Included", hi: "शामिल", hinglish: "Shaamil" },
  "credits.soon": { en: "Coming soon", hi: "जल्द आ रहा है", hinglish: "Jald aa raha hai" },
  "credits.soon.title": { en: "More analyses are coming soon", hi: "और विश्लेषण जल्द आ रहे हैं", hinglish: "Aur analysis jald aa rahe hain" },
  "credits.soon.explain": {
    en: "You have used the analyses included with your account for now. We are working on a way to add more. Your reports and chats stay available.",
    hi: "आपने अभी तक आपके खाते के साथ शामिल विश्लेषण इस्तेमाल कर लिए हैं। हम और जोड़ने का तरीका बना रहे हैं। आपकी रिपोर्ट और चैट उपलब्ध रहेंगी।",
    hinglish: "Aapne abhi tak account ke saath shaamil analysis use kar liye hain. Hum aur jodne ka tareeka bana rahe hain. Aapki report aur chat available rahengi.",
  },
};

export function tcr(key: string, vars: Record<string, string | number> = {}, lang: Lang = "en"): string {
  const entry = CREDITS[key];
  const template = (lang === "en" ? undefined : entry?.[lang]) ?? entry?.en ?? key;
  return template.replace(/\{(\w+)\}/g, (_, name: string) => String(vars[name] ?? `{${name}}`));
}

export function creditsLabel(n: number, lang: Lang): string {
  return n <= 0 ? tcr("credits.balance.none", {}, lang) : n === 1 ? tcr("credits.balance.one", {}, lang) : tcr("credits.balance.many", { n }, lang);
}
