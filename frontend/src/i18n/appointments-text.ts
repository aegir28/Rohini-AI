import type { Lang } from "@/domain/case-report";

/**
 * Appointment requests and registering a clinic. Plain words: it is a REQUEST until the clinic confirms, a patient is told
 * exactly what the clinic can see, and a clinic is told nothing about who the patient is beyond what they typed.
 */
type Entry = { en: string; hi: string; hinglish: string };
export const APPT: Record<string, Entry> = {
  // ── patient: ask for an appointment
  "appt.request": { en: "Request appointment", hi: "अपॉइंटमेंट माँगें", hinglish: "Appointment maangein" },
  "appt.title": { en: "Request an appointment", hi: "अपॉइंटमेंट माँगें", hinglish: "Appointment maangein" },
  "appt.intro": {
    en: "Pick a day and a time of day. {clinic} will confirm or decline here in the app. Until it says Confirmed, this is a request, not a booking.",
    hi: "एक दिन और दिन का समय चुनें। {clinic} यहीं ऐप में पुष्टि करेगा या मना करेगा। जब तक \"पक्का\" न दिखे, यह अनुरोध है, बुकिंग नहीं।",
    hinglish: "Ek din aur din ka time chunein. {clinic} yahin app mein confirm ya decline karega. Jab tak \"Confirmed\" na dikhe, yeh request hai, booking nahin.",
  },
  "appt.day": { en: "Day", hi: "दिन", hinglish: "Din" },
  "appt.slot": { en: "Time of day", hi: "दिन का समय", hinglish: "Din ka time" },
  "appt.slot.morning": { en: "Morning (9 to 12)", hi: "सुबह (9 से 12)", hinglish: "Subah (9 se 12)" },
  "appt.slot.afternoon": { en: "Afternoon (12 to 4)", hi: "दोपहर (12 से 4)", hinglish: "Dopahar (12 se 4)" },
  "appt.slot.evening": { en: "Evening (4 to 8)", hi: "शाम (4 से 8)", hinglish: "Shaam (4 se 8)" },
  "appt.label": { en: "Your name or phone ending (optional)", hi: "आपका नाम या फ़ोन के आखिरी अंक (वैकल्पिक)", hinglish: "Aapka naam ya phone ke aakhri ank (optional)" },
  "appt.labelHint": { en: "So reception can recognise you. It is only what you type here.", hi: "ताकि रिसेप्शन आपको पहचान सके। यह वही है जो आप यहाँ लिखते हैं।", hinglish: "Taaki reception aapko pehchaan sake. Yeh sirf wahi hai jo aap yahan likhte hain." },
  "appt.attach": { en: "Also send one finished case (optional)", hi: "एक पूरा हुआ केस भी भेजें (वैकल्पिक)", hinglish: "Ek poora hua case bhi bhejein (optional)" },
  "appt.noCase": { en: "No case", hi: "कोई केस नहीं", hinglish: "Koi case nahin" },
  "appt.consent": {
    en: "I agree to share what is above with {clinic}. They can see only what I choose here.",
    hi: "मैं ऊपर की जानकारी {clinic} के साथ साझा करने की सहमति देता/देती हूँ। वे सिर्फ़ वही देख सकते हैं जो मैं यहाँ चुनता/चुनती हूँ।",
    hinglish: "Main upar ki jaankari {clinic} ke saath share karne ki sahmati deta/deti hoon. Woh sirf wahi dekh sakte hain jo main yahan chunta/chunti hoon.",
  },
  "appt.send": { en: "Send request", hi: "अनुरोध भेजें", hinglish: "Request bhejein" },
  "appt.sending": { en: "Sending…", hi: "भेजा जा रहा है…", hinglish: "Bheja ja raha hai…" },
  "appt.sent": {
    en: "Request sent. {clinic} will answer in the app, and we will tell you when it does.",
    hi: "अनुरोध भेज दिया गया। {clinic} ऐप में जवाब देगा, और जवाब आने पर हम आपको बताएँगे।",
    hinglish: "Request bhej diya gaya. {clinic} app mein jawab dega, aur jawab aane par hum aapko batayenge.",
  },
  "appt.closed": {
    en: "This clinic is not taking appointment requests right now.",
    hi: "यह क्लीनिक अभी अपॉइंटमेंट अनुरोध नहीं ले रहा है।",
    hinglish: "Yeh clinic abhi appointment request nahin le raha hai.",
  },
  "appt.error": { en: "That did not go through. Please try again.", hi: "यह नहीं हो पाया। कृपया फिर कोशिश करें।", hinglish: "Yeh nahin ho paya. Kripya phir koshish karein." },
  "appt.tooMany": { en: "You already have five requests waiting for an answer.", hi: "आपके पाँच अनुरोध पहले से जवाब का इंतज़ार कर रहे हैं।", hinglish: "Aapke paanch request pehle se jawab ka intezaar kar rahe hain." },
  "appt.today": { en: "Today", hi: "आज", hinglish: "Aaj" },
  "appt.tomorrow": { en: "Tomorrow", hi: "कल", hinglish: "Kal" },

  // ── patient: my appointments
  "appt.mineTitle": { en: "My appointments", hi: "मेरे अपॉइंटमेंट", hinglish: "Mere appointments" },
  "appt.mineIntro": { en: "Your requests and what each clinic answered.", hi: "आपके अनुरोध और हर क्लीनिक का जवाब।", hinglish: "Aapke request aur har clinic ka jawab." },
  "appt.mineEmpty": { en: "No requests yet. Open Nearby to find a clinic.", hi: "अभी कोई अनुरोध नहीं। क्लीनिक ढूँढने के लिए पास की देखभाल खोलें।", hinglish: "Abhi koi request nahin. Clinic dhoondhne ke liye Nearby kholein." },
  "appt.find": { en: "Find a clinic", hi: "क्लीनिक ढूँढें", hinglish: "Clinic dhoondhein" },
  "appt.status.requested": { en: "Waiting for the clinic", hi: "क्लीनिक के जवाब का इंतज़ार", hinglish: "Clinic ke jawab ka intezaar" },
  "appt.status.confirmed": { en: "Confirmed", hi: "पक्का", hinglish: "Confirmed" },
  "appt.status.declined": { en: "Declined", hi: "मना किया गया", hinglish: "Decline hua" },
  "appt.status.cancelled": { en: "Cancelled", hi: "रद्द", hinglish: "Cancel" },
  "appt.status.expired": { en: "No answer in time", hi: "समय पर जवाब नहीं आया", hinglish: "Time par jawab nahin aaya" },
  "appt.cancel": { en: "Cancel request", hi: "अनुरोध रद्द करें", hinglish: "Request cancel karein" },
  "appt.call": { en: "Call the clinic", hi: "क्लीनिक को कॉल करें", hinglish: "Clinic ko call karein" },
  "appt.clinicSaid": { en: "The clinic said", hi: "क्लीनिक ने कहा", hinglish: "Clinic ne kaha" },

  // ── the clinic's side
  "appt.clinicTitle": { en: "Appointment requests", hi: "अपॉइंटमेंट अनुरोध", hinglish: "Appointment requests" },
  "appt.clinicEmpty": { en: "No appointment requests yet.", hi: "अभी कोई अपॉइंटमेंट अनुरोध नहीं।", hinglish: "Abhi koi appointment request nahin." },
  "appt.clinicNew": { en: "New patient", hi: "नया मरीज़", hinglish: "Naya patient" },
  "appt.clinicBack": { en: "Seen before", hi: "पहले आ चुके", hinglish: "Pehle aa chuke" },
  "appt.aPatient": { en: "A patient", hi: "एक मरीज़", hinglish: "Ek patient" },
  "appt.confirm": { en: "Confirm", hi: "पक्का करें", hinglish: "Confirm karein" },
  "appt.decline": { en: "Decline", hi: "मना करें", hinglish: "Decline karein" },
  "appt.reply": { en: "Note for the patient (optional)", hi: "मरीज़ के लिए संदेश (वैकल्पिक)", hinglish: "Patient ke liye note (optional)" },
  "appt.replyHint": { en: "For example: Come at 10:30. Please bring old reports.", hi: "जैसे: 10:30 बजे आइए। पुरानी रिपोर्ट साथ लाएँ।", hinglish: "Jaise: 10:30 baje aayein. Purani reports saath layein." },
  "appt.openCase": { en: "Open the case they sent", hi: "उनका भेजा केस खोलें", hinglish: "Unka bheja case kholein" },
  "appt.decideError": { en: "That did not go through. It may already be answered.", hi: "यह नहीं हो पाया। शायद इसका जवाब पहले ही दिया जा चुका है।", hinglish: "Yeh nahin ho paya. Shayad iska jawab pehle hi diya ja chuka hai." },

  // ── patient: only the times that are open
  "appt.noneOpen": {
    en: "This clinic has no free times in the next two weeks. Call them.",
    hi: "इस क्लीनिक में अगले दो हफ़्तों में कोई खाली समय नहीं है। उन्हें कॉल करें।",
    hinglish: "Is clinic mein agle do hafton mein koi khaali time nahin hai. Unhe call karein.",
  },
  "appt.taken": { en: "That time was just taken. Pick another.", hi: "वह समय अभी भर गया। कोई और चुनें।", hinglish: "Woh time abhi bhar gaya. Koi aur chunein." },
  "appt.closedTag": { en: "Closed", hi: "बंद", hinglish: "Band" },
  "appt.fromCase": {
    en: "This case is attached for the clinic. You can remove it below.",
    hi: "यह केस क्लीनिक के लिए जोड़ा गया है। आप इसे नीचे हटा सकते हैं।",
    hinglish: "Yeh case clinic ke liye joda gaya hai. Aap ise neeche hata sakte hain.",
  },

  // ── the clinic's hours
  "sched.title": { en: "Your hours", hi: "आपके समय", hinglish: "Aapke time" },
  "sched.intro": {
    en: "Tap a box to open or close that part of the day. Patients can only ask for the parts that are open.",
    hi: "किसी बॉक्स को छूकर दिन के उस हिस्से को खोलें या बंद करें। मरीज़ सिर्फ़ खुले हिस्से माँग सकते हैं।",
    hinglish: "Kisi box ko chhookar din ke us hisse ko kholein ya band karein. Patient sirf khule hisse maang sakte hain.",
  },
  "sched.day.0": { en: "Mon", hi: "सोम", hinglish: "Som" },
  "sched.day.1": { en: "Tue", hi: "मंगल", hinglish: "Mangal" },
  "sched.day.2": { en: "Wed", hi: "बुध", hinglish: "Budh" },
  "sched.day.3": { en: "Thu", hi: "गुरु", hinglish: "Guru" },
  "sched.day.4": { en: "Fri", hi: "शुक्र", hinglish: "Shukra" },
  "sched.day.5": { en: "Sat", hi: "शनि", hinglish: "Shani" },
  "sched.day.6": { en: "Sun", hi: "रवि", hinglish: "Ravi" },
  "sched.part.morning": { en: "Morning", hi: "सुबह", hinglish: "Subah" },
  "sched.part.afternoon": { en: "Afternoon", hi: "दोपहर", hinglish: "Dopahar" },
  "sched.part.evening": { en: "Evening", hi: "शाम", hinglish: "Shaam" },
  "sched.open": { en: "Open", hi: "खुला", hinglish: "Khula" },
  "sched.shut": { en: "Closed", hi: "बंद", hinglish: "Band" },
  "sched.cap": { en: "Requests per part of the day", hi: "दिन के हर हिस्से में अनुरोध", hinglish: "Din ke har hisse mein requests" },
  "sched.capHint": {
    en: "The most requests you will take for one morning, one afternoon or one evening.",
    hi: "एक सुबह, एक दोपहर या एक शाम के लिए आप ज़्यादा से ज़्यादा कितने अनुरोध लेंगे।",
    hinglish: "Ek subah, ek dopahar ya ek shaam ke liye aap zyaada se zyaada kitne request lenge.",
  },
  "sched.save": { en: "Save hours", hi: "समय सहेजें", hinglish: "Time save karein" },
  "sched.saving": { en: "Saving…", hi: "सहेजा जा रहा है…", hinglish: "Save ho raha hai…" },
  "sched.saved": { en: "Saved. Patients now see these hours.", hi: "सहेज लिया। मरीज़ अब यही समय देखेंगे।", hinglish: "Save ho gaya. Patient ab yahi time dekhenge." },
  "sched.error": { en: "That did not go through. Please try again.", hi: "यह नहीं हो पाया। कृपया फिर कोशिश करें।", hinglish: "Yeh nahin ho paya. Kripya phir koshish karein." },
  "sched.openAll": { en: "Open every day", hi: "हर दिन खुला", hinglish: "Har din khula" },
  "sched.openNow": { en: "Right now you are open every day.", hi: "अभी आप हर दिन खुले हैं।", hinglish: "Abhi aap har din khule hain." },
  "sched.resetDone": { en: "Done. You are open every day.", hi: "हो गया। आप हर दिन खुले हैं।", hinglish: "Ho gaya. Aap har din khule hain." },

  // ── the clinic's day
  "today.title": { en: "Today", hi: "आज", hinglish: "Aaj" },
  "today.waiting.one": {
    en: "1 request waiting for your answer",
    hi: "1 अनुरोध आपके जवाब का इंतज़ार कर रहा है",
    hinglish: "1 request aapke jawab ka intezaar kar raha hai",
  },
  "today.waiting.many": {
    en: "{n} requests waiting for your answer",
    hi: "{n} अनुरोध आपके जवाब का इंतज़ार कर रहे हैं",
    hinglish: "{n} request aapke jawab ka intezaar kar rahe hain",
  },
  "today.empty": { en: "No confirmed appointments for today.", hi: "आज के लिए कोई पक्का अपॉइंटमेंट नहीं।", hinglish: "Aaj ke liye koi confirmed appointment nahin." },
  "today.came": { en: "Came", hi: "आए", hinglish: "Aaye" },
  "today.noShow": { en: "Did not come", hi: "नहीं आए", hinglish: "Nahin aaye" },
  "today.error": { en: "That did not go through. Please try again.", hi: "यह नहीं हो पाया। कृपया फिर कोशिश करें।", hinglish: "Yeh nahin ho paya. Kripya phir koshish karein." },
  "today.noShowTile": { en: "Did not come, last 30 days", hi: "पिछले 30 दिनों में नहीं आए", hinglish: "Pichhle 30 dinon mein nahin aaye" },

  // ── registering a clinic
  "apply.row": { en: "Register your clinic or doctor", hi: "अपना क्लीनिक या डॉक्टर रजिस्टर करें", hinglish: "Apna clinic ya doctor register karein" },
  "apply.title": { en: "Register your clinic or doctor", hi: "अपना क्लीनिक या डॉक्टर रजिस्टर करें", hinglish: "Apna clinic ya doctor register karein" },
  "apply.intro": {
    en: "Tell us who you are. We check each application by phone and against the clinic's registration number before it is listed. This is not an endorsement or a guarantee of care. You get a 30-day free trial, once.",
    hi: "बताइए आप कौन हैं। सूचीबद्ध करने से पहले हम हर आवेदन को फ़ोन पर और क्लीनिक के रजिस्ट्रेशन नंबर से जाँचते हैं। यह कोई अनुमोदन या देखभाल की गारंटी नहीं है। आपको 30 दिन का मुफ़्त ट्रायल मिलता है, एक बार।",
    hinglish: "Bataiye aap kaun hain. List karne se pehle hum har application ko phone par aur clinic ke registration number se check karte hain. Yeh koi endorsement ya care ki guarantee nahin hai. Aapko 30 din ka free trial milta hai, ek baar.",
  },
  "apply.name": { en: "Name of the clinic, hospital, lab or doctor", hi: "क्लीनिक, अस्पताल, लैब या डॉक्टर का नाम", hinglish: "Clinic, hospital, lab ya doctor ka naam" },
  "apply.kind": { en: "What is it?", hi: "यह क्या है?", hinglish: "Yeh kya hai?" },
  "apply.kind.clinic": { en: "Clinic", hi: "क्लीनिक", hinglish: "Clinic" },
  "apply.kind.doctor": { en: "Doctor", hi: "डॉक्टर", hinglish: "Doctor" },
  "apply.kind.hospital": { en: "Hospital", hi: "अस्पताल", hinglish: "Hospital" },
  "apply.kind.lab": { en: "Lab", hi: "लैब", hinglish: "Lab" },
  "apply.city": { en: "City", hi: "शहर", hinglish: "Shehar" },
  "apply.phone": { en: "Phone number we can call", hi: "फ़ोन नंबर जिस पर हम कॉल कर सकें", hinglish: "Phone number jis par hum call kar sakein" },
  "apply.reg": { en: "Registration number (optional)", hi: "रजिस्ट्रेशन नंबर (वैकल्पिक)", hinglish: "Registration number (optional)" },
  "apply.regHint": { en: "A doctor's medical council number, or the hospital's registration.", hi: "डॉक्टर का मेडिकल काउंसिल नंबर, या अस्पताल का रजिस्ट्रेशन।", hinglish: "Doctor ka medical council number, ya hospital ka registration." },
  "apply.submit": { en: "Send application", hi: "आवेदन भेजें", hinglish: "Application bhejein" },
  "apply.sending": { en: "Sending…", hi: "भेजा जा रहा है…", hinglish: "Bheja ja raha hai…" },
  "apply.pending": {
    en: "We have your application for {label}. We will call you to check it. Nothing is listed until then.",
    hi: "हमें {label} के लिए आपका आवेदन मिल गया है। हम जाँचने के लिए आपको कॉल करेंगे। तब तक कुछ भी सूचीबद्ध नहीं होगा।",
    hinglish: "Humein {label} ke liye aapki application mil gayi hai. Hum check karne ke liye aapko call karenge. Tab tak kuch bhi list nahin hoga.",
  },
  "apply.approved": {
    en: "{label} is approved. Open Clinic from the menu to see your code, QR sign and requests.",
    hi: "{label} स्वीकृत हो गया। अपना कोड, QR साइन और अनुरोध देखने के लिए मेन्यू से क्लीनिक खोलें।",
    hinglish: "{label} approve ho gaya. Apna code, QR sign aur requests dekhne ke liye menu se Clinic kholein.",
  },
  "apply.rejected": {
    en: "We could not approve {label}. You can send a new application with the right details.",
    hi: "हम {label} को स्वीकृत नहीं कर सके। सही जानकारी के साथ आप नया आवेदन भेज सकते हैं।",
    hinglish: "Hum {label} ko approve nahin kar sake. Sahi details ke saath aap nayi application bhej sakte hain.",
  },
  "apply.again": { en: "Send a new application", hi: "नया आवेदन भेजें", hinglish: "Nayi application bhejein" },
  "apply.error": { en: "That did not go through. Please check the details and try again.", hi: "यह नहीं हो पाया। कृपया जानकारी जाँचकर फिर कोशिश करें।", hinglish: "Yeh nahin ho paya. Kripya details check karke phir koshish karein." },
  "apply.conflict": { en: "You already have an application waiting.", hi: "आपका एक आवेदन पहले से इंतज़ार में है।", hinglish: "Aapki ek application pehle se intezaar mein hai." },
  "apply.loginHint": {
    en: "Clinic or doctor? Sign in or sign up, then open Settings and choose Register your clinic or doctor.",
    hi: "क्लीनिक या डॉक्टर? साइन इन या साइन अप करें, फिर सेटिंग्स खोलकर \"अपना क्लीनिक या डॉक्टर रजिस्टर करें\" चुनें।",
    hinglish: "Clinic ya doctor? Sign in ya sign up karein, phir Settings kholkar \"Apna clinic ya doctor register karein\" chunein.",
  },
};

export function tap(key: string, vars: Record<string, string | number> = {}, lang: Lang = "en"): string {
  const entry = APPT[key];
  const template = (lang === "en" ? undefined : entry?.[lang]) ?? entry?.en ?? key;
  return template.replace(/\{(\w+)\}/g, (_, name: string) => String(vars[name] ?? `{${name}}`));
}
