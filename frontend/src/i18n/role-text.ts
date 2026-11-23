import type { Lang } from "@/domain/case-report";

/** The words for choosing and switching views. Plain, and the same in every view. */
type Entry = { en: string; hi: string; hinglish: string };
export const ROLE: Record<string, Entry> = {
  "role.title": { en: "How will you use Rohini AI?", hi: "आप Rohini AI का उपयोग कैसे करेंगे?", hinglish: "Aap Rohini AI ka use kaise karenge?" },
  "role.intro": { en: "You can change this any time.", hi: "आप इसे कभी भी बदल सकते हैं।", hinglish: "Aap ise kabhi bhi badal sakte hain." },
  "role.patient": { en: "I am a patient or looking after family", hi: "मैं मरीज़ हूँ या परिवार की देखभाल करता/करती हूँ", hinglish: "Main patient hoon ya family ki dekhbhaal karta/karti hoon" },
  "role.patientHint": { en: "Understand reports, prepare for a second opinion, find care near me.", hi: "रिपोर्ट समझें, दूसरी राय की तैयारी करें, पास की देखभाल खोजें।", hinglish: "Reports samjhein, second opinion ki taiyari karein, paas ki care dhoondhein." },
  "role.partner": { en: "I am a doctor, clinic or hospital", hi: "मैं डॉक्टर, क्लीनिक या अस्पताल हूँ", hinglish: "Main doctor, clinic ya hospital hoon" },
  "role.partnerHint": { en: "Get patients' cases before they arrive and manage appointment requests.", hi: "मरीज़ों के आने से पहले उनके केस पाएँ और अपॉइंटमेंट अनुरोध संभालें।", hinglish: "Patients ke aane se pehle unke case paayein aur appointment requests sambhalein." },
  "role.switchTo.patient": { en: "Use as a patient", hi: "मरीज़ की तरह उपयोग करें", hinglish: "Patient ki tarah use karein" },
  "role.switchTo.partner": { en: "Open my clinic", hi: "मेरा क्लीनिक खोलें", hinglish: "Mera clinic kholein" },
  "role.switchTo.admin": { en: "Owner console", hi: "ओनर कंसोल", hinglish: "Owner console" },
  "role.forClinics": { en: "For doctors and clinics", hi: "डॉक्टरों और क्लीनिकों के लिए", hinglish: "Doctors aur clinics ke liye" },
  "role.viewing.patient": { en: "Patient view", hi: "मरीज़ व्यू", hinglish: "Patient view" },
  "role.viewing.partner": { en: "Clinic view", hi: "क्लीनिक व्यू", hinglish: "Clinic view" },
  "role.viewing.admin": { en: "Owner view", hi: "ओनर व्यू", hinglish: "Owner view" },
  "role.partnerNav.clinic": { en: "My clinic", hi: "मेरा क्लीनिक", hinglish: "Mera clinic" },
  "role.partnerNav.register": { en: "Register a clinic", hi: "क्लीनिक रजिस्टर करें", hinglish: "Clinic register karein" },
  "role.partnerNav.settings": { en: "Settings", hi: "सेटिंग्स", hinglish: "Settings" },
};

export function trl(key: string, vars: Record<string, string | number> = {}, lang: Lang = "en"): string {
  const entry = ROLE[key];
  const template = (lang === "en" ? undefined : entry?.[lang]) ?? entry?.en ?? key;
  return template.replace(/\{(\w+)\}/g, (_, name: string) => String(vars[name] ?? `{${name}}`));
}
