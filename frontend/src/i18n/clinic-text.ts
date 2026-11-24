import type { Lang } from "@/domain/case-report";

/**
 * A clinic's own workspace, and the page a patient reaches by scanning the clinic's code. Plain words: the doctor
 * sees an estimate labelled as an estimate, and a patient is told exactly who can open what they send.
 */
type Entry = { en: string; hi: string; hinglish: string };
export const CLINIC: Record<string, Entry> = {
  "clinic.title": { en: "Your clinic", hi: "आपका क्लीनिक", hinglish: "Aapka clinic" },
  "clinic.none": {
    en: "This account is not linked to a clinic yet. Ask the Rohini AI team to link it.",
    hi: "यह अकाउंट अभी किसी क्लीनिक से जुड़ा नहीं है। Rohini AI टीम से इसे जोड़ने के लिए कहें।",
    hinglish: "Yeh account abhi kisi clinic se juda nahin hai. Rohini AI team se ise jodne ko kahein.",
  },
  "clinic.trial": {
    en: "Free trial: {n} days left",
    hi: "मुफ़्त ट्रायल: {n} दिन बाकी",
    hinglish: "Free trial: {n} din baaki",
  },
  "clinic.trialOver": {
    en: "Your free trial has ended. Patients cannot send new cases until your plan starts.",
    hi: "आपका मुफ़्त ट्रायल खत्म हो गया है। आपका प्लान शुरू होने तक मरीज़ नए केस नहीं भेज सकते।",
    hinglish: "Aapka free trial khatam ho gaya hai. Aapka plan shuru hone tak patients naye case nahin bhej sakte.",
  },
  "clinic.active": { en: "Plan active", hi: "प्लान चालू है", hinglish: "Plan chalu hai" },
  "clinic.cancelled": {
    en: "Plan cancelled. Patients cannot send new cases.",
    hi: "प्लान रद्द है। मरीज़ नए केस नहीं भेज सकते।",
    hinglish: "Plan cancel hai. Patients naye case nahin bhej sakte.",
  },
  "clinic.statsTitle": { en: "Last 30 days", hi: "पिछले 30 दिन", hinglish: "Pichhle 30 din" },
  "clinic.received": { en: "Cases received", hi: "मिले केस", hinglish: "Mile case" },
  "clinic.opened": { en: "Cases opened", hi: "खोले गए केस", hinglish: "Khole gaye case" },
  "clinic.saved": { en: "Minutes saved (estimate)", hi: "बचे मिनट (अनुमान)", hinglish: "Bache minute (andaza)" },
  "clinic.savedNote": {
    en: "An estimate, not a measurement: about 2 minutes of history-taking for each case a doctor opened.",
    hi: "यह अनुमान है, माप नहीं: डॉक्टर द्वारा खोले गए हर केस पर लगभग 2 मिनट की हिस्ट्री लेने का समय।",
    hinglish: "Yeh andaza hai, naap nahin: doctor ne jo case khola uspar lagbhag 2 minute ki history lene ka time.",
  },
  "clinic.nearbyTitle": { en: "In nearby care", hi: "पास की देखभाल में", hinglish: "Nearby care mein" },
  "clinic.nearbyViewed": { en: "Saw your card", hi: "आपका कार्ड देखा", hinglish: "Aapka card dekha" },
  "clinic.nearbyCalled": { en: "Tapped call", hi: "कॉल दबाया", hinglish: "Call dabaya" },
  "clinic.nearbyDirections": { en: "Tapped directions", hi: "रास्ता दबाया", hinglish: "Raasta dabaya" },
  "clinic.nearbyBooked": { en: "Tapped book", hi: "बुक दबाया", hinglish: "Book dabaya" },
  "clinic.inboxTitle": { en: "Cases from your patients", hi: "आपके मरीज़ों के केस", hinglish: "Aapke patients ke case" },
  "clinic.inboxEmpty": {
    en: "Nothing yet. Share your link at reception so patients can send their case before they walk in.",
    hi: "अभी कुछ नहीं। रिसेप्शन पर अपना लिंक साझा करें ताकि मरीज़ आने से पहले अपना केस भेज सकें।",
    hinglish: "Abhi kuch nahin. Reception par apna link share karein taaki patients aane se pehle apna case bhej sakein.",
  },
  "clinic.new": { en: "New", hi: "नया", hinglish: "Naya" },
  "clinic.openedTag": { en: "Opened", hi: "खोला गया", hinglish: "Khola gaya" },
  "clinic.receivedAt": { en: "Received {when}", hi: "मिला {when}", hinglish: "Mila {when}" },
  "clinic.openCase": { en: "Open case", hi: "केस खोलें", hinglish: "Case kholein" },
  "clinic.back": { en: "Back to your clinic", hi: "अपने क्लीनिक पर वापस", hinglish: "Apne clinic par wapas" },
  "clinic.caseGone": {
    en: "This case is no longer available.",
    hi: "यह केस अब उपलब्ध नहीं है।",
    hinglish: "Yeh case ab available nahin hai.",
  },
  "clinic.shareTitle": { en: "Your patient sign", hi: "आपका मरीज़ साइन", hinglish: "Aapka patient sign" },
  "clinic.shareBody": {
    en: "A patient scans the QR code to install Rohini AI from Google Play, then enters your clinic code to send you their case. Print the sign, or share the link on WhatsApp.",
    hi: "मरीज़ QR कोड स्कैन करके Google Play से Rohini AI इंस्टॉल करता है, फिर आपका क्लीनिक कोड डालकर आपको अपना केस भेजता है। साइन प्रिंट करें, या लिंक WhatsApp पर साझा करें।",
    hinglish: "Patient QR code scan karke Google Play se Rohini AI install karta hai, phir aapka clinic code daalkar aapko apna case bhejta hai. Sign print karein, ya link WhatsApp par share karein.",
  },
  "clinic.codeLabel": { en: "Clinic code", hi: "क्लीनिक कोड", hinglish: "Clinic code" },
  "clinic.copy": { en: "Copy link", hi: "लिंक कॉपी करें", hinglish: "Link copy karein" },
  "clinic.copied": { en: "Copied", hi: "कॉपी हो गया", hinglish: "Copy ho gaya" },
  "clinic.qrLabel": { en: "QR code to send a case to {clinic}", hi: "{clinic} को केस भेजने का QR कोड", hinglish: "{clinic} ko case bhejne ka QR code" },
  "clinic.qrTest": {
    en: "Before you print it, scan it once with your own phone camera to check it opens the Rohini AI page on Google Play.",
    hi: "प्रिंट करने से पहले, अपने फ़ोन के कैमरे से एक बार स्कैन करके देखें कि Google Play पर Rohini AI का पेज खुलता है।",
    hinglish: "Print karne se pehle, apne phone ke camera se ek baar scan karke dekhein ki Google Play par Rohini AI ka page khulta hai.",
  },
  "clinic.print": { en: "Print sign", hi: "साइन प्रिंट करें", hinglish: "Sign print karein" },
  "clinic.signLine": {
    en: "Scan to install Rohini AI, then enter code {code} to send your case to {clinic}",
    hi: "Rohini AI इंस्टॉल करने के लिए स्कैन करें, फिर {clinic} को अपना केस भेजने के लिए कोड {code} डालें",
    hinglish: "Rohini AI install karne ke liye scan karein, phir {clinic} ko apna case bhejne ke liye code {code} daalein",
  },
  "clinic.whatsapp": { en: "Share on WhatsApp", hi: "WhatsApp पर साझा करें", hinglish: "WhatsApp par share karein" },
  "clinic.whatsappText": {
    en: "Install Rohini AI: {link} Then open it, tap Send to a clinic, and enter our clinic code {code} to send {clinic} your case before the visit.",
    hi: "Rohini AI इंस्टॉल करें: {link} फिर इसे खोलें, क्लीनिक को केस भेजें पर टैप करें, और आने से पहले {clinic} को अपना केस भेजने के लिए हमारा कोड {code} डालें।",
    hinglish: "Rohini AI install karein: {link} Phir ise kholein, Clinic ko case bhejein par tap karein, aur aane se pehle {clinic} ko apna case bhejne ke liye hamara code {code} daalein.",
  },
  "send.pageTitle": { en: "Send your case to a clinic", hi: "क्लीनिक को अपना केस भेजें", hinglish: "Clinic ko apna case bhejein" },
  "send.title": { en: "Send your case to {clinic}", hi: "{clinic} को अपना केस भेजें", hinglish: "{clinic} ko apna case bhejein" },
  "send.intro": {
    en: "Choose a finished case. The doctors at {clinic} will see the same report you see, before your visit.",
    hi: "एक पूरा हो चुका केस चुनें। {clinic} के डॉक्टर आपकी विज़िट से पहले वही रिपोर्ट देखेंगे जो आप देखते हैं।",
    hinglish: "Ek poora ho chuka case chunein. {clinic} ke doctors aapki visit se pehle wahi report dekhenge jo aap dekhte hain.",
  },
  "send.privacy": {
    en: "Only the people at {clinic} can open it.",
    hi: "केवल {clinic} के लोग ही इसे खोल सकते हैं।",
    hinglish: "Sirf {clinic} ke log hi ise khol sakte hain.",
  },
  "send.consent": {
    en: "I agree to send this case, which contains my health information, to {clinic}.",
    hi: "मैं यह केस, जिसमें मेरी स्वास्थ्य जानकारी है, {clinic} को भेजने के लिए सहमत हूँ।",
    hinglish: "Main yeh case, jisme meri health information hai, {clinic} ko bhejne ke liye sahmat hoon.",
  },
  "send.label": { en: "Your name or phone ending (optional)", hi: "आपका नाम या फ़ोन के आख़िरी अंक (वैकल्पिक)", hinglish: "Aapka naam ya phone ke aakhri ank (optional)" },
  "send.labelHint": {
    en: "So the desk can find your case. Only what you type here is shared.",
    hi: "ताकि डेस्क आपका केस ढूँढ सके। केवल वही साझा होता है जो आप यहाँ लिखते हैं।",
    hinglish: "Taaki desk aapka case dhoondh sake. Sirf wahi share hota hai jo aap yahan likhte hain.",
  },
  "clinic.aPatient": { en: "A patient", hi: "एक मरीज़", hinglish: "Ek patient" },
  "send.codeIntro": {
    en: "Enter the clinic code printed on the sign at reception.",
    hi: "रिसेप्शन पर लगे साइन पर छपा क्लीनिक कोड डालें।",
    hinglish: "Reception par lage sign par chhapa clinic code daalein.",
  },
  "send.codeGo": { en: "Continue", hi: "आगे बढ़ें", hinglish: "Aage badhein" },
  "send.send": { en: "Send to clinic", hi: "क्लीनिक को भेजें", hinglish: "Clinic ko bhejein" },
  "send.sending": { en: "Sending…", hi: "भेजा जा रहा है…", hinglish: "Bheja ja raha hai…" },
  "send.sent": {
    en: "Sent. {clinic} will see it before your visit.",
    hi: "भेज दिया। {clinic} इसे आपकी विज़िट से पहले देखेगा।",
    hinglish: "Bhej diya. {clinic} ise aapki visit se pehle dekhega.",
  },
  "send.none": {
    en: "You do not have a finished case yet. Start one, then come back to this page.",
    hi: "आपके पास अभी कोई पूरा हुआ केस नहीं है। एक शुरू करें, फिर इस पेज पर वापस आएँ।",
    hinglish: "Aapke paas abhi koi poora hua case nahin hai. Ek shuru karein, phir is page par wapas aayein.",
  },
  "send.start": { en: "Start a case", hi: "केस शुरू करें", hinglish: "Case shuru karein" },
  "send.closed": {
    en: "This clinic is not taking cases right now.",
    hi: "यह क्लीनिक अभी केस नहीं ले रहा है।",
    hinglish: "Yeh clinic abhi case nahin le raha hai.",
  },
  "send.error": {
    en: "We could not send that. Please try again.",
    hi: "हम इसे भेज नहीं पाए। कृपया फिर से कोशिश करें।",
    hinglish: "Hum ise bhej nahin paaye. Kripya phir se koshish karein.",
  },
  "clinic.pastDue": {
    en: "Payment not received. Fix it in Google Play to keep taking new cases.",
    hi: "भुगतान नहीं मिला। नए केस लेते रहने के लिए इसे Google Play में ठीक करें।",
    hinglish: "Payment nahin mila. Naye case lete rehne ke liye ise Google Play mein theek karein.",
  },
  "clinic.pastDueUntil": {
    en: "Payment not received. Fix it in Google Play by {date} to keep taking new cases.",
    hi: "भुगतान नहीं मिला। नए केस लेते रहने के लिए {date} तक इसे Google Play में ठीक करें।",
    hinglish: "Payment nahin mila. Naye case lete rehne ke liye {date} tak ise Google Play mein theek karein.",
  },
  "billing.title": { en: "Your plan", hi: "आपका प्लान", hinglish: "Aapka plan" },
  "billing.trialEnds": { en: "Free trial ends on {date}.", hi: "मुफ़्त ट्रायल {date} को खत्म होगा।", hinglish: "Free trial {date} ko khatam hoga." },
  "billing.trialOnce": {
    en: "The free trial is given once.",
    hi: "मुफ़्त ट्रायल एक ही बार मिलता है।",
    hinglish: "Free trial sirf ek baar milta hai.",
  },
  "billing.paidThrough": { en: "Paid until {date}.", hi: "{date} तक भुगतान हो चुका है।", hinglish: "{date} tak payment ho chuka hai." },
  "billing.priceFromPlay": {
    en: "Price shown by Google Play: {price}",
    hi: "Google Play में दिखने वाली कीमत: {price}",
    hinglish: "Google Play mein dikhne wali keemat: {price}",
  },
  "billing.subscribe": { en: "Subscribe in Google Play", hi: "Google Play में सब्सक्राइब करें", hinglish: "Google Play mein subscribe karein" },
  "billing.manage": { en: "Manage in Google Play", hi: "Google Play में मैनेज करें", hinglish: "Google Play mein manage karein" },
  "billing.working": { en: "Checking with Google Play…", hi: "Google Play से जाँच हो रही है…", hinglish: "Google Play se jaanch ho rahi hai…" },
  "billing.done": { en: "Your plan is active.", hi: "आपका प्लान चालू हो गया है।", hinglish: "Aapka plan chalu ho gaya hai." },
  "billing.pending": {
    en: "Google Play is still taking the payment. Your plan starts when it finishes.",
    hi: "Google Play अभी भुगतान ले रहा है। यह पूरा होते ही आपका प्लान शुरू होगा।",
    hinglish: "Google Play abhi payment le raha hai. Yeh poora hote hi aapka plan shuru hoga.",
  },
  "billing.failed": {
    en: "We could not confirm this. Nothing was changed. Please try again.",
    hi: "हम इसकी पुष्टि नहीं कर पाए। कुछ नहीं बदला। कृपया फिर से कोशिश करें।",
    hinglish: "Hum iski pushti nahin kar paaye. Kuch nahin badla. Kripya phir se koshish karein.",
  },
  "billing.howTitle": { en: "How to pay", hi: "भुगतान कैसे करें", hinglish: "Payment kaise karein" },
  "billing.howPlay": {
    en: "In the Android app, subscribe in Google Play. Google handles the payment: Rohini AI never sees or stores your card details.",
    hi: "Android ऐप में Google Play से सब्सक्राइब करें। भुगतान Google संभालता है: Rohini AI आपकी कार्ड जानकारी न देखता है, न रखता है।",
    hinglish: "Android app mein Google Play se subscribe karein. Payment Google sambhalta hai: Rohini AI aapki card details na dekhta hai, na rakhta hai.",
  },
  "billing.howInvoice": {
    en: "Cannot use Google Play? Ask the Rohini AI team for an invoice and pay it by bank transfer or UPI. We never ask for card details in the app.",
    hi: "Google Play इस्तेमाल नहीं कर सकते? Rohini AI टीम से इनवॉइस माँगें और बैंक ट्रांसफ़र या UPI से भुगतान करें। ऐप में हम कार्ड जानकारी कभी नहीं माँगते।",
    hinglish: "Google Play use nahin kar sakte? Rohini AI team se invoice maangein aur bank transfer ya UPI se payment karein. App mein hum card details kabhi nahin maangte.",
  },
  "billing.invoices": { en: "Invoices", hi: "इनवॉइस", hinglish: "Invoice" },
  "billing.invoiceIssued": { en: "Waiting for payment", hi: "भुगतान का इंतज़ार", hinglish: "Payment ka intezaar" },
  "billing.invoicePaid": { en: "Paid", hi: "भुगतान हुआ", hinglish: "Payment hua" },
  "billing.invoiceRefunded": { en: "Refunded", hi: "वापस किया गया", hinglish: "Wapas kiya gaya" },
};

export function tcl(key: string, vars: Record<string, string | number> = {}, lang: Lang = "en"): string {
  const entry = CLINIC[key];
  const template = (lang === "en" ? undefined : entry?.[lang]) ?? entry?.en ?? key;
  return template.replace(/\{(\w+)\}/g, (_, name: string) => String(vars[name] ?? `{${name}}`));
}
