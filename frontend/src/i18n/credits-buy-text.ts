import type { Lang } from "@/domain/case-report";

/**
 * The words of buying reports. Only the website build loads this file; the phone app has no purchase screen (see
 * src/features/credits/payment-provider.ts). People see "reports", never "credits". Plain words, never technical ones;
 * English is the fallback.
 */
type Entry = { en: string; hi: string; hinglish: string };
export const CREDITS_BUY: Record<string, Entry> = {
  "credits.title": { en: "Choose a plan", hi: "एक प्लान चुनें", hinglish: "Ek plan chunein" },
  "credits.explain": {
    en: "One report is one analysis of your case. If an analysis does not finish, the report is returned.",
    hi: "एक रिपोर्ट आपके केस का एक विश्लेषण होती है। अगर विश्लेषण पूरा न हो तो रिपोर्ट वापस मिल जाती है।",
    hinglish: "Ek report aapke case ka ek analysis hoti hai. Agar analysis poora na ho to report wapas mil jaati hai.",
  },
  "credits.buy": { en: "Buy", hi: "खरीदें", hinglish: "Kharidein" },
  "credits.empty": { en: "Buy more reports to continue.", hi: "जारी रखने के लिए और रिपोर्ट खरीदें।", hinglish: "Jaari rakhne ke liye aur reports kharidein." },
  "credits.gst": { en: "Prices include GST.", hi: "कीमतों में GST शामिल है।", hinglish: "Keemat mein GST shaamil hai." },
  "credits.paying": { en: "Opening the payment window…", hi: "भुगतान विंडो खुल रही है…", hinglish: "Payment window khul rahi hai…" },
  "credits.confirming": { en: "Confirming your payment…", hi: "आपका भुगतान पक्का हो रहा है…", hinglish: "Aapka payment pakka ho raha hai…" },
  "credits.done.one": { en: "Done. 1 report added.", hi: "हो गया। 1 रिपोर्ट जुड़ी।", hinglish: "Ho gaya. 1 report judi." },
  "credits.done.many": { en: "Done. {n} reports added.", hi: "हो गया। {n} रिपोर्ट जुड़ीं।", hinglish: "Ho gaya. {n} reports judin." },
  "credits.secure": {
    en: "Payments are handled by Razorpay (UPI, cards, netbanking). We never see your card details.",
    hi: "भुगतान Razorpay संभालता है (UPI, कार्ड, नेटबैंकिंग)। हम आपके कार्ड की जानकारी कभी नहीं देखते।",
    hinglish: "Payment Razorpay sambhalta hai (UPI, card, netbanking). Hum aapke card ki jaankari kabhi nahin dekhte.",
  },
  "credits.unavailable": {
    en: "Buying reports is not available right now. Please try again later.",
    hi: "अभी रिपोर्ट खरीदना संभव नहीं है। कृपया बाद में कोशिश करें।",
    hinglish: "Abhi reports kharidna sambhav nahin hai. Kripya baad mein koshish karein.",
  },
  "credits.currencyUnavailable": {
    en: "Payments in this currency are not available right now.",
    hi: "इस मुद्रा में भुगतान अभी उपलब्ध नहीं है।",
    hinglish: "Is currency mein payment abhi available nahin hai.",
  },
  "credits.failed": {
    en: "The payment did not go through. You have not been charged for reports you did not receive. Please try again.",
    hi: "भुगतान पूरा नहीं हुआ। कृपया फिर कोशिश करें।",
    hinglish: "Payment poora nahin hua. Kripya phir koshish karein.",
  },
  "credits.pending": {
    en: "We could not confirm your payment yet. If money was taken, your reports will appear here shortly.",
    hi: "हम आपका भुगतान अभी पक्का नहीं कर सके। अगर पैसे कटे हैं तो रिपोर्ट थोड़ी देर में यहाँ दिखेंगी।",
    hinglish: "Hum aapka payment abhi pakka nahin kar sake. Agar paise kate hain to reports thodi der mein yahan dikhengi.",
  },
};

export function tcb(key: string, vars: Record<string, string | number> = {}, lang: Lang = "en"): string {
  const entry = CREDITS_BUY[key];
  const template = (lang === "en" ? undefined : entry?.[lang]) ?? entry?.en ?? key;
  return template.replace(/\{(\w+)\}/g, (_, name: string) => String(vars[name] ?? `{${name}}`));
}
