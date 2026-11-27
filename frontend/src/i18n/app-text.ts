import type { Lang } from "@/domain/case-report";

/**
 * The words of the Rohini AI app screens (app spec v1), in English, Hindi and Hinglish. Like the chat, family and credits
 * strings this lives beside the English-only catalogue; English is the fallback. Plain words, calm, no alarms.
 */
type Entry = { en: string; hi: string; hinglish: string };

export const APP: Record<string, Entry> = {
  // ── Greeting and the empty page ──
  "greet.morning": { en: "Good morning, {name}", hi: "सुप्रभात, {name}", hinglish: "Suprabhat, {name}" },
  "greet.afternoon": { en: "Good afternoon, {name}", hi: "नमस्कार, {name}", hinglish: "Namaste, {name}" },
  "greet.evening": { en: "Good evening, {name}", hi: "शुभ संध्या, {name}", hinglish: "Shubh sandhya, {name}" },
  "greet.night": { en: "Hello, {name}", hi: "नमस्कार, {name}", hinglish: "Namaste, {name}" },
  "greet.noName.morning": { en: "Good morning", hi: "सुप्रभात", hinglish: "Suprabhat" },
  "greet.noName.afternoon": { en: "Good afternoon", hi: "नमस्कार", hinglish: "Namaste" },
  "greet.noName.evening": { en: "Good evening", hi: "शुभ संध्या", hinglish: "Shubh sandhya" },
  "greet.noName.night": { en: "Hello", hi: "नमस्कार", hinglish: "Namaste" },
  "new.ask": { en: "What would you like to understand today?", hi: "आज आप क्या समझना चाहेंगे?", hinglish: "Aaj aap kya samajhna chahenge?" },
  "new.hint": {
    en: "Describe the problem in your own words. Hindi or English is fine.",
    hi: "अपनी समस्या अपने शब्दों में लिखिए। हिन्दी या अंग्रेज़ी, दोनों चलेंगी।",
    hinglish: "Apni samasya apne shabdon mein likhiye. Hindi ya English, dono chalenge.",
  },
  "new.placeholder": {
    en: "What did your doctor tell you? Write in your own words…",
    hi: "डॉक्टर ने आपसे क्या कहा? अपने शब्दों में लिखिए…",
    hinglish: "Doctor ne aapse kya kaha? Apne shabdon mein likhiye…",
  },
  "new.label": { en: "Describe what you would like help with", hi: "बताइए कि आपको किस बारे में मदद चाहिए", hinglish: "Batayiye ki aapko kis baare mein madad chahiye" },
  "new.for": { en: "For: {name}", hi: "किसके लिए: {name}", hinglish: "Kiske liye: {name}" },
  "new.forPick": { en: "Who is this for?", hi: "यह किसके लिए है?", hinglish: "Yeh kiske liye hai?" },
  "new.attach": { en: "Attach reports", hi: "रिपोर्ट जोड़ें", hinglish: "Reports jodein" },
  "chip.1": { en: "Explain my blood report", hi: "मेरी ख़ून की रिपोर्ट समझाइए", hinglish: "Meri blood report samjhaiye" },
  "chip.2": { en: "Help me read a prescription", hi: "पर्ची पढ़ने में मदद कीजिए", hinglish: "Parchi padhne mein madad kijiye" },
  "chip.3": { en: "Questions before surgery", hi: "ऑपरेशन से पहले के सवाल", hinglish: "Operation se pehle ke sawaal" },
  "chip.1.text": {
    en: "Please explain my blood report in simple words.",
    hi: "कृपया मेरी ख़ून की रिपोर्ट आसान शब्दों में समझाइए।",
    hinglish: "Kripya meri blood report aasaan shabdon mein samjhaiye.",
  },
  "chip.2.text": {
    en: "Help me read my prescription and understand each medicine.",
    hi: "मेरी पर्ची पढ़ने और हर दवा समझने में मदद कीजिए।",
    hinglish: "Meri parchi padhne aur har dawai samajhne mein madad kijiye.",
  },
  "chip.3.text": {
    en: "My doctor has advised surgery. What should I ask before deciding?",
    hi: "डॉक्टर ने ऑपरेशन की सलाह दी है। फ़ैसले से पहले मुझे क्या पूछना चाहिए?",
    hinglish: "Doctor ne operation ki salah di hai. Faisle se pehle mujhe kya poochna chahiye?",
  },
  "composer.reply": { en: "Ask about your case, or attach more reports", hi: "अपने केस के बारे में पूछिए, या और रिपोर्ट जोड़िए", hinglish: "Apne case ke baare mein poochiye, ya aur reports jodiye" },
  "composer.send": { en: "Send", hi: "भेजें", hinglish: "Bhejein" },
  "composer.removeFile": { en: "Remove {name}", hi: "{name} हटाएँ", hinglish: "{name} hatayein" },
  "composer.files": { en: "Attached reports", hi: "जुड़ी हुई रिपोर्ट", hinglish: "Judi hui reports" },
  "file.uploading": { en: "Uploading", hi: "अपलोड हो रही है", hinglish: "Upload ho rahi hai" },
  "file.done": { en: "Added", hi: "जुड़ गई", hinglish: "Jud gayi" },

  "safety.card.title": { en: "This may need a doctor today", hi: "आज ही डॉक्टर को दिखाना ज़रूरी हो सकता है", hinglish: "Aaj hi doctor ko dikhana zaroori ho sakta hai" },
  "safety.card.body": {
    en: "You mentioned something that can be serious. Call 112 or 108 now, or go to the nearest emergency department.",
    hi: "आपने कुछ ऐसा बताया जो गंभीर हो सकता है। अभी 112 या 108 पर कॉल करें, या नज़दीकी आपातकालीन विभाग में जाएँ।",
    hinglish: "Aapne kuch aisa bataya jo gambhir ho sakta hai. Abhi 112 ya 108 par call karein, ya nazdeeki emergency department mein jayein.",
  },
  "safety.card.continue": { en: "Continue anyway", hi: "फिर भी आगे बढ़ें", hinglish: "Phir bhi aage badhein" },
  "safety.card.note": { en: "Nothing is sent until you choose.", hi: "आपके चुनने तक कुछ भी नहीं भेजा जाएगा।", hinglish: "Aapke chunne tak kuch bhi nahin bheja jayega." },
  "new.reviewing": { en: "Reviewing your case…", hi: "आपके केस की समीक्षा हो रही है…", hinglish: "Aapke case ka review ho raha hai…" },
  "new.addingReports": { en: "Adding your reports ({done} of {total})…", hi: "आपकी रिपोर्ट जोड़ी जा रही हैं ({done}/{total})…", hinglish: "Aapki reports jodi ja rahi hain ({done}/{total})…" },
  "new.caseReady": { en: "Your case is set up.", hi: "आपका केस तैयार है।", hinglish: "Aapka case taiyaar hai." },
  "new.continueCase": { en: "Continue to my case", hi: "मेरे केस पर जाएँ", hinglish: "Mere case par jayein" },
  "report.incomplete": { en: "This review did not fully finish, so we cannot say nothing was found. Open the full report to see what was completed, or run the review again.", hi: "यह समीक्षा पूरी नहीं हो पाई, इसलिए हम यह नहीं कह सकते कि कुछ नहीं मिला। जो पूरा हुआ वह देखने के लिए पूरी रिपोर्ट खोलें, या समीक्षा दोबारा चलाएँ।", hinglish: "Yeh review poori nahin ho paayi, isliye hum yeh nahin keh sakte ki kuch nahin mila. Jo poora hua woh dekhne ke liye poori report kholein, ya review dobara chalayein." },
  "age.mismatch": { en: "You wrote that the patient is {text}, but the saved details say {saved}. Which age should we use?", hi: "आपने लिखा है कि मरीज़ {text} साल का है, पर सहेजी गई जानकारी में {saved} साल है। हम कौन सी उम्र इस्तेमाल करें?", hinglish: "Aapne likha hai ki patient {text} saal ka hai, par saved details mein {saved} saal hai. Hum kaun si umar use karein?" },
  "age.useText": { en: "Use {text} for this review", hi: "इस समीक्षा के लिए {text} रखें", hinglish: "Is review ke liye {text} rakhein" },
  "age.keepSaved": { en: "Keep {saved}", hi: "{saved} ही रखें", hinglish: "{saved} hi rakhein" },
  "age.choose": { en: "Please choose which age to use.", hi: "कृपया चुनें कि कौन सी उम्र इस्तेमाल करें।", hinglish: "Kripya chunein ki kaun si umar use karein." },
  "new.saveFailed": { en: "I couldn't save this. Please try again.", hi: "मैं इसे सहेज नहीं पाया। कृपया फिर कोशिश करें।", hinglish: "Main ise save nahin kar paaya. Kripya phir koshish karein." },

  "msg.thread": { en: "Conversation", hi: "बातचीत", hinglish: "Baatcheet" },
  "msg.youSaid": { en: "You said:", hi: "आपने कहा:", hinglish: "Aapne kaha:" },
  "msg.said": { en: "Rohini AI said:", hi: "Rohini AI ने कहा:", hinglish: "Rohini AI ne kaha:" },

  // ── Drawer and header ──
  "nav.home": { en: "Home", hi: "होम", hinglish: "Home" },
  "nav.today": { en: "Today", hi: "आज", hinglish: "Aaj" },
  "nav.earlier": { en: "Earlier", hi: "पहले के", hinglish: "Pehle ke" },
  "nav.noCases": { en: "Your cases will appear here.", hi: "आपके केस यहाँ दिखेंगे।", hinglish: "Aapke cases yahaan dikhenge." },
  "nav.menu": { en: "Open menu", hi: "मेनू खोलें", hinglish: "Menu kholein" },
  "nav.menuTitle": { en: "Menu", hi: "मेनू", hinglish: "Menu" },
  "nav.menuNote": { en: "Your cases, reports and settings", hi: "आपके केस, रिपोर्ट और सेटिंग", hinglish: "Aapke cases, reports aur settings" },
  "nav.reviewing": { en: "Reviewing", hi: "समीक्षा चल रही है", hinglish: "Review chal raha hai" },
  "nav.newResult": { en: "New result", hi: "नया नतीजा", hinglish: "Naya nateeja" },
  "nav.newCase": { en: "New case", hi: "नया केस", hinglish: "Naya case" },
  "nav.cases": { en: "Your cases", hi: "आपके केस", hinglish: "Aapke cases" },
  "nav.settings": { en: "Settings", hi: "सेटिंग", hinglish: "Settings" },
  "nav.healthBook": { en: "Health book", hi: "हेल्थ बुक", hinglish: "Health book" },
  "nav.nearby": { en: "Find care near you", hi: "आपके पास की देखभाल", hinglish: "Aapke paas ki care" },
  "nav.clinic": { en: "Your clinic", hi: "आपका क्लीनिक", hinglish: "Aapka clinic" },
  "credits.count.one": { en: "1 report left", hi: "1 रिपोर्ट बाकी", hinglish: "1 report baaki" },
  "credits.count.many": { en: "{n} reports left", hi: "{n} रिपोर्ट बाकी", hinglish: "{n} reports baaki" },
  "credits.add": { en: "Plans", hi: "प्लान", hinglish: "Plans" },
  "safety.open": { en: "Emergency and safety: call 112 or 108", hi: "आपातकाल और सुरक्षा: 112 या 108 पर कॉल करें", hinglish: "Emergency aur suraksha: 112 ya 108 par call karein" },
  "safety.title": { en: "If this is an emergency", hi: "अगर यह आपातकाल है", hinglish: "Agar yeh emergency hai" },
  "safety.call": {
    en: "Call 112 or 108 now, or go to the nearest emergency department.",
    hi: "अभी 112 या 108 पर कॉल करें, या नज़दीकी अस्पताल के आपातकालीन विभाग में जाएँ।",
    hinglish: "Abhi 112 ya 108 par call karein, ya nazdeeki hospital ke emergency department mein jayein.",
  },
  "safety.what": {
    en: "Rohini AI helps you prepare for a doctor's visit. It is not a doctor. It never diagnoses, prescribes, or tells you to start, stop or change a medicine.",
    hi: "Rohini AI डॉक्टर से मिलने की तैयारी में मदद करता है। यह डॉक्टर नहीं है। यह न बीमारी बताता है, न दवा लिखता है, और न दवा शुरू करने, बंद करने या बदलने को कहता है।",
    hinglish: "Rohini AI doctor se milne ki taiyaari mein madad karta hai. Yeh doctor nahin hai. Yeh na bimari batata hai, na dawai likhta hai, aur na dawai shuru karne, band karne ya badalne ko kehta hai.",
  },
  "safety.close": { en: "Close", hi: "बंद करें", hinglish: "Band karein" },
  "safety.callNow": { en: "Call {n}", hi: "{n} पर कॉल करें", hinglish: "{n} par call karein" },

  // ── Slow, empty and error states (slide 18) ──
  "state.uploadFailed": { en: "This file didn't upload. Tap to try again.", hi: "यह फ़ाइल अपलोड नहीं हुई। दोबारा कोशिश के लिए दबाइए।", hinglish: "Yeh file upload nahin hui. Dobara koshish ke liye dabaiye." },
  "state.photoUnreadable": {
    en: "We couldn't read this photo clearly. Try again in good light, flat and in focus.",
    hi: "हम यह फ़ोटो साफ़ नहीं पढ़ पाए। अच्छी रोशनी में, सीधी और फ़ोकस में दोबारा खींचिए।",
    hinglish: "Hum yeh photo saaf nahin padh paaye. Achhi roshni mein, seedhi aur focus mein dobara khichiye.",
  },
  "state.offline": {
    en: "You're offline. Your message is kept here. Send it when you're back.",
    hi: "आप ऑफ़लाइन हैं। आपका संदेश यहीं सुरक्षित है। वापस आने पर भेज दीजिए।",
    hinglish: "Aap offline hain. Aapka sandesh yahin surakshit hai. Wapas aane par bhej dijiye.",
  },
  "state.waking": {
    en: "Starting up, please wait. This can take a minute.",
    hi: "शुरू हो रहा है, कृपया प्रतीक्षा कीजिए। इसमें एक मिनट लग सकता है।",
    hinglish: "Shuru ho raha hai, kripya pratiksha kijiye. Isme ek minute lag sakta hai.",
  },
  "state.slow": { en: "Taking a little longer. Still working.", hi: "थोड़ा और समय लग रहा है। काम जारी है।", hinglish: "Thoda aur samay lag raha hai. Kaam jaari hai." },
  "state.reviewFailed": {
    en: "We couldn't finish this review. Your report is back.",
    hi: "हम यह समीक्षा पूरी नहीं कर पाए। आपकी रिपोर्ट वापस आ गई है।",
    hinglish: "Hum yeh review poora nahin kar paaye. Aapki report wapas aa gayi hai.",
  },
  "state.tryAgain": { en: "Try again", hi: "फिर कोशिश करें", hinglish: "Phir koshish karein" },
  "state.noCredits": { en: "You're out of reports. Your case is saved.", hi: "आपकी रिपोर्ट ख़त्म हो गई हैं। आपका केस सुरक्षित है।", hinglish: "Aapki reports khatam ho gayi hain. Aapka case surakshit hai." },
  "state.paymentFailed": {
    en: "The payment didn't go through. Try again or choose another way to pay.",
    hi: "भुगतान नहीं हो पाया। दोबारा कोशिश कीजिए या भुगतान का दूसरा तरीक़ा चुनिए।",
    hinglish: "Bhugtaan nahin ho paaya. Dobara koshish kijiye ya bhugtaan ka doosra tareeka chuniye.",
  },
  "state.loadFailed": { en: "I couldn't load this just now. Your case is saved.", hi: "अभी यह नहीं खुल पाया। आपका केस सहेजा हुआ है।", hinglish: "Abhi yeh nahin khul paaya. Aapka case saheja hua hai." },

  // ── Review in progress (the constellation) ──
  "wait.title": { en: "Your summary is taking shape", hi: "आपका सार तैयार हो रहा है", hinglish: "Aapka saar taiyaar ho raha hai" },
  "wait.time": { en: "About 3 to 4 minutes · You can close this page", hi: "लगभग 3 से 4 मिनट · आप यह पन्ना बंद कर सकते हैं", hinglish: "Lagbhag 3 se 4 minute · Aap yeh page band kar sakte hain" },
  "wait.progress": { en: "Review progress", hi: "समीक्षा की प्रगति", hinglish: "Review ki progress" },
  "wait.stage.1": { en: "Reading documents", hi: "दस्तावेज़ पढ़ रहे हैं", hinglish: "Documents padh rahe hain" },
  "wait.stage.2": { en: "Pulling out the facts", hi: "तथ्य निकाल रहे हैं", hinglish: "Tathya nikaal rahe hain" },
  "wait.stage.3": { en: "Checking against evidence", hi: "प्रमाण से मिला रहे हैं", hinglish: "Praman se mila rahe hain" },
  "wait.stage.4": { en: "Writing your summary", hi: "आपका सार लिख रहे हैं", hinglish: "Aapka saar likh rahe hain" },
  "wait.tipsTitle": { en: "While you wait", hi: "इंतज़ार के दौरान", hinglish: "Intezaar ke dauraan" },
  "wait.tip.1": {
    en: "Note the highest fever reading and when it began. Your doctor will ask.",
    hi: "बुख़ार का सबसे ऊँचा रीडिंग और वह कब शुरू हुआ, लिख लीजिए। डॉक्टर पूछेंगे।",
    hinglish: "Bukhar ka sabse ooncha reading aur woh kab shuru hua, likh lijiye. Doctor poochhenge.",
  },
  "wait.tip.2": {
    en: "Gather all your medicine strips or boxes. Bring them to the visit.",
    hi: "अपनी सारी दवाओं के पत्ते या डिब्बे इकट्ठा कर लीजिए। उन्हें मुलाक़ात में साथ ले जाइए।",
    hinglish: "Apni saari dawaiyon ke patte ya dibbe ikattha kar lijiye. Unhe mulaqaat mein saath le jaiye.",
  },
  "wait.tip.3": {
    en: "Write down any allergies, even small ones.",
    hi: "किसी भी तरह की एलर्जी लिख लीजिए, छोटी हो तब भी।",
    hinglish: "Kisi bhi tarah ki allergy likh lijiye, chhoti ho tab bhi.",
  },
  "wait.tip.4": {
    en: "Bring your older reports too. Doctors like to compare.",
    hi: "पुरानी रिपोर्ट भी साथ ले जाइए। डॉक्टर तुलना करना पसंद करते हैं।",
    hinglish: "Purani reports bhi saath le jaiye. Doctor tulna karna pasand karte hain.",
  },
  "wait.tip.5": {
    en: "Ask someone you trust to come with you to the visit.",
    hi: "किसी भरोसेमंद व्यक्ति से कहिए कि वह आपके साथ चले।",
    hinglish: "Kisi bharosemand vyakti se kahiye ki woh aapke saath chale.",
  },

  // ── The report as a message ──
  "report.ready": {
    en: "Your review is ready. Here's what your reports show, what is still uncertain, and questions for your doctor.",
    hi: "आपकी समीक्षा तैयार है। यहाँ देखिए कि आपकी रिपोर्ट क्या दिखाती हैं, क्या अभी साफ़ नहीं है, और डॉक्टर से क्या पूछें।",
    hinglish: "Aapka review taiyaar hai. Yahaan dekhiye ki aapki reports kya dikhati hain, kya abhi saaf nahin hai, aur doctor se kya poochein.",
  },
  "report.title": { en: "Your report", hi: "आपकी रिपोर्ट", hinglish: "Aapki report" },
  "report.findings": { en: "What was found", hi: "क्या मिला", hinglish: "Kya mila" },
  "report.noFindings": { en: "Nothing stood out in the reports you added.", hi: "आपकी जोड़ी हुई रिपोर्ट में कुछ ख़ास नहीं दिखा।", hinglish: "Aapki jodi hui reports mein kuch khaas nahin dikha." },
  "report.sendClinic": { en: "Send this to a clinic near me", hi: "इसे मेरे पास के क्लीनिक को भेजें", hinglish: "Ise mere paas ke clinic ko bhejein" },
  "report.book": { en: "Book another doctor", hi: "दूसरे डॉक्टर से मिलें", hinglish: "Doosre doctor se milein" },
  "report.moreDetails": { en: "More details", hi: "और विवरण", hinglish: "Aur details" },
  "report.notDoctor": { en: "Rohini AI is not a doctor. It does not diagnose or advise treatment.", hi: "Rohini AI डॉक्टर नहीं है। यह जाँच या इलाज की सलाह नहीं देता।", hinglish: "Rohini AI doctor nahin hai. Yeh jaanch ya ilaaj ki salah nahin deta." },
  "report.fullReport": { en: "Open the full report", hi: "पूरी रिपोर्ट खोलें", hinglish: "Poori report kholein" },
  "report.moreFindings": { en: "{n} more in the full report", hi: "पूरी रिपोर्ट में {n} और", hinglish: "Poori report mein {n} aur" },
  "report.showQuestions": { en: "Show the questions", hi: "सवाल दिखाएँ", hinglish: "Sawaal dikhayein" },
  "report.hideQuestions": { en: "Hide the questions", hi: "सवाल छिपाएँ", hinglish: "Sawaal chhupayein" },
  "report.evidence": { en: "Evidence", hi: "सबूत", hinglish: "Saboot" },
  "report.questions.one": { en: "1 question to ask your doctor", hi: "डॉक्टर से पूछने के लिए 1 सवाल", hinglish: "Doctor se poochne ke liye 1 sawaal" },
  "report.questions.many": { en: "{n} questions to ask your doctor", hi: "डॉक्टर से पूछने के लिए {n} सवाल", hinglish: "Doctor se poochne ke liye {n} sawaal" },
  "report.copy": { en: "Copy", hi: "कॉपी", hinglish: "Copy" },
  "report.copied": { en: "Copied", hi: "कॉपी हो गया", hinglish: "Copy ho gaya" },
  "print.choose": { en: "Choose “Save as PDF” in the print window.", hi: "प्रिंट विंडो में “PDF के रूप में सहेजें” चुनें।", hinglish: "Print window mein “Save as PDF” chuniye." },
  "report.shareTitle": { en: "Questions for my doctor", hi: "डॉक्टर के लिए मेरे सवाल", hinglish: "Doctor ke liye mere sawaal" },

  // ── The six finding labels ──
  "label.fact": { en: "Fact", hi: "तथ्य", hinglish: "Fact" },
  "label.interpretation": { en: "Interpretation", hi: "मतलब", hinglish: "Matlab" },
  "label.uncertain": { en: "Uncertain", hi: "अनिश्चित", hinglish: "Anishchit" },
  "label.missing": { en: "Missing", hi: "कमी", hinglish: "Kami" },
  "label.differ": { en: "Experts differ", hi: "विशेषज्ञों में मतभेद", hinglish: "Visheshagyon mein matbhed" },
  "label.urgent": { en: "Urgent", hi: "तुरंत", hinglish: "Turant" },
  "label.fact.long": { en: "Read directly from a report, scan or prescription.", hi: "सीधे रिपोर्ट, स्कैन या पर्ची से पढ़ा गया।", hinglish: "Seedhe report, scan ya parchi se padha gaya." },
  "label.interpretation.long": { en: "What a fact usually means, in plain words.", hi: "किसी तथ्य का आम तौर पर क्या मतलब होता है, आसान शब्दों में।", hinglish: "Kisi fact ka aam taur par kya matlab hota hai, aasaan shabdon mein." },
  "label.uncertain.long": { en: "The reports can't settle it yet.", hi: "इन रिपोर्टों से अभी यह तय नहीं हो सकता।", hinglish: "In reports se abhi yeh tay nahin ho sakta." },
  "label.missing.long": { en: "Something a doctor would likely want to see.", hi: "कुछ ऐसा जो डॉक्टर शायद देखना चाहेंगे।", hinglish: "Kuch aisa jo doctor shayad dekhna chahenge." },
  "label.differ.long": { en: "Specialist reviews didn't agree. Both views are shown.", hi: "विशेषज्ञों की राय एक जैसी नहीं थी। दोनों नज़रिए दिखाए गए हैं।", hinglish: "Visheshagyon ki raay ek jaisi nahin thi. Dono nazariye dikhaye gaye hain." },
  "label.urgent.long": { en: "Needs a doctor soon. Always first, with 112 / 108.", hi: "जल्द डॉक्टर को दिखाना ज़रूरी है। हमेशा सबसे ऊपर, 112 / 108 के साथ।", hinglish: "Jald doctor ko dikhana zaroori hai. Hamesha sabse upar, 112 / 108 ke saath." },

  // ── Evidence sheet ──
  "evidence.title": { en: "Evidence", hi: "सबूत", hinglish: "Saboot" },
  "evidence.sub": { en: "Where this came from in your own reports.", hi: "आपकी अपनी रिपोर्ट में यह कहाँ से आया।", hinglish: "Aapki apni reports mein yeh kahaan se aaya." },
  "evidence.page": { en: "page {page}", hi: "पन्ना {page}", hinglish: "page {page}" },
  "evidence.line": { en: "The exact line read", hi: "जो पंक्ति पढ़ी गई", hinglish: "Jo line padhi gayi" },
  "evidence.photo": { en: "Original photo", hi: "असली फ़ोटो", hinglish: "Asli photo" },
  "evidence.none": { en: "There is no line from your reports to show for this one.", hi: "इसके लिए आपकी रिपोर्ट की कोई पंक्ति दिखाने को नहीं है।", hinglish: "Iske liye aapki reports ki koi line dikhane ko nahin hai." },

  // ── Follow-up questions ──
  "ask.fromCase": { en: "From your case", hi: "आपके केस से", hinglish: "Aapke case se" },
  "ask.thinking": { en: "Thinking…", hi: "सोच रहे हैं…", hinglish: "Soch rahe hain…" },

  "ask.notYet": { en: "I can answer once your review is ready. Until then you can add more reports.", hi: "आपकी समीक्षा तैयार होने पर मैं जवाब दे पाऊँगा। तब तक आप और रिपोर्ट जोड़ सकते हैं।", hinglish: "Aapka review taiyaar hone par main jawab de paunga. Tab tak aap aur reports jod sakte hain." },
  "ask.startReview": { en: "This case has not been reviewed yet.", hi: "इस केस की समीक्षा अभी नहीं हुई है।", hinglish: "Is case ka review abhi nahin hua hai." },
  "ask.startButton": { en: "Start the review", hi: "समीक्षा शुरू करें", hinglish: "Review shuru karein" },
  "ask.addHint": { en: "You can add reports with the paperclip below, if you have them. They are optional.", hi: "अगर आपके पास रिपोर्ट हैं तो नीचे दिए क्लिप से जोड़ सकते हैं। यह ज़रूरी नहीं है।", hinglish: "Agar aapke paas reports hain to neeche diye clip se jod sakte hain. Yeh zaroori nahin hai." },
  "ask.questionsLeft": { en: "Questions left for this case: {n}", hi: "इस केस के लिए बचे सवाल: {n}", hinglish: "Is case ke liye bache sawaal: {n}" },

  // ── Settings ──
  "set.title": { en: "Settings", hi: "सेटिंग", hinglish: "Settings" },
  "set.details": { en: "My details", hi: "मेरी जानकारी", hinglish: "Meri jaankari" },
  "set.family": { en: "Family members", hi: "परिवार के सदस्य", hinglish: "Parivaar ke sadasya" },
  "set.language": { en: "Language", hi: "भाषा", hinglish: "Bhasha" },
  "set.theme": { en: "Theme", hi: "थीम", hinglish: "Theme" },
  "set.credits": { en: "Reports and plans", hi: "रिपोर्ट और प्लान", hinglish: "Reports aur plans" },
  "set.legal": { en: "Terms, privacy and help", hi: "शर्तें, गोपनीयता और मदद", hinglish: "Sharten, privacy aur madad" },
  "set.signOut": { en: "Sign out", hi: "साइन आउट", hinglish: "Sign out" },
  "set.delete": { en: "Delete account", hi: "खाता हटाएँ", hinglish: "Account hatayein" },
  "set.open": { en: "Open", hi: "खोलें", hinglish: "Kholein" },
  "set.back": { en: "Back", hi: "वापस", hinglish: "Wapas" },
  "set.close": { en: "Close", hi: "बंद करें", hinglish: "Band karein" },
  "set.light": { en: "Light", hi: "हल्का", hinglish: "Light" },
  "set.dark": { en: "Dark", hi: "गहरा", hinglish: "Dark" },
  "set.system": { en: "System", hi: "सिस्टम", hinglish: "System" },
  "set.textSize": { en: "Text size", hi: "अक्षरों का आकार", hinglish: "Akshar ka aakaar" },
  "set.deleteHint": {
    en: "Removes your account, cases, documents and photos for good. You will be asked to type DELETE first.",
    hi: "आपका खाता, केस, दस्तावेज़ और फ़ोटो हमेशा के लिए हट जाएँगे। पहले आपसे DELETE लिखने को कहा जाएगा।",
    hinglish: "Aapka account, cases, documents aur photos hamesha ke liye hat jayenge. Pehle aapse DELETE likhne ko kaha jayega.",
  },

  // ── Sign in ──
  "auth.have": { en: "Already have an account?", hi: "पहले से खाता है?", hinglish: "Pehle se account hai?" },
  "auth.signInWord": { en: "Sign in", hi: "साइन इन करें", hinglish: "Sign in karein" },
  "auth.signupTitle": { en: "Create your account", hi: "अपना खाता बनाइए", hinglish: "Apna account banaiye" },
  "auth.signupSub": { en: "One tap with Google, or an email and password.", hi: "Google से एक टैप में, या ईमेल और पासवर्ड से।", hinglish: "Google se ek tap mein, ya email aur password se." },
  "auth.tickConsent": { en: "Tick the box above to continue.", hi: "आगे बढ़ने के लिए ऊपर का बॉक्स टिक करें।", hinglish: "Aage badhne ke liye upar ka box tick karein." },
  "auth.orEmail": { en: "or use an email", hi: "या ईमेल इस्तेमाल करें", hinglish: "ya email istemal karein" },
  "auth.consentLinks": { en: "I have read the {privacy} and the {terms}.", hi: "मैंने {privacy} और {terms} पढ़ लिए हैं।", hinglish: "Maine {privacy} aur {terms} padh liye hain." },
  "auth.privacyNotice": { en: "privacy notice", hi: "गोपनीयता सूचना", hinglish: "privacy notice" },
  "auth.termsOfUse": { en: "terms of use", hi: "उपयोग की शर्तें", hinglish: "upyog ki sharten" },
  "auth.oneThing": { en: "One quick thing", hi: "बस एक छोटी बात", hinglish: "Bas ek chhoti baat" },
  "auth.confirmFirst": { en: "Before we start, please read and confirm.", hi: "शुरू करने से पहले कृपया पढ़कर पुष्टि कीजिए।", hinglish: "Shuru karne se pehle kripya padhkar pushti kijiye." },
  "auth.emailLabel": { en: "Email address", hi: "ईमेल पता", hinglish: "Email address" },
  "auth.passwordLabel": { en: "Password", hi: "पासवर्ड", hinglish: "Password" },
  "auth.show": { en: "Show password", hi: "पासवर्ड दिखाएँ", hinglish: "Password dikhayein" },
  "auth.hide": { en: "Hide password", hi: "पासवर्ड छिपाएँ", hinglish: "Password chhupayein" },
  "auth.emailForm": { en: "Sign in with email", hi: "ईमेल से साइन इन", hinglish: "Email se sign in" },
  "auth.signIn": { en: "Continue with email", hi: "ईमेल से जारी रखें", hinglish: "Email se jaari rakhein" },
  "auth.signingIn": { en: "Signing in…", hi: "साइन इन हो रहा है…", hinglish: "Sign in ho raha hai…" },
  "auth.forgot": { en: "Forgot password?", hi: "पासवर्ड भूल गए?", hinglish: "Password bhool gaye?" },
  "auth.welcome": { en: "Welcome to", hi: "स्वागत है", hinglish: "Swagat hai" },
  "auth.tagline": { en: "Prepare for your doctor's visit.", hi: "डॉक्टर से मिलने की तैयारी कीजिए।", hinglish: "Doctor se milne ki taiyaari kijiye." },
  "auth.google": { en: "Continue with Google", hi: "Google से जारी रखें", hinglish: "Google se jaari rakhein" },
  "auth.or": { en: "or", hi: "या", hinglish: "ya" },
  "auth.terms": { en: "By continuing you agree to the {terms} and {privacy}.", hi: "आगे बढ़ने पर आप {terms} और {privacy} से सहमत होते हैं।", hinglish: "Aage badhne par aap {terms} aur {privacy} se sehmat hote hain." },
  "auth.termsWord": { en: "Terms", hi: "शर्तों", hinglish: "Sharton" },
  "auth.privacyWord": { en: "Privacy Policy", hi: "गोपनीयता नीति", hinglish: "Privacy Policy" },
  "auth.tabs": { en: "Sign in or create an account", hi: "साइन इन करें या खाता बनाएँ", hinglish: "Sign in karein ya account banayein" },
  "auth.signInTab": { en: "Sign in", hi: "साइन इन", hinglish: "Sign in" },
  "auth.createTab": { en: "Create account", hi: "खाता बनाएँ", hinglish: "Account banayein" },
  "attach.title": { en: "Add to your case", hi: "अपने केस में जोड़ें", hinglish: "Apne case mein jodein" },
  "attach.scan": { en: "Scan", hi: "स्कैन", hinglish: "Scan" },
  "attach.photos": { en: "Photos", hi: "फ़ोटो", hinglish: "Photos" },
  "attach.files": { en: "Files", hi: "फ़ाइलें", hinglish: "Files" },
  "attach.hint": { en: "Photos and PDFs both work.", hi: "फ़ोटो और PDF, दोनों चलते हैं।", hinglish: "Photos aur PDF, dono chalte hain." },
  "set.notify": { en: "Tell me when a summary is ready", hi: "सार तैयार होने पर मुझे बताइए", hinglish: "Saar taiyaar hone par mujhe batayiye" },
  "set.notifyNote": { en: "We tell this phone. The message never includes health details.", hi: "हम इस फ़ोन को बताएँगे। संदेश में सेहत की कोई जानकारी नहीं होती।", hinglish: "Hum is phone ko batayenge. Message mein sehat ki koi jaankari nahi hoti." },
  "set.notifyDenied": { en: "Notifications are blocked for this app. Turn them on in your phone's settings.", hi: "इस ऐप के लिए सूचनाएँ बंद हैं। उन्हें फ़ोन की सेटिंग में चालू कीजिए।", hinglish: "Is app ke liye notifications band hain. Unhe phone ki settings mein chalu kijiye." },
  "set.notifyUnavailable": { en: "Notifications are not available in this version of the app.", hi: "ऐप के इस संस्करण में सूचनाएँ उपलब्ध नहीं हैं।", hinglish: "App ke is version mein notifications available nahi hain." },
  "set.notifyError": { en: "We could not turn this on. Please try again.", hi: "हम इसे चालू नहीं कर सके। कृपया फिर से कोशिश कीजिए।", hinglish: "Hum ise chalu nahi kar sake. Kripya phir se koshish kijiye." },
  "set.account": { en: "Account", hi: "खाता", hinglish: "Account" },
  "set.switch": { en: "Switch account or sign out", hi: "खाता बदलें या साइन आउट करें", hinglish: "Account badlein ya sign out karein" },
  "set.clinic": { en: "Clinic", hi: "क्लिनिक", hinglish: "Clinic" },
  "set.healthBook": { en: "Health Book", hi: "हेल्थ बुक", hinglish: "Health Book" },
  "set.usage": { en: "Usage and limits", hi: "उपयोग और सीमाएँ", hinglish: "Upyog aur seemayein" },
  "set.usageLeft": { en: "Reports left", hi: "बची हुई रिपोर्ट", hinglish: "Bachi hui reports" },
  "set.usageDone": { en: "Reviews done", hi: "हो चुकी समीक्षाएँ", hinglish: "Ho chuki reviews" },
  "set.usageNote": { en: "One review uses one report. Your first report is free.", hi: "एक समीक्षा में एक रिपोर्ट लगती है। आपकी पहली रिपोर्ट मुफ़्त है।", hinglish: "Ek review mein ek report lagti hai. Aapki pehli report muft hai." },
  "set.voice": { en: "Voice (Listen)", hi: "आवाज़ (सुनें)", hinglish: "Awaaz (Suniye)" },
  "set.voiceBody": { en: "On the result screen, Listen reads the short result aloud with a voice on this phone. Nothing is sent anywhere.", hi: "नतीजे की स्क्रीन पर \"सुनें\" छोटा नतीजा इसी फ़ोन की आवाज़ में पढ़कर सुनाता है। कुछ भी कहीं नहीं भेजा जाता।", hinglish: "Nateeje ki screen par \"Suniye\" chhota nateeja isi phone ki awaaz mein padhkar sunata hai. Kuch bhi kahin nahin bheja jata." },
  "set.voiceOn": { en: "Available", hi: "उपलब्ध", hinglish: "Available" },
  "set.voiceOff": { en: "Not on this phone", hi: "इस फ़ोन पर नहीं", hinglish: "Is phone par nahin" },
  "set.safety": { en: "Safety", hi: "सुरक्षा जानकारी", hinglish: "Suraksha jaankari" },
  "set.security": { en: "Security and login", hi: "सुरक्षा और लॉगिन", hinglish: "Security aur login" },
  "set.signedInAs": { en: "Signed in as {email}", hi: "{email} से साइन इन", hinglish: "{email} se sign in" },
  "set.password": { en: "Change or reset password", hi: "पासवर्ड बदलें या रीसेट करें", hinglish: "Password badlein ya reset karein" },
  "set.storage": { en: "Storage and data", hi: "स्टोरेज और डेटा", hinglish: "Storage aur data" },
  "set.storageBody": { en: "Your cases, documents and photos are kept in your account, not only on this phone.", hi: "आपके केस, दस्तावेज़ और फ़ोटो आपके खाते में रखे जाते हैं, सिर्फ़ इस फ़ोन पर नहीं।", hinglish: "Aapke cases, documents aur photos aapke account mein rakhe jaate hain, sirf is phone par nahin." },
  "set.privacy": { en: "Privacy", hi: "गोपनीयता", hinglish: "Privacy" },
  "set.support": { en: "Support and grievance contact", hi: "सहायता और शिकायत संपर्क", hinglish: "Support aur shikayat sampark" },
  "auth.new": { en: "New here?", hi: "नए हैं?", hinglish: "Naye hain?" },
  "auth.create": { en: "Create an account", hi: "खाता बनाइए", hinglish: "Account banaiye" },
};

export function ta(key: string, vars: Record<string, string | number> = {}, lang: Lang = "en"): string {
  const entry = APP[key];
  const template = (lang === "en" ? undefined : entry?.[lang]) ?? entry?.en ?? key;
  return template.replace(/\{(\w+)\}/g, (_, name: string) => String(vars[name] ?? `{${name}}`));
}

export type DayPart = "morning" | "afternoon" | "evening" | "night";

/** Morning to noon, afternoon to 5 pm, evening to 9 pm, then night. */
export function dayPart(hour: number): DayPart {
  if (hour >= 5 && hour < 12) return "morning";
  if (hour >= 12 && hour < 17) return "afternoon";
  if (hour >= 17 && hour < 21) return "evening";
  return "night";
}

/** "Good evening, Akshat": the first name and the time of day. Without a name just the greeting. */
export function greeting(name: string | null | undefined, hour: number, lang: Lang): string {
  const first = (name ?? "").trim().split(/\s+/)[0] ?? "";
  const part = dayPart(hour);
  return first ? ta(`greet.${part}`, { name: first }, lang) : ta(`greet.noName.${part}`, {}, lang);
}
