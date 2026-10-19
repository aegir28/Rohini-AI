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
  "credits.add": { en: "Add credits", hi: "क्रेडिट जोड़ें", hinglish: "Credits jodein" },
  "credits.title": { en: "Add credits", hi: "क्रेडिट जोड़ें", hinglish: "Credits jodein" },
  "credits.explain": {
    en: "One credit pays for one analysis of your case. A credit is returned if an analysis does not finish.",
    hi: "एक क्रेडिट से आपके केस का एक विश्लेषण होता है। अगर विश्लेषण पूरा न हो तो क्रेडिट वापस मिल जाता है।",
    hinglish: "Ek credit se aapke case ka ek analysis hota hai. Agar analysis poora na ho to credit wapas mil jaata hai.",
  },
  "credits.price": { en: "₹{price} per credit", hi: "₹{price} प्रति क्रेडिट", hinglish: "₹{price} per credit" },
  "credits.quantity": { en: "How many credits?", hi: "कितने क्रेडिट?", hinglish: "Kitne credits?" },
  "credits.total": { en: "Total: ₹{total}", hi: "कुल: ₹{total}", hinglish: "Total: ₹{total}" },
  "credits.pay": { en: "Pay ₹{total}", hi: "₹{total} चुकाएँ", hinglish: "₹{total} chukayein" },
  "credits.paying": { en: "Opening the payment window…", hi: "भुगतान विंडो खुल रही है…", hinglish: "Payment window khul rahi hai…" },
  "credits.confirming": { en: "Confirming your payment…", hi: "आपका भुगतान पक्का हो रहा है…", hinglish: "Aapka payment pakka ho raha hai…" },
  "credits.done": { en: "Done. {n} added.", hi: "हो गया। {n} जुड़े।", hinglish: "Ho gaya. {n} jude." },
  "credits.secure": {
    en: "Payments are handled by Razorpay (UPI, cards, netbanking). We never see your card details.",
    hi: "भुगतान Razorpay संभालता है (UPI, कार्ड, नेटबैंकिंग)। हम आपके कार्ड की जानकारी कभी नहीं देखते।",
    hinglish: "Payment Razorpay sambhalta hai (UPI, card, netbanking). Hum aapke card ki jaankari kabhi nahin dekhte.",
  },
  "credits.unavailable": {
    en: "Buying credits is not available right now. Please try again later.",
    hi: "अभी क्रेडिट खरीदना संभव नहीं है। कृपया बाद में कोशिश करें।",
    hinglish: "Abhi credits kharidna sambhav nahin hai. Kripya baad mein koshish karein.",
  },
  "credits.failed": {
    en: "The payment did not go through. You have not been charged for credits you did not receive. Please try again.",
    hi: "भुगतान पूरा नहीं हुआ। कृपया फिर कोशिश करें।",
    hinglish: "Payment poora nahin hua. Kripya phir koshish karein.",
  },
  "credits.pending": {
    en: "We could not confirm your payment yet. If money was taken, your credits will appear here shortly.",
    hi: "हम आपका भुगतान अभी पक्का नहीं कर सके। अगर पैसे कटे हैं तो क्रेडिट थोड़ी देर में यहाँ दिखेंगे।",
    hinglish: "Hum aapka payment abhi pakka nahin kar sake. Agar paise kate hain to credits thodi der mein yahan dikhenge.",
  },
  "credits.needOne": {
    en: "You have no credits left. Add a credit to start a new analysis.",
    hi: "आपके पास कोई क्रेडिट नहीं बचा। नया विश्लेषण शुरू करने के लिए क्रेडिट जोड़ें।",
    hinglish: "Aapke paas koi credit nahin bacha. Naya analysis shuru karne ke liye credit jodein.",
  },
  "credits.close": { en: "Close", hi: "बंद करें", hinglish: "Band karein" },
  "credits.minus": { en: "Fewer", hi: "कम", hinglish: "Kam" },
  "credits.plus": { en: "More", hi: "ज़्यादा", hinglish: "Zyada" },
};

export function tcr(key: string, vars: Record<string, string | number> = {}, lang: Lang = "en"): string {
  const entry = CREDITS[key];
  const template = (lang === "en" ? undefined : entry?.[lang]) ?? entry?.en ?? key;
  return template.replace(/\{(\w+)\}/g, (_, name: string) => String(vars[name] ?? `{${name}}`));
}

export function creditsLabel(n: number, lang: Lang): string {
  return n <= 0 ? tcr("credits.balance.none", {}, lang) : n === 1 ? tcr("credits.balance.one", {}, lang) : tcr("credits.balance.many", { n }, lang);
}
