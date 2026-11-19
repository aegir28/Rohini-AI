import type { Lang } from "@/domain/case-report";

/**
 * First-use help, the Help page, and the share, rate and feedback rows. Plain words, never a promise: Rohini AI helps a
 * person prepare for their doctor and is not a doctor.
 */
type Entry = { en: string; hi: string; hinglish: string };
export const HELP: Record<string, Entry> = {
  // ── the first-use tour (three steps)
  "tour.1.title": { en: "Add your reports", hi: "अपनी रिपोर्ट जोड़ें", hinglish: "Apni reports jodein" },
  "tour.1.body": {
    en: "Take a photo or add a PDF of your lab report, prescription or discharge papers.",
    hi: "अपनी लैब रिपोर्ट, पर्चे या डिस्चार्ज पेपर की फ़ोटो लें या PDF जोड़ें।",
    hinglish: "Apni lab report, prescription ya discharge papers ki photo lein ya PDF jodein.",
  },
  "tour.2.title": { en: "Get a short answer", hi: "छोटा सा जवाब पाएँ", hinglish: "Chhota sa jawab paayein" },
  "tour.2.body": {
    en: "In a few minutes you get a plain summary, what looks unclear or missing, and questions to ask your doctor.",
    hi: "कुछ ही मिनटों में आपको सरल सार, क्या साफ़ नहीं है या छूटा है, और डॉक्टर से पूछने के सवाल मिलते हैं।",
    hinglish: "Kuch hi minute mein aapko saral saar, kya saaf nahin hai ya chhoota hai, aur doctor se poochne ke sawaal milte hain.",
  },
  "tour.3.title": { en: "Take it to a doctor", hi: "इसे डॉक्टर तक ले जाएँ", hinglish: "Ise doctor tak le jaayein" },
  "tour.3.body": {
    en: "Send it to a clinic near you, or share a link with your doctor. Your records are private: only you, and a clinic you choose, can open them.",
    hi: "इसे अपने पास के क्लीनिक को भेजें, या अपने डॉक्टर को लिंक दें। आपकी रिपोर्ट निजी हैं: सिर्फ़ आप, और आपका चुना हुआ क्लीनिक उन्हें खोल सकता है।",
    hinglish: "Ise apne paas ke clinic ko bhejein, ya apne doctor ko link dein. Aapki reports private hain: sirf aap, aur aapka chuna hua clinic unhein khol sakta hai.",
  },
  "tour.step": { en: "Step {n} of {total}", hi: "चरण {n} / {total}", hinglish: "Step {n} / {total}" },
  "tour.next": { en: "Next", hi: "आगे", hinglish: "Aage" },
  "tour.start": { en: "Get started", hi: "शुरू करें", hinglish: "Shuru karein" },
  "tour.skip": { en: "Skip", hi: "छोड़ें", hinglish: "Chhodein" },
  "tour.replay": { en: "Show the quick tour again", hi: "छोटा परिचय फिर दिखाएँ", hinglish: "Chhota parichay phir dikhayein" },

  // ── the Help page
  "help.title": { en: "Help", hi: "मदद", hinglish: "Madad" },
  "help.intro": { en: "Short answers to common questions.", hi: "आम सवालों के छोटे जवाब।", hinglish: "Aam sawaalon ke chhote jawab." },
  "help.q1": { en: "What is Rohini AI?", hi: "Rohini AI क्या है?", hinglish: "Rohini AI kya hai?" },
  "help.a1": {
    en: "A tool that helps you understand your medical reports and prepare for your doctor visit. It is not a doctor.",
    hi: "एक टूल जो आपकी मेडिकल रिपोर्ट समझने और डॉक्टर के पास जाने की तैयारी में मदद करता है। यह डॉक्टर नहीं है।",
    hinglish: "Ek tool jo aapki medical reports samajhne aur doctor ke paas jaane ki taiyaari mein madad karta hai. Yeh doctor nahin hai.",
  },
  "help.q2": { en: "Does it diagnose me or tell me what medicine to take?", hi: "क्या यह बीमारी बताता है या दवा सुझाता है?", hinglish: "Kya yeh bimaari batata hai ya dawa sujhata hai?" },
  "help.a2": {
    en: "No. It never prescribes or changes treatment, and it can make mistakes. Always check with a qualified doctor. In an emergency call 112 or 108.",
    hi: "नहीं। यह कभी दवा नहीं लिखता या इलाज नहीं बदलता, और इसमें गलती हो सकती है। हमेशा योग्य डॉक्टर से जाँच करें। आपातकाल में 112 या 108 पर कॉल करें।",
    hinglish: "Nahin. Yeh kabhi dawa nahin likhta ya ilaaj nahin badalta, aur ismein galti ho sakti hai. Hamesha yogya doctor se check karein. Emergency mein 112 ya 108 par call karein.",
  },
  "help.q3": { en: "How do I add my reports?", hi: "रिपोर्ट कैसे जोड़ूँ?", hinglish: "Reports kaise jodoon?" },
  "help.a3": {
    en: "Tap New case, say what worries you, then add your reports as photos or PDFs.",
    hi: "नया केस दबाएँ, बताएँ कि आपको क्या चिंता है, फिर रिपोर्ट को फ़ोटो या PDF के रूप में जोड़ें।",
    hinglish: "New case dabayein, bataayein ki aapko kya chinta hai, phir reports ko photo ya PDF ke roop mein jodein.",
  },
  "help.q4": { en: "What does \"Uncertain\" mean?", hi: "\"अनिश्चित\" का क्या मतलब है?", hinglish: "\"Uncertain\" ka kya matlab hai?" },
  "help.a4": {
    en: "Your reports do not give a clear answer, or something was hard to read. We tell you instead of guessing.",
    hi: "आपकी रिपोर्ट साफ़ जवाब नहीं देतीं, या कुछ पढ़ना मुश्किल था। हम अंदाज़ा लगाने के बजाय आपको बता देते हैं।",
    hinglish: "Aapki reports saaf jawab nahin deti, ya kuch padhna mushkil tha. Hum andaaza lagane ke bajaay aapko bata dete hain.",
  },
  "help.q5": { en: "How do I send my case to a clinic?", hi: "अपना केस क्लीनिक को कैसे भेजूँ?", hinglish: "Apna case clinic ko kaise bhejoon?" },
  "help.a5": {
    en: "Open a finished case and tap Send this to a clinic near me, or open Nearby and tap Request appointment. Nothing is sent until you agree.",
    hi: "पूरा हुआ केस खोलें और \"मेरे पास के क्लीनिक को भेजें\" दबाएँ, या पास की देखभाल खोलकर \"अपॉइंटमेंट माँगें\" दबाएँ। आपकी सहमति के बिना कुछ नहीं भेजा जाता।",
    hinglish: "Poora hua case kholein aur \"Mere paas ke clinic ko bhejein\" dabayein, ya Nearby kholkar \"Appointment maangein\" dabayein. Aapki sahmati ke bina kuch nahin bheja jaata.",
  },
  "help.q6": { en: "Who can see my reports?", hi: "मेरी रिपोर्ट कौन देख सकता है?", hinglish: "Meri reports kaun dekh sakta hai?" },
  "help.a6": {
    en: "Only you. A clinic can open a case only if you send it to that clinic.",
    hi: "सिर्फ़ आप। कोई क्लीनिक केस तभी खोल सकता है जब आप उसे उसी क्लीनिक को भेजें।",
    hinglish: "Sirf aap. Koi clinic case tabhi khol sakta hai jab aap use usi clinic ko bhejein.",
  },
  "help.q7": { en: "How do I delete my data?", hi: "मेरा डेटा कैसे मिटाऊँ?", hinglish: "Mera data kaise mitaoon?" },
  "help.a7": {
    en: "Settings, then Storage and data, then Delete account.",
    hi: "सेटिंग्स, फिर स्टोरेज और डेटा, फिर अकाउंट हटाएँ।",
    hinglish: "Settings, phir Storage and data, phir Delete account.",
  },
  "help.q8": { en: "How do I change the language?", hi: "भाषा कैसे बदलूँ?", hinglish: "Bhasha kaise badloon?" },
  "help.a8": {
    en: "Settings, then Language. English, Hindi and Hinglish are available.",
    hi: "सेटिंग्स, फिर भाषा। अंग्रेज़ी, हिन्दी और हिंग्लिश उपलब्ध हैं।",
    hinglish: "Settings, phir Language. English, Hindi aur Hinglish available hain.",
  },
  "help.contact": { en: "Still stuck? Email us:", hi: "अभी भी दिक्कत है? हमें ईमेल करें:", hinglish: "Abhi bhi dikkat hai? Humein email karein:" },

  // ── Settings rows
  "about.group": { en: "Help and about", hi: "मदद और जानकारी", hinglish: "Madad aur jaankari" },
  "about.help": { en: "Help and how it works", hi: "मदद और यह कैसे काम करता है", hinglish: "Madad aur yeh kaise kaam karta hai" },
  "about.rate": { en: "Rate Rohini AI", hi: "Rohini AI को रेट करें", hinglish: "Rohini AI ko rate karein" },
  "about.share": { en: "Share Rohini AI", hi: "Rohini AI शेयर करें", hinglish: "Rohini AI share karein" },
  "about.feedback": { en: "Send feedback", hi: "सुझाव भेजें", hinglish: "Suggestion bhejein" },
  "about.feedbackSubject": { en: "Rohini AI feedback", hi: "Rohini AI सुझाव", hinglish: "Rohini AI feedback" },

  // ── sharing the app
  "share.title": { en: "Share Rohini AI", hi: "Rohini AI शेयर करें", hinglish: "Rohini AI share karein" },
  "share.text": {
    en: "Rohini AI helps you understand your medical reports and prepare for your doctor visit. Get it on Google Play: {link}",
    hi: "Rohini AI आपकी मेडिकल रिपोर्ट समझने और डॉक्टर के पास जाने की तैयारी में मदद करता है। Google Play पर पाएँ: {link}",
    hinglish: "Rohini AI aapki medical reports samajhne aur doctor ke paas jaane ki taiyaari mein madad karta hai. Google Play par paayein: {link}",
  },
  "share.native": { en: "Share with another app", hi: "किसी और ऐप से शेयर करें", hinglish: "Kisi aur app se share karein" },
  "share.whatsapp": { en: "Share on WhatsApp", hi: "WhatsApp पर शेयर करें", hinglish: "WhatsApp par share karein" },
  "share.copy": { en: "Copy link", hi: "लिंक कॉपी करें", hinglish: "Link copy karein" },
  "share.copied": { en: "Copied", hi: "कॉपी हो गया", hinglish: "Copy ho gaya" },

  // ── the one-time rating card
  "rate.title": { en: "Is Rohini AI helping you?", hi: "क्या Rohini AI आपकी मदद कर रहा है?", hinglish: "Kya Rohini AI aapki madad kar raha hai?" },
  "rate.body": {
    en: "A short rating on Google Play helps other families find it.",
    hi: "Google Play पर एक छोटी रेटिंग दूसरे परिवारों को इसे ढूँढने में मदद करती है।",
    hinglish: "Google Play par ek chhoti rating doosre parivaaron ko ise dhoondhne mein madad karti hai.",
  },
  "rate.go": { en: "Rate on Google Play", hi: "Google Play पर रेट करें", hinglish: "Google Play par rate karein" },
  "rate.later": { en: "Not now", hi: "अभी नहीं", hinglish: "Abhi nahin" },

  // ── the sign-in screen
  "login.language": { en: "Language", hi: "भाषा", hinglish: "Bhasha" },
};

export function thp(key: string, vars: Record<string, string | number> = {}, lang: Lang = "en"): string {
  const entry = HELP[key];
  const template = (lang === "en" ? undefined : entry?.[lang]) ?? entry?.en ?? key;
  return template.replace(/\{(\w+)\}/g, (_, name: string) => String(vars[name] ?? `{${name}}`));
}
