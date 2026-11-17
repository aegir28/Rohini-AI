import type { Lang } from "@/domain/case-report";

/**
 * Every word of the Health Book screen, in the three languages the report uses. English is the fallback. The wording is
 * plain: it says what the records say, never what to do, and never how a review was made.
 */
type Entry = { en: string; hi: string; hinglish: string };
export const HEALTH_BOOK: Record<string, Entry> = {
  "book.title": { en: "Health book", hi: "हेल्थ बुक", hinglish: "Health book" },
  "book.intro": {
    en: "Everything your reports say, in one place. It fills itself in each time a review finishes.",
    hi: "आपकी रिपोर्ट जो कहती हैं, वह सब एक जगह। हर समीक्षा पूरी होने पर यह अपने आप भरती है।",
    hinglish: "Aapki reports jo kehti hain, woh sab ek jagah. Har review poora hone par yeh apne aap bharti hai.",
  },
  "book.who": { en: "Whose health book?", hi: "किसकी हेल्थ बुक?", hinglish: "Kiski health book?" },
  "book.loading": { en: "Opening the health book…", hi: "हेल्थ बुक खुल रही है…", hinglish: "Health book khul rahi hai…" },
  "book.failed": { en: "We could not open this right now. Please try again.", hi: "यह अभी नहीं खुल सका। कृपया फिर कोशिश करें।", hinglish: "Yeh abhi nahin khul saka. Kripya phir koshish karein." },
  "book.retry": { en: "Try again", hi: "फिर कोशिश करें", hinglish: "Phir koshish karein" },
  "book.empty.title": { en: "Nothing here yet", hi: "अभी यहाँ कुछ नहीं है", hinglish: "Abhi yahan kuchh nahin hai" },
  "book.empty.body": {
    en: "When a review of your records finishes, what it finds is added here by itself.",
    hi: "जब आपके रिकॉर्ड की समीक्षा पूरी होगी, तो उसमें मिली बातें यहाँ अपने आप जुड़ जाएँगी।",
    hinglish: "Jab aapke records ka review poora hoga, to usmein mili baatein yahan apne aap jud jaayengi.",
  },
  "book.empty.start": { en: "Start a review", hi: "समीक्षा शुरू करें", hinglish: "Review shuru karein" },
  "book.from.one": { en: "From 1 report", hi: "1 रिपोर्ट से", hinglish: "1 report se" },
  "book.from.many": { en: "From {n} reports, since {date}", hi: "{n} रिपोर्ट से, {date} से", hinglish: "{n} reports se, {date} se" },
  "book.visit.title": { en: "For your next doctor visit", hi: "डॉक्टर से अगली मुलाक़ात के लिए", hinglish: "Doctor se agli mulaqaat ke liye" },
  "book.ask.title": { en: "Questions still to ask", hi: "पूछने के लिए बचे सवाल", hinglish: "Poochhne ke liye bache sawaal" },
  "book.ask.line": { en: "{open} of {total} not asked yet", hi: "{total} में से {open} अभी नहीं पूछे", hinglish: "{total} mein se {open} abhi nahin poochhe" },
  "book.ask.open": { en: "Open questions", hi: "सवाल खोलें", hinglish: "Sawaal kholein" },
  "book.collect.title": { en: "Records worth collecting", hi: "ये काग़ज़ात इकट्ठा करना फ़ायदेमंद होगा", hinglish: "Ye kaagzaat ikattha karna faydemand hoga" },
  "book.collect.intro": {
    en: "Having these with you can help your next doctor or a second opinion.",
    hi: "ये आपके पास होना आपके अगले डॉक्टर या दूसरी राय में मदद कर सकता है।",
    hinglish: "Ye aapke paas hona aapke agle doctor ya doosri raay mein madad kar sakta hai.",
  },
  "book.collect.copy": { en: "Copy", hi: "कॉपी करें", hinglish: "Copy karein" },
  "book.collect.copied": { en: "Copied", hi: "कॉपी हो गया", hinglish: "Copy ho gaya" },
  "book.collect.share": { en: "Share this list", hi: "यह सूची शेयर करें", hinglish: "Yeh list share karein" },
  "book.tests.title": { en: "Tests your records asked for that are not in your records yet", hi: "वे जाँचें जो आपके रिकॉर्ड में लिखी हैं, पर जिनका नतीजा रिकॉर्ड में नहीं है", hinglish: "Woh jaanchein jo aapke records mein likhi hain, par jinka nateeja records mein nahin hai" },
  "book.meds.title": { en: "Medicines written in your records", hi: "आपके रिकॉर्ड में लिखी दवाएँ", hinglish: "Aapke records mein likhi dawaayein" },
  "book.meds.note": {
    en: "This is what your records say, with the date of the report. It may not be what is taken today. Show it to your doctor.",
    hi: "यह वही है जो आपके रिकॉर्ड में लिखा है, रिपोर्ट की तारीख़ के साथ। हो सकता है आज यही दवा न चल रही हो। इसे अपने डॉक्टर को दिखाएँ।",
    hinglish: "Yeh wahi hai jo aapke records mein likha hai, report ki taareekh ke saath. Ho sakta hai aaj yahi dawa na chal rahi ho. Ise apne doctor ko dikhayein.",
  },
  "book.meds.seen": { en: "In the report of {date}", hi: "{date} की रिपोर्ट में", hinglish: "{date} ki report mein" },
  "book.trends.title": { en: "How your test results moved", hi: "आपकी जाँच के नतीजे कैसे बदले", hinglish: "Aapki jaanch ke nateeje kaise badle" },
  "book.trends.range": { en: "Lab's printed range: {low} to {high}", hi: "लैब की छपी सीमा: {low} से {high}", hinglish: "Lab ki chhapi seema: {low} se {high}" },
  "book.trends.empty": {
    en: "When the same test appears in two or more reports on different dates, it will show here.",
    hi: "जब एक ही जाँच दो या अधिक रिपोर्ट में अलग तारीख़ों पर दिखेगी, तो वह यहाँ दिखेगी।",
    hinglish: "Jab ek hi jaanch do ya adhik reports mein alag taareekhon par dikhegi, to woh yahan dikhegi.",
  },
  "book.history.title": { en: "What happened, and when", hi: "क्या हुआ, और कब", hinglish: "Kya hua, aur kab" },
  "book.kind.event": { en: "Event", hi: "घटना", hinglish: "Ghatna" },
  "book.kind.imaging": { en: "Scan", hi: "स्कैन", hinglish: "Scan" },
  "book.kind.test": { en: "Test or note", hi: "जाँच या नोट", hinglish: "Jaanch ya note" },
  "book.kind.medicine": { en: "Medicine", hi: "दवा", hinglish: "Dawa" },
  "book.kind.symptom": { en: "Symptom", hi: "लक्षण", hinglish: "Lakshan" },
  "book.note": {
    en: "These are facts from your own reports, not advice. Your doctor can tell you what they mean for you.",
    hi: "ये आपकी अपनी रिपोर्ट के तथ्य हैं, सलाह नहीं। इनका आपके लिए क्या मतलब है, यह आपके डॉक्टर बता सकते हैं।",
    hinglish: "Yeh aapki apni reports ke tathya hain, salaah nahin. Inka aapke liye kya matlab hai, yeh aapke doctor bata sakte hain.",
  },
  "book.open": { en: "Health book", hi: "हेल्थ बुक", hinglish: "Health book" },
};

/** One Health Book string in a language; English is the fallback, then the key itself. */
export function tb(key: string, vars: Record<string, string | number> = {}, lang: Lang = "en"): string {
  const entry = HEALTH_BOOK[key];
  const template = (lang === "en" ? undefined : entry?.[lang]) ?? entry?.en ?? key;
  return template.replace(/\{(\w+)\}/g, (_, name: string) => String(vars[name] ?? `{${name}}`));
}

/** "12 May 2026" (or the Hindi form) from an ISO date, without a time-zone shift. */
export function bookDate(iso: string, lang: Lang = "en"): string {
  const [y, m, d] = iso.slice(0, 10).split("-").map(Number);
  if (!y || !m || !d) return iso;
  return new Intl.DateTimeFormat(lang === "hi" ? "hi-IN" : "en-IN", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" }).format(new Date(Date.UTC(y, m - 1, d)));
}
