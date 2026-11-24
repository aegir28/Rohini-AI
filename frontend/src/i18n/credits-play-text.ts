import type { Lang } from "@/domain/case-report";

/**
 * The words of buying reports with Google Play in the phone app. Only loaded when the build has Google Play Billing on
 * (NEXT_PUBLIC_GOOGLE_BILLING=1). People see "reports", never "credits", and never a code or Google's own words.
 */
type Entry = { en: string; hi: string; hinglish: string };
export const CREDITS_PLAY: Record<string, Entry> = {
  "play.title": { en: "Choose a plan", hi: "एक प्लान चुनें", hinglish: "Ek plan chunein" },
  "play.buy": { en: "Buy", hi: "खरीदें", hinglish: "Kharidein" },
  "play.loading": { en: "Getting the plans…", hi: "प्लान लाए जा रहे हैं…", hinglish: "Plans la rahe hain…" },
  "play.paying": { en: "Opening Google Play…", hi: "Google Play खुल रहा है…", hinglish: "Google Play khul raha hai…" },
  "play.done.one": { en: "Done. 1 report added.", hi: "हो गया। 1 रिपोर्ट जुड़ी।", hinglish: "Ho gaya. 1 report judi." },
  "play.done.many": { en: "Done. {n} reports added.", hi: "हो गया। {n} रिपोर्ट जुड़ीं।", hinglish: "Ho gaya. {n} reports judin." },
  "play.pending": {
    en: "Your payment is being confirmed. Your reports will appear here as soon as it is confirmed. If they do not, open the app again.",
    hi: "आपका भुगतान पक्का किया जा रहा है। पक्का होते ही आपकी रिपोर्ट यहाँ दिखेंगी। न दिखें तो ऐप फिर से खोलें।",
    hinglish: "Aapka payment confirm kiya ja raha hai. Pakka hote hi aapki reports yahan dikhengi. Na dikhein to app phir se kholein.",
  },
  "play.failed": {
    en: "The purchase did not go through. Please try again.",
    hi: "खरीद पूरी नहीं हुई। कृपया फिर कोशिश करें।",
    hinglish: "Kharid poori nahin hui. Kripya phir koshish karein.",
  },
  "play.unavailable": {
    en: "Buying reports is not available right now. Please try again later.",
    hi: "अभी रिपोर्ट खरीदना संभव नहीं है। कृपया बाद में कोशिश करें।",
    hinglish: "Abhi reports kharidna sambhav nahin hai. Kripya baad mein koshish karein.",
  },
  "play.restore": { en: "Restore purchases", hi: "खरीदारी वापस पाएँ", hinglish: "Kharidari wapas payein" },
  "play.restore.busy": { en: "Checking…", hi: "जाँच हो रही है…", hinglish: "Jaanch ho rahi hai…" },
  "play.restore.done": { en: "{n} reports added", hi: "{n} रिपोर्ट जुड़ीं", hinglish: "{n} reports judin" },
  "play.restore.none": { en: "Nothing to restore", hi: "वापस पाने के लिए कुछ नहीं", hinglish: "Wapas paane ke liye kuch nahin" },
  "play.secure": {
    en: "Payments are handled by Google Play. We never see your card details.",
    hi: "भुगतान Google Play संभालता है। हम आपके कार्ड की जानकारी कभी नहीं देखते।",
    hinglish: "Payment Google Play sambhalta hai. Hum aapke card ki jaankari kabhi nahin dekhte.",
  },
};

export function tpl(key: string, vars: Record<string, string | number> = {}, lang: Lang = "en"): string {
  const entry = CREDITS_PLAY[key];
  const template = (lang === "en" ? undefined : entry?.[lang]) ?? entry?.en ?? key;
  return template.replace(/\{(\w+)\}/g, (_, name: string) => String(vars[name] ?? `{${name}}`));
}
