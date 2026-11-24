import type { Lang } from "@/domain/case-report";

/**
 * The words of the one-time "about you" screen and the details editor, in the three report languages. English is the
 * fallback. Plain words, never technical ones.
 */
type Entry = { en: string; hi: string; hinglish: string };
export const PROFILE: Record<string, Entry> = {
  "profile.onboard.title": { en: "A few details, once", hi: "कुछ जानकारी, बस एक बार", hinglish: "Kuch jaankari, bas ek baar" },
  "profile.onboard.why": {
    en: "Why we ask: lab ranges depend on age and sex. We ask only once, and you can change it in Settings.",
    hi: "हम क्यों पूछते हैं: लैब की सामान्य सीमाएँ उम्र और लिंग पर निर्भर करती हैं। यह बस एक बार पूछा जाता है, और आप इसे सेटिंग में बदल सकते हैं।",
    hinglish: "Hum kyon poochte hain: lab ki saamanya seemayein umar aur ling par nirbhar karti hain. Yeh bas ek baar poocha jaata hai, aur aap ise Settings mein badal sakte hain.",
  },
  "profile.edit.title": { en: "Edit details", hi: "ब्यौरा बदलें", hinglish: "Byora badlein" },
  "profile.age": { en: "Age (years)", hi: "उम्र (साल)", hinglish: "Umar (saal)" },
  "profile.months": { en: "Months", hi: "महीने", hinglish: "Mahine" },
  "profile.sex": { en: "Sex", hi: "लिंग", hinglish: "Ling" },
  "profile.sex.F": { en: "Female", hi: "महिला", hinglish: "Mahila" },
  "profile.sex.M": { en: "Male", hi: "पुरुष", hinglish: "Purush" },
  "profile.sex.other": { en: "Other", hi: "अन्य", hinglish: "Anya" },
  "profile.sex.none": { en: "Prefer not to say", hi: "बताना नहीं चाहते", hinglish: "Batana nahin chahte" },
  "profile.pregnancy": { en: "Are you pregnant? (optional)", hi: "क्या आप गर्भवती हैं? (वैकल्पिक)", hinglish: "Kya aap garbhvati hain? (optional)" },
  "profile.pregnancy.pregnant": { en: "Yes", hi: "हाँ", hinglish: "Haan" },
  "profile.pregnancy.not_pregnant": { en: "No", hi: "नहीं", hinglish: "Nahin" },
  "profile.pregnancy.unknown": { en: "Not sure", hi: "पक्का नहीं", hinglish: "Pakka nahin" },
  "profile.consent": {
    en: "I understand Rohini AI helps me prepare for a conversation with a doctor and is not medical advice or a substitute for one. I will call 112 or 108 in an emergency. This is a test version: I will add only sample, fictional records.",
    hi: "मैं समझता/समझती हूँ कि Rohini AI डॉक्टर से बातचीत की तैयारी में मदद करता है, यह चिकित्सा सलाह या डॉक्टर का विकल्प नहीं है। आपात स्थिति में मैं 112 या 108 पर कॉल करूँगा/करूँगी। यह परीक्षण संस्करण है: मैं केवल नमूना, काल्पनिक रिकॉर्ड जोड़ूँगा/जोड़ूँगी।",
    hinglish: "Main samajhta/samajhti hoon ki Rohini AI doctor se baat ki taiyaari mein madad karta hai, yeh medical advice ya doctor ka vikalp nahin hai. Emergency mein main 112 ya 108 par call karunga/karungi. Yeh test version hai: main sirf sample, kalpanik records jodunga/jodungi.",
  },
  "profile.continue": { en: "Continue", hi: "आगे बढ़ें", hinglish: "Aage badhein" },
  "profile.save": { en: "Save", hi: "सहेजें", hinglish: "Sahejein" },
  "profile.saving": { en: "Saving…", hi: "सहेज रहे हैं…", hinglish: "Sahej rahe hain…" },
  "profile.cancel": { en: "Cancel", hi: "रद्द करें", hinglish: "Radd karein" },
  "profile.needAge": { en: "Please enter an age from 0 to 120.", hi: "कृपया 0 से 120 के बीच उम्र भरें।", hinglish: "Kripya 0 se 120 ke beech umar bharein." },
  "profile.needMonths": { en: "Months must be from 0 to 11.", hi: "महीने 0 से 11 के बीच होने चाहिए।", hinglish: "Mahine 0 se 11 ke beech hone chahiye." },
  "profile.needSex": { en: "Please choose one.", hi: "कृपया एक चुनें।", hinglish: "Kripya ek chunein." },
  "profile.needConsent": { en: "Please tick the box to continue.", hi: "आगे बढ़ने के लिए बॉक्स पर टिक करें।", hinglish: "Aage badhne ke liye box par tick karein." },
  "profile.failed": { en: "We could not save this. Please try again.", hi: "हम इसे सहेज नहीं पाए। कृपया फिर कोशिश करें।", hinglish: "Hum ise sahej nahin paaye. Kripya phir koshish karein." },
  "profile.line.edit": { en: "Edit details", hi: "ब्यौरा बदलें", hinglish: "Byora badlein" },
  "profile.needDetails": {
    en: "Add age and sex for this person first.",
    hi: "पहले इस व्यक्ति की उम्र और लिंग जोड़ें।",
    hinglish: "Pehle is vyakti ki umar aur ling jodein.",
  },
  "profile.settings.title": { en: "My details", hi: "मेरा ब्यौरा", hinglish: "Mera byora" },
  "profile.settings.intro": {
    en: "Used for every case you start for yourself. Your age moves on by itself.",
    hi: "आपके अपने हर केस में काम आता है। आपकी उम्र अपने आप आगे बढ़ती है।",
    hinglish: "Aapke apne har case mein kaam aata hai. Aapki umar apne aap aage badhti hai.",
  },
  "profile.saved": { en: "Saved.", hi: "सहेज लिया।", hinglish: "Sahej liya." },
  "profile.name": { en: "Name", hi: "नाम", hinglish: "Naam" },
};

export function tp(key: string, vars: Record<string, string | number> = {}, lang: Lang = "en"): string {
  const entry = PROFILE[key];
  const template = (lang === "en" ? undefined : entry?.[lang]) ?? entry?.en ?? key;
  return template.replace(/\{(\w+)\}/g, (_, name: string) => String(vars[name] ?? `{${name}}`));
}
