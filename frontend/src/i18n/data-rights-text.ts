import type { Lang } from "@/domain/case-report";

/**
 * The words of the data-rights screens (gate data_rights_workflows): download my data, correct my details, my requests,
 * withdraw every consent, contact and grievance, the deletion receipt. Plain words, English and Hindi (Hinglish for
 * people who type that way). Nothing here claims a deadline or an outcome we have not measured.
 */
type Entry = { en: string; hi: string; hinglish: string };
export const DATA_RIGHTS: Record<string, Entry> = {
  // ── the hub ──────────────────────────────────────────────────────────────────────────────────
  "dr.title": { en: "My data and privacy", hi: "मेरा डेटा और निजता", hinglish: "Mera data aur privacy" },
  "dr.intro": {
    en: "You decide what we keep. Each of these takes one or two taps.",
    hi: "आप तय करते हैं कि हम क्या रखें। इनमें से हर काम एक-दो टैप में हो जाता है।",
    hinglish: "Aap tay karte hain ki hum kya rakhein. Inme se har kaam ek-do tap mein ho jaata hai.",
  },
  "dr.row": { en: "My data and privacy", hi: "मेरा डेटा और निजता", hinglish: "Mera data aur privacy" },
  "dr.row.export": { en: "Download my data", hi: "मेरा डेटा डाउनलोड करें", hinglish: "Mera data download karein" },
  "dr.row.exportSub": {
    en: "One file with everything we hold about you",
    hi: "आपके बारे में हमारे पास जो कुछ है, एक फ़ाइल में",
    hinglish: "Aapke baare mein hamare paas jo kuch hai, ek file mein",
  },
  "dr.row.correct": { en: "Correct my details", hi: "मेरा ब्यौरा ठीक करें", hinglish: "Mera byora theek karein" },
  "dr.row.correctSub": {
    en: "Change your age or sex, or a family member's details",
    hi: "अपनी उम्र या लिंग, या परिवार के सदस्य का ब्यौरा बदलें",
    hinglish: "Apni umar ya ling, ya parivar ke sadasya ka byora badlein",
  },
  "dr.row.requests": { en: "My requests", hi: "मेरे अनुरोध", hinglish: "Mere anurodh" },
  "dr.row.requestsSub": {
    en: "A wrong report, a correction or a privacy concern, and where it stands",
    hi: "गलत रिपोर्ट, सुधार या निजता की चिंता, और उसकी स्थिति",
    hinglish: "Galat report, sudhaar ya privacy ki chinta, aur uski sthiti",
  },
  "dr.row.withdraw": { en: "Withdraw all consents", hi: "सारी सहमति वापस लें", hinglish: "Saari sahmati wapas lein" },
  "dr.row.withdrawSub": {
    en: "Stop all sharing, notices and reminders",
    hi: "सारा साझा करना, सूचनाएँ और रिमाइंडर बंद करें",
    hinglish: "Saara share karna, notices aur reminders band karein",
  },
  "dr.row.stopAi": { en: "Stop AI on a case", hi: "किसी केस पर AI रोकें", hinglish: "Kisi case par AI rokein" },
  "dr.row.stopAiSub": {
    en: "Delete the case: its files, reports and chat are removed",
    hi: "केस हटाएँ: उसकी फ़ाइलें, रिपोर्ट और चैट हट जाती हैं",
    hinglish: "Case hatayein: uski files, reports aur chat hat jaati hain",
  },
  "dr.row.contact": {
    en: "Contact and grievance officer",
    hi: "संपर्क और शिकायत अधिकारी",
    hinglish: "Sampark aur shikayat adhikari",
  },
  "dr.row.contactSub": {
    en: "Who to write to about your data",
    hi: "अपने डेटा के बारे में किसे लिखें",
    hinglish: "Apne data ke baare mein kise likhein",
  },
  "dr.row.delete": { en: "Delete my account", hi: "मेरा अकाउंट हटाएँ", hinglish: "Mera account hatayein" },
  "dr.row.deleteSub": {
    en: "Removes everything and gives you a receipt",
    hi: "सब कुछ हटाता है और आपको रसीद देता है",
    hinglish: "Sab kuch hatata hai aur aapko receipt deta hai",
  },
  "dr.back": { en: "Back", hi: "वापस", hinglish: "Wapas" },

  // ── download ─────────────────────────────────────────────────────────────────────────────────
  "dr.export.title": { en: "Download my data", hi: "मेरा डेटा डाउनलोड करें", hinglish: "Mera data download karein" },
  "dr.export.intro": {
    en: "We make one file with your profile, family members, cases, reports, chat, share links, appointments and consents. Only you can download it.",
    hi: "हम एक फ़ाइल बनाते हैं जिसमें आपकी प्रोफ़ाइल, परिवार के सदस्य, केस, रिपोर्ट, चैट, शेयर लिंक, अपॉइंटमेंट और सहमतियाँ होती हैं। इसे सिर्फ़ आप डाउनलोड कर सकते हैं।",
    hinglish: "Hum ek file banate hain jisme aapki profile, parivar ke sadasya, case, report, chat, share link, appointment aur sahmatiyan hoti hain. Ise sirf aap download kar sakte hain.",
  },
  "dr.export.files": {
    en: "Your original uploaded files are not inside this file. Open the case to see or save them.",
    hi: "आपकी अपलोड की हुई मूल फ़ाइलें इस फ़ाइल के अंदर नहीं हैं। उन्हें देखने या सहेजने के लिए केस खोलें।",
    hinglish: "Aapki upload ki hui original files is file ke andar nahin hain. Unhe dekhne ya save karne ke liye case kholein.",
  },
  "dr.export.make": { en: "Prepare my file", hi: "मेरी फ़ाइल तैयार करें", hinglish: "Meri file taiyaar karein" },
  "dr.export.busy": { en: "Preparing…", hi: "तैयार हो रही है…", hinglish: "Taiyaar ho rahi hai…" },
  "dr.export.ready": { en: "Your file is ready.", hi: "आपकी फ़ाइल तैयार है।", hinglish: "Aapki file taiyaar hai." },
  "dr.export.inside": { en: "What is inside", hi: "इसमें क्या है", hinglish: "Isme kya hai" },
  "dr.export.save": { en: "Save file", hi: "फ़ाइल सहेजें", hinglish: "File save karein" },
  "dr.export.share": { en: "Share or send to myself", hi: "साझा करें या खुद को भेजें", hinglish: "Share karein ya khud ko bhejein" },
  "dr.export.copy": { en: "Copy as text", hi: "टेक्स्ट कॉपी करें", hinglish: "Text copy karein" },
  "dr.export.copied": { en: "Copied.", hi: "कॉपी हो गया।", hinglish: "Copy ho gaya." },
  "dr.export.read": { en: "Read it here", hi: "यहीं पढ़ें", hinglish: "Yahin padhein" },
  "dr.export.failed": {
    en: "We could not prepare your file. Please try again.",
    hi: "हम आपकी फ़ाइल तैयार नहीं कर पाए। कृपया फिर कोशिश करें।",
    hinglish: "Hum aapki file taiyaar nahin kar paaye. Kripya phir koshish karein.",
  },
  "dr.export.limit": {
    en: "You have downloaded several times already. Please try again a little later.",
    hi: "आप कई बार डाउनलोड कर चुके हैं। कृपया थोड़ी देर बाद फिर कोशिश करें।",
    hinglish: "Aap kai baar download kar chuke hain. Kripya thodi der baad phir koshish karein.",
  },
  "dr.sec.profile": { en: "Profile", hi: "प्रोफ़ाइल", hinglish: "Profile" },
  "dr.sec.people": { en: "People", hi: "लोग", hinglish: "Log" },
  "dr.sec.cases": { en: "Cases", hi: "केस", hinglish: "Case" },
  "dr.sec.documents": { en: "Documents", hi: "दस्तावेज़", hinglish: "Documents" },
  "dr.sec.reports_and_results": { en: "Reports and results", hi: "रिपोर्ट और नतीजे", hinglish: "Report aur nateeje" },
  "dr.sec.analysis_runs": { en: "Reviews run", hi: "किए गए रिव्यू", hinglish: "Kiye gaye review" },
  "dr.sec.chat_messages": { en: "Chat messages", hi: "चैट संदेश", hinglish: "Chat sandesh" },
  "dr.sec.share_links": { en: "Share links", hi: "शेयर लिंक", hinglish: "Share link" },
  "dr.sec.appointments": { en: "Appointments", hi: "अपॉइंटमेंट", hinglish: "Appointment" },
  "dr.sec.reminder_preferences": { en: "Reminder choices", hi: "रिमाइंडर की पसंद", hinglish: "Reminder ki pasand" },
  "dr.sec.support_tickets": { en: "My requests", hi: "मेरे अनुरोध", hinglish: "Mere anurodh" },
  "dr.sec.credit_orders": { en: "Credit purchases", hi: "क्रेडिट खरीद", hinglish: "Credit kharid" },
  "dr.sec.credit_ledger": { en: "Credit history", hi: "क्रेडिट का इतिहास", hinglish: "Credit ka itihaas" },
  "dr.sec.activity_log": { en: "Activity log", hi: "गतिविधि लॉग", hinglish: "Activity log" },

  // ── withdraw every consent ───────────────────────────────────────────────────────────────────
  "dr.withdraw.title": { en: "Withdraw all consents?", hi: "सारी सहमति वापस लें?", hinglish: "Saari sahmati wapas lein?" },
  "dr.withdraw.l1": {
    en: "Every link you shared with a doctor stops working.",
    hi: "डॉक्टर के साथ साझा किया गया हर लिंक काम करना बंद कर देगा।",
    hinglish: "Doctor ke saath share kiya gaya har link kaam karna band kar dega.",
  },
  "dr.withdraw.l2": {
    en: "Notices on your phones and text reminders stop, and a saved phone number is erased.",
    hi: "आपके फ़ोन की सूचनाएँ और टेक्स्ट रिमाइंडर बंद हो जाते हैं, और सहेजा गया फ़ोन नंबर मिटा दिया जाता है।",
    hinglish: "Aapke phone ke notices aur text reminders band ho jaate hain, aur save kiya gaya phone number mita diya jaata hai.",
  },
  "dr.withdraw.l3": {
    en: "You will be asked to agree again before you use the app.",
    hi: "ऐप इस्तेमाल करने से पहले आपसे फिर सहमति ली जाएगी।",
    hinglish: "App istemal karne se pehle aapse phir sahmati li jaayegi.",
  },
  "dr.withdraw.keep": {
    en: "Your cases are not deleted. To stop AI on a case, delete that case.",
    hi: "आपके केस नहीं हटते। किसी केस पर AI रोकने के लिए उस केस को हटाएँ।",
    hinglish: "Aapke case nahin hatte. Kisi case par AI rokne ke liye us case ko hatayein.",
  },
  "dr.withdraw.go": { en: "Withdraw all", hi: "सब वापस लें", hinglish: "Sab wapas lein" },
  "dr.withdraw.busy": { en: "Working…", hi: "हो रहा है…", hinglish: "Ho raha hai…" },
  "dr.withdraw.cancel": { en: "Keep as it is", hi: "जैसा है वैसा रहने दें", hinglish: "Jaisa hai waisa rehne dein" },
  "dr.withdraw.done": {
    en: "Done. {links} sharing link(s) stopped.",
    hi: "हो गया। {links} शेयर लिंक बंद किए गए।",
    hinglish: "Ho gaya. {links} share link band kiye gaye.",
  },
  "dr.withdraw.failed": {
    en: "We could not do this. Please try again.",
    hi: "हम यह नहीं कर पाए। कृपया फिर कोशिश करें।",
    hinglish: "Hum yeh nahin kar paaye. Kripya phir koshish karein.",
  },
  "dr.stopAi.title": { en: "Stop AI on a case", hi: "किसी केस पर AI रोकें", hinglish: "Kisi case par AI rokein" },
  "dr.stopAi.body": {
    en: "AI only works on a case you have added. Deleting the case removes its files, report and chat, and nothing more is processed. Open the case and choose Delete.",
    hi: "AI सिर्फ़ उसी केस पर काम करता है जो आपने जोड़ा है। केस हटाने से उसकी फ़ाइलें, रिपोर्ट और चैट हट जाती हैं, और आगे कुछ प्रोसेस नहीं होता। केस खोलें और हटाएँ चुनें।",
    hinglish: "AI sirf usi case par kaam karta hai jo aapne joda hai. Case hatane se uski files, report aur chat hat jaati hain, aur aage kuch process nahin hota. Case kholein aur Hatayein chunein.",
  },
  "dr.stopAi.go": { en: "Go to my cases", hi: "मेरे केस देखें", hinglish: "Mere case dekhein" },

  // ── my requests and the privacy-concern form ─────────────────────────────────────────────────
  "dr.req.title": { en: "My requests", hi: "मेरे अनुरोध", hinglish: "Mere anurodh" },
  "dr.req.intro": {
    en: "Tell us about a wrong report, something to correct, or a privacy concern. Please do not write health details here.",
    hi: "गलत रिपोर्ट, कुछ सुधारने या निजता की चिंता के बारे में हमें बताएँ। कृपया यहाँ सेहत की जानकारी न लिखें।",
    hinglish: "Galat report, kuch sudharne ya privacy ki chinta ke baare mein hamein bataiye. Kripya yahan sehat ki jaankari na likhein.",
  },
  "dr.req.new": { en: "Report a privacy concern", hi: "निजता की चिंता बताएँ", hinglish: "Privacy ki chinta batayein" },
  "dr.req.kind": { en: "What is this about?", hi: "यह किस बारे में है?", hinglish: "Yeh kis baare mein hai?" },
  "dr.kind.privacy_concern": { en: "A privacy concern", hi: "निजता की चिंता", hinglish: "Privacy ki chinta" },
  "dr.kind.report_error": { en: "A wrong report", hi: "गलत रिपोर्ट", hinglish: "Galat report" },
  "dr.kind.correction": { en: "A correction to my details", hi: "मेरे ब्यौरे में सुधार", hinglish: "Mere byore mein sudhaar" },
  "dr.kind.other": { en: "Something else", hi: "कुछ और", hinglish: "Kuch aur" },
  "dr.req.message": { en: "Describe it in a few words", hi: "कुछ शब्दों में बताएँ", hinglish: "Kuch shabdon mein batayein" },
  "dr.req.hint": {
    en: "Do not include medicine names, results or other health details.",
    hi: "दवाओं के नाम, नतीजे या सेहत की अन्य जानकारी न लिखें।",
    hinglish: "Dawaon ke naam, nateeje ya sehat ki anya jaankari na likhein.",
  },
  "dr.req.send": { en: "Send", hi: "भेजें", hinglish: "Bhejein" },
  "dr.req.sending": { en: "Sending…", hi: "भेज रहे हैं…", hinglish: "Bhej rahe hain…" },
  "dr.req.sent": {
    en: "Sent. You can follow it under My requests.",
    hi: "भेज दिया गया। आप इसे मेरे अनुरोध में देख सकते हैं।",
    hinglish: "Bhej diya gaya. Aap ise Mere anurodh mein dekh sakte hain.",
  },
  "dr.req.failed": {
    en: "We could not send this. Please try again.",
    hi: "हम इसे भेज नहीं पाए। कृपया फिर कोशिश करें।",
    hinglish: "Hum ise bhej nahin paaye. Kripya phir koshish karein.",
  },
  "dr.req.limit": {
    en: "You have sent several requests already. Please wait for our answer before sending more.",
    hi: "आप कई अनुरोध भेज चुके हैं। और भेजने से पहले हमारे जवाब का इंतज़ार करें।",
    hinglish: "Aap kai anurodh bhej chuke hain. Aur bhejne se pehle hamare jawab ka intezaar karein.",
  },
  "dr.req.empty": { en: "You have not sent any request.", hi: "आपने कोई अनुरोध नहीं भेजा है।", hinglish: "Aapne koi anurodh nahin bheja hai." },
  "dr.req.reply": { en: "Our reply", hi: "हमारा जवाब", hinglish: "Hamara jawab" },
  "dr.status.open": { en: "Received", hi: "मिल गया", hinglish: "Mil gaya" },
  "dr.status.in_review": { en: "Being looked at", hi: "देखा जा रहा है", hinglish: "Dekha ja raha hai" },
  "dr.status.resolved": { en: "Resolved", hi: "सुलझ गया", hinglish: "Suljha gaya" },
  "dr.status.closed": { en: "Closed", hi: "बंद", hinglish: "Band" },
  "dr.req.loadFailed": {
    en: "We could not load your requests.",
    hi: "हम आपके अनुरोध नहीं दिखा पाए।",
    hinglish: "Hum aapke anurodh nahin dikha paaye.",
  },

  // ── a wrong report (button on the report) ────────────────────────────────────────────────────
  "dr.wrong.button": { en: "Report a problem with this report", hi: "इस रिपोर्ट की गड़बड़ी बताएँ", hinglish: "Is report ki gadbad batayein" },
  "dr.wrong.title": { en: "What looks wrong?", hi: "क्या गलत लग रहा है?", hinglish: "Kya galat lag raha hai?" },
  "dr.wrong.body": {
    en: "Tell us in a few words. We will look at it, and you can follow its status under Settings, My data and privacy, My requests.",
    hi: "कुछ शब्दों में बताएँ। हम इसे देखेंगे, और आप इसकी स्थिति सेटिंग, मेरा डेटा और निजता, मेरे अनुरोध में देख सकते हैं।",
    hinglish: "Kuch shabdon mein batayein. Hum ise dekhenge, aur aap iski sthiti Settings, Mera data aur privacy, Mere anurodh mein dekh sakte hain.",
  },
  "dr.wrong.sent": {
    en: "Thank you. We have it, and you can follow it under My requests.",
    hi: "धन्यवाद। हमें मिल गया है, और आप इसे मेरे अनुरोध में देख सकते हैं।",
    hinglish: "Dhanyavaad. Hamein mil gaya hai, aur aap ise Mere anurodh mein dekh sakte hain.",
  },

  // ── contact and grievance ────────────────────────────────────────────────────────────────────
  "dr.contact.title": { en: "Contact and grievance officer", hi: "संपर्क और शिकायत अधिकारी", hinglish: "Sampark aur shikayat adhikari" },
  "dr.contact.support": { en: "Support", hi: "सहायता", hinglish: "Sahayata" },
  "dr.contact.officer": { en: "Grievance officer", hi: "शिकायत अधिकारी", hinglish: "Shikayat adhikari" },
  "dr.contact.name": { en: "Name", hi: "नाम", hinglish: "Naam" },
  "dr.contact.email": { en: "Email", hi: "ईमेल", hinglish: "Email" },
  "dr.contact.none": {
    en: "Contact details have not been published for this version yet. You can still send a privacy concern from the app.",
    hi: "इस संस्करण के लिए संपर्क विवरण अभी प्रकाशित नहीं हुए हैं। आप ऐप से निजता की चिंता फिर भी भेज सकते हैं।",
    hinglish: "Is version ke liye sampark vivaran abhi prakashit nahin hue hain. Aap app se privacy ki chinta phir bhi bhej sakte hain.",
  },
  "dr.contact.write": { en: "Send a privacy concern", hi: "निजता की चिंता भेजें", hinglish: "Privacy ki chinta bhejein" },

  // ── the deletion receipt ─────────────────────────────────────────────────────────────────────
  "dr.receipt.title": { en: "Your account has been deleted", hi: "आपका अकाउंट हटा दिया गया है", hinglish: "Aapka account hata diya gaya hai" },
  "dr.receipt.when": { en: "Deleted on {when}", hi: "हटाया गया: {when}", hinglish: "Hataya gaya: {when}" },
  "dr.receipt.removed": { en: "What was removed", hi: "क्या हटाया गया", hinglish: "Kya hataya gaya" },
  "dr.receipt.unknown": {
    en: "The counts could not be read, but the deletion was completed.",
    hi: "गिनती नहीं पढ़ी जा सकी, लेकिन हटाना पूरा हो गया।",
    hinglish: "Ginti nahin padhi ja saki, lekin hatana poora ho gaya.",
  },
  "dr.receipt.files": { en: "{n} stored file(s)", hi: "{n} सहेजी गई फ़ाइलें", hinglish: "{n} save ki gayi files" },
  "dr.receipt.also": {
    en: "Also removed: your profile, your sign-in account, your credit history and the notices on your phones.",
    hi: "यह भी हटाया गया: आपकी प्रोफ़ाइल, आपका साइन-इन अकाउंट, आपका क्रेडिट इतिहास और आपके फ़ोन की सूचनाएँ।",
    hinglish: "Yeh bhi hataya gaya: aapki profile, aapka sign-in account, aapka credit itihaas aur aapke phone ke notices.",
  },
  "dr.receipt.kept": { en: "What we keep, and why", hi: "हम क्या रखते हैं, और क्यों", hinglish: "Hum kya rakhte hain, aur kyon" },
  "dr.receipt.paid_orders": {
    en: "A money record of paid credit purchases (amount, date, payment id) without your name or account, kept for accounting and refunds.",
    hi: "भुगतान किए गए क्रेडिट की खरीद का एक पैसों का रिकॉर्ड (रकम, तारीख, भुगतान आईडी), आपके नाम या अकाउंट के बिना, हिसाब-किताब और रिफ़ंड के लिए।",
    hinglish: "Bhugtan kiye gaye credit kharid ka ek paison ka record (rakam, tareekh, payment id), aapke naam ya account ke bina, hisaab-kitaab aur refund ke liye.",
  },
  "dr.receipt.audit_log": {
    en: "Earlier activity entries (what happened and when, as codes only: no names and no health details), so the activity record stays complete.",
    hi: "पहले की गतिविधि की प्रविष्टियाँ (क्या हुआ और कब, सिर्फ़ कोड में: कोई नाम या सेहत की जानकारी नहीं), ताकि गतिविधि का रिकॉर्ड पूरा रहे।",
    hinglish: "Pehle ki activity ki entries (kya hua aur kab, sirf code mein: koi naam ya sehat ki jaankari nahin), taaki activity ka record poora rahe.",
  },
  "dr.receipt.backups": {
    en: "Database backups, which age out on the hosting provider's schedule.",
    hi: "डेटाबेस बैकअप, जो होस्टिंग प्रदाता के समय-सारणी के अनुसार अपने आप हट जाते हैं।",
    hinglish: "Database backup, jo hosting provider ke schedule ke anusaar apne aap hat jaate hain.",
  },
  "dr.receipt.copy": { en: "Copy this receipt", hi: "यह रसीद कॉपी करें", hinglish: "Yeh receipt copy karein" },
  "dr.receipt.done": { en: "Done", hi: "हो गया", hinglish: "Ho gaya" },
  "dr.removed.people": { en: "{n} people", hi: "{n} लोग", hinglish: "{n} log" },
  "dr.removed.cases": { en: "{n} cases", hi: "{n} केस", hinglish: "{n} case" },
  "dr.removed.documents": { en: "{n} documents", hi: "{n} दस्तावेज़", hinglish: "{n} documents" },
  "dr.removed.reports": { en: "{n} reviews and reports", hi: "{n} रिव्यू और रिपोर्ट", hinglish: "{n} review aur report" },
  "dr.removed.chat_messages": { en: "{n} chat messages", hi: "{n} चैट संदेश", hinglish: "{n} chat sandesh" },
  "dr.removed.share_links": { en: "{n} share links", hi: "{n} शेयर लिंक", hinglish: "{n} share link" },
  "dr.removed.appointments": { en: "{n} appointment requests", hi: "{n} अपॉइंटमेंट अनुरोध", hinglish: "{n} appointment anurodh" },
  "dr.removed.notice_devices": { en: "{n} phones for notices", hi: "{n} सूचना वाले फ़ोन", hinglish: "{n} notice wale phone" },
  "dr.removed.tickets": { en: "{n} requests to us", hi: "{n} हमें भेजे अनुरोध", hinglish: "{n} hamein bheje anurodh" },
  "dr.removed.credit_orders": { en: "{n} credit purchases (kept without your name, see below)", hi: "{n} क्रेडिट खरीद (आपके नाम के बिना रखी गई, नीचे देखें)", hinglish: "{n} credit kharid (aapke naam ke bina rakhi gayi, neeche dekhein)" },

  // ── the administrator's list ─────────────────────────────────────────────────────────────────
  "dr.admin.title": { en: "Privacy and report requests", hi: "निजता और रिपोर्ट अनुरोध", hinglish: "Privacy aur report anurodh" },
  "dr.admin.intro": {
    en: "What people sent through the app. Set a status and a short reply they can see.",
    hi: "लोगों ने ऐप से जो भेजा। स्थिति और एक छोटा जवाब तय करें जो वे देख सकें।",
    hinglish: "Logon ne app se jo bheja. Sthiti aur ek chhota jawab tay karein jo woh dekh sakein.",
  },
  "dr.admin.reply": { en: "Short reply (optional)", hi: "छोटा जवाब (वैकल्पिक)", hinglish: "Chhota jawab (optional)" },
  "dr.admin.save": { en: "Save", hi: "सहेजें", hinglish: "Save karein" },
  "dr.admin.empty": { en: "Nothing has been sent yet.", hi: "अभी कुछ नहीं भेजा गया है।", hinglish: "Abhi kuch nahin bheja gaya hai." },
};

export function tdr(key: string, vars: Record<string, string | number> = {}, lang: Lang = "en"): string {
  const entry = DATA_RIGHTS[key];
  const template = (lang === "en" ? undefined : entry?.[lang]) ?? entry?.en ?? key;
  return template.replace(/\{(\w+)\}/g, (_, name: string) => String(vars[name] ?? `{${name}}`));
}

/** The label of an export section; an unknown section falls back to its own name with spaces. */
export function sectionLabel(key: string, lang: Lang): string {
  const id = `dr.sec.${key}`;
  return id in DATA_RIGHTS ? tdr(id, {}, lang) : key.replaceAll("_", " ");
}
