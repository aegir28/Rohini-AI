import type { Lang } from "@/domain/case-report";

/**
 * The words of reports (the balance, the plans and running out), in the three languages the report uses. People see
 * "reports", never "credits" (the word stays only in code, tables and functions). Plain words, never technical ones;
 * English is the fallback. A payment problem never shows a code or a provider's message.
 */
type Entry = { en: string; hi: string; hinglish: string };
export const CREDITS: Record<string, Entry> = {
  "credits.balance.one": { en: "1 report left", hi: "1 रिपोर्ट बाकी", hinglish: "1 report baaki" },
  "credits.balance.many": { en: "{n} reports left", hi: "{n} रिपोर्ट बाकी", hinglish: "{n} reports baaki" },
  "credits.balance.none": { en: "No reports left", hi: "कोई रिपोर्ट बाकी नहीं", hinglish: "Koi report baaki nahin" },
  "credits.close": { en: "Close", hi: "बंद करें", hinglish: "Band karein" },
  "credits.included": { en: "Included", hi: "शामिल", hinglish: "Shaamil" },
  "credits.soon": { en: "Coming soon", hi: "जल्द आ रहा है", hinglish: "Jald aa raha hai" },
  "credits.soon.title": { en: "Your reports", hi: "आपकी रिपोर्ट", hinglish: "Aapki reports" },
  "credits.soon.explain": {
    en: "Every account comes with a report included. We are working on a way to add more in the app. Your reports and chats stay available.",
    hi: "हर खाते के साथ एक रिपोर्ट शामिल होती है। हम ऐप में और जोड़ने का तरीका बना रहे हैं। आपकी रिपोर्ट और चैट उपलब्ध रहेंगी।",
    hinglish: "Har account ke saath ek report shaamil hoti hai. Hum app mein aur jodne ka tareeka bana rahe hain. Aapki report aur chat available rahengi.",
  },

  // The plans (shared by the website's buying window and the app's information sheet).
  "plan.free.name": { en: "Free", hi: "मुफ़्त", hinglish: "Free" },
  "plan.free.tag": { en: "Try Rohini AI", hi: "Rohini AI आज़माएँ", hinglish: "Rohini AI try karein" },
  "plan.free.detail": { en: "1 report on signup", hi: "साइन-अप पर 1 रिपोर्ट", hinglish: "Signup par 1 report" },
  "plan.pack_1.name": { en: "Single", hi: "सिंगल", hinglish: "Single" },
  "plan.pack_1.tag": { en: "For one check-up", hi: "एक जाँच के लिए", hinglish: "Ek check-up ke liye" },
  "plan.pack_3.name": { en: "Family", hi: "फ़ैमिली", hinglish: "Family" },
  "plan.pack_3.tag": { en: "For your family", hi: "आपके परिवार के लिए", hinglish: "Aapke parivaar ke liye" },
  "plan.pack_10.name": { en: "Care", hi: "केयर", hinglish: "Care" },
  "plan.pack_10.tag": { en: "For ongoing care", hi: "लगातार देखभाल के लिए", hinglish: "Lagaatar dekhbhaal ke liye" },
  "plan.reports.one": { en: "1 report", hi: "1 रिपोर्ट", hinglish: "1 report" },
  "plan.reports.many": { en: "{n} reports", hi: "{n} रिपोर्ट", hinglish: "{n} reports" },
  "plan.perReport": { en: "{price} per report", hi: "{price} प्रति रिपोर्ट", hinglish: "{price} per report" },
  "plan.oneTime": { en: "One-time payment", hi: "एक बार का भुगतान", hinglish: "Ek baar ka payment" },
  "plan.popular": { en: "Most popular", hi: "सबसे लोकप्रिय", hinglish: "Sabse popular" },
  // What every plan includes: only things the app really does (see docs/credits.md for where each one lives).
  "plan.included.title": { en: "Included in every plan", hi: "हर प्लान में शामिल", hinglish: "Har plan mein shaamil" },
  "plan.feature.languages": { en: "Reports in English and Hindi", hi: "अंग्रेज़ी और हिन्दी में रिपोर्ट", hinglish: "English aur Hindi mein report" },
  "plan.feature.upload": {
    en: "Upload prescriptions, lab reports and scan reports (PDF or photo)",
    hi: "पर्चे, लैब रिपोर्ट और स्कैन रिपोर्ट अपलोड करें (PDF या फ़ोटो)",
    hinglish: "Prescription, lab report aur scan report upload karein (PDF ya photo)",
  },
  "plan.feature.summary": { en: "A plain-language summary", hi: "आसान भाषा में सारांश", hinglish: "Aasaan bhasha mein summary" },
  "plan.feature.questions": { en: "Questions to ask your doctor", hi: "डॉक्टर से पूछने के लिए सवाल", hinglish: "Doctor se poochne ke liye sawaal" },
  "plan.feature.warnings": { en: "Warning signs to watch for", hi: "ध्यान रखने वाले ख़तरे के संकेत", hinglish: "Dhyaan rakhne wale khatre ke sanket" },
  "plan.feature.refund": {
    en: "A report comes back automatically if an analysis does not finish",
    hi: "अगर विश्लेषण पूरा न हो तो रिपोर्ट अपने-आप वापस मिल जाती है",
    hinglish: "Agar analysis poora na ho to report apne-aap wapas mil jaati hai",
  },
  "plan.prepNote": {
    en: "Preparation for your doctor visit, not a diagnosis. Rohini AI does not diagnose, prescribe or give treatment advice.",
    hi: "यह आपकी डॉक्टर से मुलाक़ात की तैयारी के लिए है, निदान नहीं। Rohini AI निदान नहीं करता, दवा नहीं लिखता और इलाज की सलाह नहीं देता।",
    hinglish: "Yeh aapki doctor se mulaqat ki taiyaari ke liye hai, diagnosis nahin. Rohini AI diagnose nahin karta, prescribe nahin karta aur ilaaj ki salah nahin deta.",
  },
  "plan.currency.INR": { en: "Indian rupees (₹)", hi: "भारतीय रुपये (₹)", hinglish: "Indian rupees (₹)" },
  "plan.currency.USD": { en: "US dollars ($)", hi: "अमेरिकी डॉलर ($)", hinglish: "US dollars ($)" },
  "plan.currency.line": { en: "Prices in {name}", hi: "कीमतें {name} में", hinglish: "Keemat {name} mein" },
  "plan.currency.change": { en: "Change currency", hi: "मुद्रा बदलें", hinglish: "Currency badlein" },

  // A partner code, from a hospital or clinic handing out Rohini AI to their patients.
  "partner.link": { en: "Have a partner code?", hi: "पार्टनर कोड है?", hinglish: "Partner code hai?" },
  "partner.placeholder": { en: "Enter code", hi: "कोड डालें", hinglish: "Code daalein" },
  "partner.apply": { en: "Apply", hi: "लगाएँ", hinglish: "Apply karein" },
  "partner.applying": { en: "Applying…", hi: "लगाया जा रहा है…", hinglish: "Apply ho raha hai…" },
  "partner.success": {
    en: "{bonus} extra reports added from {label}. New balance: {balance}.",
    hi: "{label} से {bonus} अतिरिक्त रिपोर्ट मिलीं। नया बैलेंस: {balance}।",
    hinglish: "{label} se {bonus} extra reports mil gaye. Naya balance: {balance}.",
  },
  "partner.alreadyUsed": {
    en: "A partner code has already been used on this account.",
    hi: "इस खाते पर पहले ही एक पार्टनर कोड इस्तेमाल हो चुका है।",
    hinglish: "Is account par pehle hi ek partner code use ho chuka hai.",
  },
  "partner.invalid": { en: "That code is not valid.", hi: "वह कोड मान्य नहीं है।", hinglish: "Woh code valid nahin hai." },
};

export function tcr(key: string, vars: Record<string, string | number> = {}, lang: Lang = "en"): string {
  const entry = CREDITS[key];
  const template = (lang === "en" ? undefined : entry?.[lang]) ?? entry?.en ?? key;
  return template.replace(/\{(\w+)\}/g, (_, name: string) => String(vars[name] ?? `{${name}}`));
}

/** The words for a plan, or the server's own label when the plan has no words here (a plan added later). */
export function planWord(packId: string, part: "name" | "tag", fallback: string, lang: Lang): string {
  const key = `plan.${packId}.${part}`;
  return CREDITS[key] ? tcr(key, {}, lang) : part === "name" ? fallback : "";
}

export function reportsText(n: number, lang: Lang): string {
  return n === 1 ? tcr("plan.reports.one", {}, lang) : tcr("plan.reports.many", { n }, lang);
}

/** "3 reports left"; never a negative number (an account that owes reports shows as none left). */
export function creditsLabel(n: number, lang: Lang): string {
  return n <= 0 ? tcr("credits.balance.none", {}, lang) : n === 1 ? tcr("credits.balance.one", {}, lang) : tcr("credits.balance.many", { n }, lang);
}
