import type { Lang } from "@/domain/case-report";

/** The fixed words of the dashboard, in the three report languages. Wording is written by the SevoAI team. */
const T = {
  found: { en: "What we found", hi: "हमें क्या मिला", hinglish: "Humein kya mila" },
  nextSteps: { en: "Who to see first, and what to ask about", hi: "पहले किसे दिखाएँ और क्या पूछें", hinglish: "Pehle kise dikhayein aur kya poochein" },
  which: { en: "Which", hi: "कौन-से", hinglish: "Kaun se" },
  points: { en: "In short", hi: "संक्षेप में", hinglish: "Sankshep mein" },
  charts: { en: "The picture", hi: "तस्वीर में", hinglish: "Tasveer mein" },
  details: { en: "Details", hi: "ब्यौरा", hinglish: "Byora" },
  discuss: { en: "Things to discuss", hi: "बात करने के मुद्दे", hinglish: "Baat karne ke mudde" },
  tests: { en: "Tests", hi: "जाँचें", hinglish: "Jaanchein" },
  medicines: { en: "Medicines", hi: "दवाइयाँ", hinglish: "Dawaiyan" },
  usual: { en: "Your treatment and usual practice", hi: "आपका इलाज और आम तरीक़ा", hinglish: "Aapka ilaaj aur aam tareeka" },
  specialist: { en: "Which doctor, and what to bring", hi: "कौन-सा डॉक्टर और क्या ले जाएँ", hinglish: "Kaun sa doctor aur kya le jaayein" },
  bring: { en: "What to bring", hi: "क्या ले जाएँ", hinglish: "Kya le jaayein" },
  questions: { en: "Questions to ask", hi: "पूछने के सवाल", hinglish: "Poochne ke sawaal" },
  current: { en: "For your current doctor", hi: "आपके मौजूदा डॉक्टर के लिए", hinglish: "Aapke maujooda doctor ke liye" },
  second: { en: "For the second-opinion doctor", hi: "दूसरी राय वाले डॉक्टर के लिए", hinglish: "Doosri raay wale doctor ke liye" },
  copy: { en: "Copy", hi: "कॉपी करें", hinglish: "Copy karein" },
  copied: { en: "Copied", hi: "कॉपी हो गया", hinglish: "Copy ho gaya" },
  showing: { en: "Showing only", hi: "सिर्फ़ यह दिख रहा है", hinglish: "Sirf yeh dikh raha hai" },
  clear: { en: "Show everything", hi: "सब दिखाएँ", hinglish: "Sab dikhayein" },
  nothing: { en: "Nothing here matches.", hi: "इससे कुछ मेल नहीं खाता।", hinglish: "Isse kuch mel nahin khaata." },
  tapHint: { en: "Tap a card or a chart to filter the rest.", hi: "बाकी को छाँटने के लिए कार्ड या चार्ट दबाएँ।", hinglish: "Baaki ko chhaantne ke liye card ya chart dabayein." },
  textVersion: { en: "Text version", hi: "लिखित रूप", hinglish: "Likhit roop" },
  cannotJudge: { en: "Cannot be judged (no normal range printed)", hi: "परखा नहीं जा सकता (सामान्य सीमा नहीं छपी)", hinglish: "Parkha nahin ja sakta (normal range nahin chhapi)" },
  seekHelp: { en: "When to get help", hi: "मदद कब लें", hinglish: "Madad kab lein" },
  important: { en: "Important", hi: "ज़रूरी बात", hinglish: "Zaroori baat" },
  urgent: { en: "Seek urgent care now", hi: "तुरंत आपातकालीन मदद लें", hinglish: "Turant emergency madad lein" },
  aiBadge: { en: "AI observation - needs clinician confirmation", hi: "AI अवलोकन - डॉक्टर की पुष्टि ज़रूरी", hinglish: "AI observation - doctor ki pushti zaroori" },
  inRecords: { en: "In the records", hi: "रिकॉर्ड में है", hinglish: "Record mein hai" },
  notFound: { en: "Not found", hi: "नहीं मिला", hinglish: "Nahin mila" },
  askLabel: { en: "Ask", hi: "पूछें", hinglish: "Poochein" },
} as const;

export type UiKey = keyof typeof T;
export const ui = (lang: Lang, key: UiKey): string => T[key][lang];
