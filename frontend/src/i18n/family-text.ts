import type { Lang } from "@/domain/case-report";

/**
 * Every word of the family-members screens, in the three languages the report uses. The UI catalogue itself is English
 * only, so (like the evidence strings) these live beside it; English is the fallback. Wording is plain and never technical.
 */
type Entry = { en: string; hi: string; hinglish: string };
export const FAMILY: Record<string, Entry> = {
  "family.who": { en: "Who is this for?", hi: "यह किसके लिए है?", hinglish: "Yeh kiske liye hai?" },
  "family.me": { en: "Me", hi: "मैं", hinglish: "Main" },
  "family.add": { en: "Add", hi: "जोड़ें", hinglish: "Jodein" },
  "family.forName": { en: "For {name}", hi: "{name} के लिए", hinglish: "{name} ke liye" },
  "family.addTitle": { en: "Add a family member", hi: "परिवार के सदस्य को जोड़ें", hinglish: "Parivaar ke sadasya ko jodein" },
  "family.addIntro": {
    en: "Their reports stay separate from yours and from everyone else's.",
    hi: "उनकी रिपोर्ट आपकी और बाकी सबकी रिपोर्ट से अलग रहती हैं।",
    hinglish: "Unki reports aapki aur baaki sabki reports se alag rehti hain.",
  },
  "family.name": { en: "Name (how you call them)", hi: "नाम (आप उन्हें क्या कहते हैं)", hinglish: "Naam (aap unhein kya kehte hain)" },
  "family.relation": { en: "Who are they to you?", hi: "वे आपके कौन हैं?", hinglish: "Woh aapke kaun hain?" },
  "family.relation.parent": { en: "Parent", hi: "माता-पिता", hinglish: "Mata-pita" },
  "family.relation.spouse": { en: "Husband or wife", hi: "पति या पत्नी", hinglish: "Pati ya patni" },
  "family.relation.child": { en: "Child", hi: "बच्चा", hinglish: "Bachcha" },
  "family.relation.sibling": { en: "Brother or sister", hi: "भाई या बहन", hinglish: "Bhai ya behen" },
  "family.relation.other": { en: "Someone else", hi: "कोई और", hinglish: "Koi aur" },
  "family.age": { en: "Age in years", hi: "उम्र (साल में)", hinglish: "Umar (saal mein)" },
  "family.months": { en: "Months (for a baby)", hi: "महीने (शिशु के लिए)", hinglish: "Mahine (shishu ke liye)" },
  "family.dob": { en: "Date of birth", hi: "जन्म की तारीख़", hinglish: "Janm ki taareekh" },
  "family.useDob": { en: "I know the date of birth", hi: "मुझे जन्म की तारीख़ पता है", hinglish: "Mujhe janm ki taareekh pata hai" },
  "family.useAge": { en: "Use age instead", hi: "उम्र भरें", hinglish: "Umar bharein" },
  "family.sex": { en: "Sex", hi: "लिंग", hinglish: "Ling" },
  "family.sex.F": { en: "Female", hi: "महिला", hinglish: "Mahila" },
  "family.sex.M": { en: "Male", hi: "पुरुष", hinglish: "Purush" },
  "family.sex.X": { en: "Another sex", hi: "अन्य", hinglish: "Anya" },
  "family.pregnancy": { en: "Are they pregnant?", hi: "क्या वे गर्भवती हैं?", hinglish: "Kya woh garbhvati hain?" },
  "family.pregnancy.pregnant": { en: "Yes", hi: "हाँ", hinglish: "Haan" },
  "family.pregnancy.not_pregnant": { en: "No", hi: "नहीं", hinglish: "Nahin" },
  "family.pregnancy.unknown": { en: "Not sure", hi: "पक्का नहीं", hinglish: "Pakka nahin" },
  "family.consent.permission": {
    en: "I have this person's permission to share their health information.",
    hi: "इस व्यक्ति की अनुमति मेरे पास है कि मैं उनकी स्वास्थ्य जानकारी साझा करूँ।",
    hinglish: "Is vyakti ki anumati mere paas hai ki main unki swasthya jaankari saajha karoon.",
  },
  "family.consent.guardian": {
    en: "I am their parent or guardian.",
    hi: "मैं उनका माता-पिता या अभिभावक हूँ।",
    hinglish: "Main unka mata-pita ya abhibhavak hoon.",
  },
  "family.save": { en: "Add person", hi: "व्यक्ति जोड़ें", hinglish: "Vyakti jodein" },
  "family.saving": { en: "Adding…", hi: "जोड़ रहे हैं…", hinglish: "Jod rahe hain…" },
  "family.cancel": { en: "Cancel", hi: "रद्द करें", hinglish: "Radd karein" },
  "family.needName": { en: "Please enter a name.", hi: "कृपया नाम लिखें।", hinglish: "Kripya naam likhein." },
  "family.needAge": { en: "Please enter an age or a date of birth.", hi: "कृपया उम्र या जन्म की तारीख़ भरें।", hinglish: "Kripya umar ya janm ki taareekh bharein." },
  "family.needSex": { en: "Please choose a sex.", hi: "कृपया लिंग चुनें।", hinglish: "Kripya ling chunein." },
  "family.needConsent": { en: "Please tick the box to continue.", hi: "आगे बढ़ने के लिए बॉक्स पर टिक करें।", hinglish: "Aage badhne ke liye box par tick karein." },
  "family.failed": { en: "We could not add this person. Please try again.", hi: "हम इस व्यक्ति को नहीं जोड़ पाए। कृपया फिर कोशिश करें।", hinglish: "Hum is vyakti ko nahin jod paaye. Kripya phir koshish karein." },
  "family.limit": { en: "You can add up to {n} people.", hi: "आप {n} लोगों तक को जोड़ सकते हैं।", hinglish: "Aap {n} logon tak ko jod sakte hain." },
  "family.manage.title": { en: "Family", hi: "परिवार", hinglish: "Parivaar" },
  "family.manage.intro": {
    en: "Add the people you look after. Each person's reports are kept separate.",
    hi: "जिनकी आप देखभाल करते हैं उन्हें जोड़ें। हर व्यक्ति की रिपोर्ट अलग रखी जाती हैं।",
    hinglish: "Jinki aap dekhbhaal karte hain unhein jodein. Har vyakti ki reports alag rakhi jaati hain.",
  },
  "family.manage.remove": { en: "Remove", hi: "हटाएँ", hinglish: "Hatayein" },
  "family.manage.removeSure": { en: "Remove {name}? Their earlier reports stay.", hi: "{name} को हटाएँ? उनकी पुरानी रिपोर्ट रहेंगी।", hinglish: "{name} ko hatayein? Unki purani reports rahengi." },
  "family.manage.confirm": { en: "Yes, remove", hi: "हाँ, हटाएँ", hinglish: "Haan, hatayein" },
  "family.manage.edit": { en: "Edit", hi: "बदलें", hinglish: "Badlein" },
  "family.trends.show": { en: "Progress over time", hi: "समय के साथ बदलाव", hinglish: "Samay ke saath badlaav" },
  "family.trends.hide": { en: "Hide progress", hi: "बदलाव छिपाएँ", hinglish: "Badlaav chhupayein" },
  "family.trends.loading": { en: "Looking at the reports…", hi: "रिपोर्ट देखी जा रही हैं…", hinglish: "Reports dekhi ja rahi hain…" },
  "family.trends.failed": { en: "We could not load this right now.", hi: "यह अभी लोड नहीं हो सका।", hinglish: "Yeh abhi load nahin ho saka." },
  "family.trends.empty": {
    en: "Nothing to compare yet. When the same test appears in two or more reports on different dates, it will show here.",
    hi: "अभी तुलना के लिए कुछ नहीं है। जब एक ही जाँच दो या अधिक रिपोर्ट में अलग तारीख़ों पर दिखेगी, तो वह यहाँ दिखेगी।",
    hinglish: "Abhi tulna ke liye kuchh nahin hai. Jab ek hi jaanch do ya adhik reports mein alag taareekhon par dikhegi, to woh yahan dikhegi.",
  },
  "family.trends.range": { en: "Lab's printed range: {low} to {high}", hi: "लैब की छपी सीमा: {low} से {high}", hinglish: "Lab ki chhapi seema: {low} se {high}" },
  "family.trends.note": {
    en: "These are numbers from your own reports, not advice. Your doctor can tell you what a change means for you.",
    hi: "ये आपकी अपनी रिपोर्ट की संख्याएँ हैं, सलाह नहीं। बदलाव का मतलब आपके लिए क्या है, यह आपके डॉक्टर बता सकते हैं।",
    hinglish: "Yeh aapki apni reports ki sankhyaen hain, salaah nahin. Badlaav ka matlab aapke liye kya hai, yeh aapke doctor bata sakte hain.",
  },
  "family.manage.save": { en: "Save", hi: "सहेजें", hinglish: "Sahejein" },
  "family.manage.yourself": { en: "This is you. Change your details under Patient details.", hi: "यह आप हैं। अपना ब्यौरा \"मरीज़ का ब्यौरा\" में बदलें।", hinglish: "Yeh aap hain. Apna byora \"Patient details\" mein badlein." },
  "family.manage.failed": { en: "We could not save that. Please try again.", hi: "हम इसे सहेज नहीं पाए। कृपया फिर कोशिश करें।", hinglish: "Hum ise sahej nahin paaye. Kripya phir koshish karein." },
  "family.loadFailed": { en: "We could not show your family just now.", hi: "हम अभी आपका परिवार नहीं दिखा पाए।", hinglish: "Hum abhi aapka parivaar nahin dikha paaye." },
  "family.ageYearsOld": { en: "{n} years", hi: "{n} साल", hinglish: "{n} saal" },
  "family.ageMonthsOld": { en: "{n} months", hi: "{n} महीने", hinglish: "{n} mahine" },
};

export const FAMILY_CONSENT_VERSION = "family-v1";

/** One family string in a language; English is the fallback, then the key itself. */
export function tf(key: string, vars: Record<string, string | number> = {}, lang: Lang = "en"): string {
  const entry = FAMILY[key];
  const template = (lang === "en" ? undefined : entry?.[lang]) ?? entry?.en ?? key;
  return template.replace(/\{(\w+)\}/g, (_, name: string) => String(vars[name] ?? `{${name}}`));
}
