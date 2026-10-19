import type { Lang } from "@/domain/case-report";

/**
 * The words of "Ask about your case", in the three languages the report uses. The UI catalogue is English only, so (like
 * the evidence and family strings) these live beside it; English is the fallback. Plain words, never technical.
 * The replies themselves come from the server in the person's language; only the frame around them is here.
 */
type Entry = { en: string; hi: string; hinglish: string };
export const CHAT: Record<string, Entry> = {
  "chat.ask": { en: "Ask", hi: "पूछें", hinglish: "Poochein" },
  "chat.askLong": { en: "Ask about your case", hi: "अपने केस के बारे में पूछें", hinglish: "Apne case ke baare mein poochein" },
  "chat.title": { en: "Ask about your case", hi: "अपने केस के बारे में पूछें", hinglish: "Apne case ke baare mein poochein" },
  "chat.note": {
    en: "Agent Jenny helps you prepare for your doctor. It is not a doctor.",
    hi: "Agent Jenny आपको डॉक्टर से मिलने की तैयारी में मदद करता है। यह डॉक्टर नहीं है।",
    hinglish: "Agent Jenny aapko doctor se milne ki taiyaari mein madad karta hai. Yeh doctor nahin hai.",
  },
  "chat.suggest.1": { en: "What are my main findings?", hi: "मेरे मुख्य नतीजे क्या हैं?", hinglish: "Mere mukhya nateeje kya hain?" },
  "chat.suggest.2": {
    en: "What is each medicine in my prescription for?",
    hi: "मेरी पर्ची की हर दवा किसलिए है?",
    hinglish: "Meri parchi ki har dawai kisliye hai?",
  },
  "chat.suggest.3": { en: "What should I ask my doctor?", hi: "मुझे अपने डॉक्टर से क्या पूछना चाहिए?", hinglish: "Mujhe apne doctor se kya poochna chahiye?" },
  "chat.left.many": { en: "{n} questions left", hi: "{n} सवाल बाकी", hinglish: "{n} sawaal baaki" },
  "chat.left.one": { en: "1 question left", hi: "1 सवाल बाकी", hinglish: "1 sawaal baaki" },
  "chat.left.none": { en: "No questions left for this case", hi: "इस केस के लिए कोई सवाल बाकी नहीं", hinglish: "Is case ke liye koi sawaal baaki nahin" },
  "chat.placeholder": { en: "Ask a short question about your report", hi: "अपनी रिपोर्ट के बारे में छोटा सवाल पूछें", hinglish: "Apni report ke baare mein chhota sawaal poochein" },
  "chat.send": { en: "Send", hi: "भेजें", hinglish: "Bhejein" },
  "chat.sending": { en: "Thinking…", hi: "सोच रहे हैं…", hinglish: "Soch rahe hain…" },
  "chat.empty": {
    en: "Ask me about what your report says. Tap a question to start.",
    hi: "आपकी रिपोर्ट में क्या लिखा है, यह मुझसे पूछें। शुरू करने के लिए कोई सवाल दबाएँ।",
    hinglish: "Aapki report mein kya likha hai, yeh mujhse poochein. Shuru karne ke liye koi sawaal dabayein.",
  },
  "chat.retry": { en: "Please try again in a moment.", hi: "कृपया थोड़ी देर में फिर कोशिश करें।", hinglish: "Kripya thodi der mein phir koshish karein." },
  "chat.close": { en: "Close", hi: "बंद करें", hinglish: "Band karein" },
  "chat.you": { en: "You", hi: "आप", hinglish: "Aap" },
  "chat.sevo": { en: "Agent Jenny", hi: "Agent Jenny", hinglish: "Agent Jenny" },
  "chat.background": { en: "General background (draft): {titles}", hi: "सामान्य जानकारी (मसौदा): {titles}", hinglish: "Aam jaankari (draft): {titles}" },
  "chat.offline": {
    en: "I can't answer right now, but this may be what you are looking for:",
    hi: "मैं अभी जवाब नहीं दे सकता, लेकिन शायद आप यह ढूँढ रहे हैं:",
    hinglish: "Main abhi jawab nahin de sakta, lekin shayad aap yeh dhoondh rahe hain:",
  },
  "chat.section.report": { en: "Your report", hi: "आपकी रिपोर्ट", hinglish: "Aapki report" },
  "chat.section.questions": { en: "Questions for your doctor", hi: "डॉक्टर के लिए सवाल", hinglish: "Doctor ke liye sawaal" },
  "chat.section.secondOpinion": { en: "Second opinion", hi: "दूसरी राय", hinglish: "Doosri raay" },
  "chat.section.documents": { en: "Your documents", hi: "आपके दस्तावेज़", hinglish: "Aapke documents" },
};

export function tc(key: string, vars: Record<string, string | number> = {}, lang: Lang = "en"): string {
  const entry = CHAT[key];
  const template = (lang === "en" ? undefined : entry?.[lang]) ?? entry?.en ?? key;
  return template.replace(/\{(\w+)\}/g, (_, name: string) => String(vars[name] ?? `{${name}}`));
}

/** "5 questions left", "1 question left" or "No questions left", in a language. */
export function questionsLeft(n: number, lang: Lang): string {
  return n <= 0 ? tc("chat.left.none", {}, lang) : n === 1 ? tc("chat.left.one", {}, lang) : tc("chat.left.many", { n }, lang);
}
