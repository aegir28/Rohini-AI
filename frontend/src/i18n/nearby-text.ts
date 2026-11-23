import type { Lang } from "@/domain/case-report";

/**
 * "Find care near you": hospitals, clinics, labs and doctors tied up with Rohini AI, shown by distance. Plain
 * words, never a sales pitch; the person always sees why a listing is there (featured ones say so).
 */
type Entry = { en: string; hi: string; hinglish: string };
export const NEARBY: Record<string, Entry> = {
  "nearby.title": { en: "Find care near you", hi: "आपके पास की देखभाल", hinglish: "Aapke paas ki care" },
  "nearby.intro": {
    en: "Hospitals, clinics and labs that work with Rohini AI, nearest first.",
    hi: "वे अस्पताल, क्लीनिक और लैब जो Rohini AI के साथ काम करते हैं, सबसे पास वाले पहले।",
    hinglish: "Woh hospital, clinic aur lab jo Rohini AI ke saath kaam karte hain, sabse paas waale pehle.",
  },
  "nearby.firstTitle": { en: "Doctors and clinics near you", hi: "आपके पास के डॉक्टर और क्लीनिक", hinglish: "Aapke paas ke doctor aur clinic" },
  "nearby.firstBody": {
    en: "Allow your location and we will show the clinics and hospitals closest to you, so you can call, get directions or send them your case.",
    hi: "लोकेशन की अनुमति दें और हम आपके सबसे पास के क्लीनिक और अस्पताल दिखाएँगे, ताकि आप कॉल कर सकें, रास्ता देख सकें या उन्हें अपना केस भेज सकें।",
    hinglish: "Location allow karein aur hum aapke sabse paas ke clinic aur hospital dikhayenge, taaki aap call kar sakein, directions dekh sakein ya unhein apna case bhej sakein.",
  },
  "nearby.notNow": { en: "Not now", hi: "अभी नहीं", hinglish: "Abhi nahin" },
  "nearby.allow": { en: "Show nearby care", hi: "पास की देखभाल दिखाएँ", hinglish: "Paas ki care dikhayein" },
  "nearby.allowBody": {
    en: "We send your location to our server only to sort this list by distance. It is not saved to your account.",
    hi: "हम आपकी लोकेशन सिर्फ़ इस सूची को दूरी के हिसाब से क्रम में लगाने के लिए अपने सर्वर को भेजते हैं। इसे आपके खाते में सहेजा नहीं जाता।",
    hinglish: "Hum aapki location sirf is list ko distance ke hisaab se sort karne ke liye apne server ko bhejte hain. Ise aapke account mein save nahin kiya jaata.",
  },

  "nearby.loading": { en: "Finding care near you…", hi: "पास की देखभाल खोजी जा रही है…", hinglish: "Paas ki care khoji ja rahi hai…" },
  "nearby.denied": {
    en: "Location is off, so this shows care around a default area instead of exactly near you.",
    hi: "लोकेशन बंद है, इसलिए यह आपके ठीक पास के बजाय एक सामान्य क्षेत्र की देखभाल दिखा रहा है।",
    hinglish: "Location band hai, isliye yeh aapke theek paas ki jagah ek default area ki care dikha raha hai.",
  },
  "nearby.empty": {
    en: "No tied-up care found nearby yet. We are adding more hospitals and clinics every month.",
    hi: "अभी पास में कोई जुड़ा हुआ अस्पताल या क्लीनिक नहीं मिला। हम हर महीने और जोड़ रहे हैं।",
    hinglish: "Abhi paas mein koi tied-up hospital ya clinic nahin mila. Hum har mahine aur jod rahe hain.",
  },
  "nearby.featured": { en: "Partner", hi: "पार्टनर", hinglish: "Partner" },
  "nearby.distance": { en: "{km} km away", hi: "{km} किमी दूर", hinglish: "{km} km door" },
  "nearby.call": { en: "Call", hi: "कॉल करें", hinglish: "Call karein" },
  "nearby.directions": { en: "Directions", hi: "रास्ता दिखाएँ", hinglish: "Raasta dikhayein" },
  "nearby.book": { en: "Book", hi: "बुक करें", hinglish: "Book karein" },
  "nearby.haveCode": {
    en: "Have a clinic code? Send your case to your clinic",
    hi: "क्लीनिक कोड है? अपने क्लीनिक को अपना केस भेजें",
    hinglish: "Clinic code hai? Apne clinic ko apna case bhejein",
  },
  "nearby.report": { en: "Report a problem", hi: "समस्या बताएँ", hinglish: "Problem batayein" },
  "nearby.reportAsk": { en: "What went wrong?", hi: "क्या गड़बड़ हुई?", hinglish: "Kya gadbad hui?" },
  "nearby.reason.no_answer": { en: "Nobody answered", hi: "किसी ने फ़ोन नहीं उठाया", hinglish: "Kisi ne phone nahin uthaya" },
  "nearby.reason.wrong_info": { en: "Wrong details", hi: "गलत जानकारी", hinglish: "Galat jaankari" },
  "nearby.reason.closed": { en: "It is closed", hi: "यह बंद है", hinglish: "Yeh band hai" },
  "nearby.reason.other": { en: "Something else", hi: "कुछ और", hinglish: "Kuch aur" },
  "nearby.reported": {
    en: "Thank you. We will check this listing.",
    hi: "धन्यवाद। हम इस लिस्टिंग की जाँच करेंगे।",
    hinglish: "Dhanyavaad. Hum is listing ko check karenge.",
  },
  "nearby.kind.hospital": { en: "Hospital", hi: "अस्पताल", hinglish: "Hospital" },
  "nearby.kind.clinic": { en: "Clinic", hi: "क्लीनिक", hinglish: "Clinic" },
  "nearby.kind.lab": { en: "Lab", hi: "लैब", hinglish: "Lab" },
  "nearby.kind.doctor": { en: "Doctor", hi: "डॉक्टर", hinglish: "Doctor" },
};

export function tn(key: string, vars: Record<string, string | number> = {}, lang: Lang = "en"): string {
  const entry = NEARBY[key];
  const template = (lang === "en" ? undefined : entry?.[lang]) ?? entry?.en ?? key;
  return template.replace(/\{(\w+)\}/g, (_, name: string) => String(vars[name] ?? `{${name}}`));
}
