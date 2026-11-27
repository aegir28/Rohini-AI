import type { Lang } from "@/domain/case-report";

/**
 * The patient's booking screens (Visit Flow v2): doctor choice, time, consent v2, waiting, confirmed, notices, "Shared with
 * doctors". Plain, short words. A booking is a REQUEST the clinic decides. Nothing here says Rohini AI is a doctor,
 * diagnoses or advises treatment. The consent wording (keys starting "consent.") is a DRAFT for counsel; its version is
 * VISIT_CONSENT_VERSION in src/lib/visit-flow.ts and must change when these words change. Hindi and Hinglish are drafts
 * for a native-speaker read.
 */
type Entry = { en: string; hi: string; hinglish: string };

export const VISIT_PATIENT: Record<string, Entry> = {
  // ── choose a doctor
  "book.title": { en: "Choose a doctor", hi: "डॉक्टर चुनें", hinglish: "Doctor chunein" },
  "book.intro": { en: "Nearest first. Tap one to pick a time.", hi: "सबसे पास वाले पहले। समय चुनने के लिए एक पर टैप करें।", hinglish: "Sabse paas wale pehle. Time chunne ke liye ek par tap karein." },
  "book.locate.title": { en: "Find doctors near you", hi: "अपने पास के डॉक्टर खोजें", hinglish: "Apne paas ke doctor khojein" },
  "book.locate.body": { en: "Allow your location to see the nearest doctors. It is used only to sort this list.", hi: "सबसे पास के डॉक्टर देखने के लिए लोकेशन की अनुमति दें। इसका उपयोग सिर्फ़ इस सूची को क्रम देने में होता है।", hinglish: "Sabse paas ke doctor dekhne ke liye location ki permission dein. Iska use sirf is list ko order karne mein hota hai." },
  "book.locate.allow": { en: "Use my location", hi: "मेरी लोकेशन इस्तेमाल करें", hinglish: "Meri location use karein" },
  "book.locate.orCity": { en: "Or choose your city", hi: "या अपना शहर चुनें", hinglish: "Ya apna shehar chunein" },
  "book.locate.denied": { en: "Location is off. Please choose your city.", hi: "लोकेशन बंद है। कृपया अपना शहर चुनें।", hinglish: "Location band hai. Kripya apna shehar chunein." },
  "book.changeCity": { en: "Change city", hi: "शहर बदलें", hinglish: "Shehar badlein" },
  "book.city": { en: "City", hi: "शहर", hinglish: "Shehar" },
  "book.distance": { en: "{km} km away", hi: "{km} किमी दूर", hinglish: "{km} km door" },
  "book.nextFree": { en: "Next free time: {when}", hi: "अगला खाली समय: {when}", hinglish: "Agla khali time: {when}" },
  "book.checking": { en: "Checking free times", hi: "खाली समय देख रहे हैं", hinglish: "Khali time dekh rahe hain" },
  "book.loading": { en: "Looking for doctors", hi: "डॉक्टर खोज रहे हैं", hinglish: "Doctor khoj rahe hain" },
  "book.none": { en: "No doctor with a free time near you yet. Try another city.", hi: "आपके पास अभी किसी डॉक्टर का खाली समय नहीं है। दूसरा शहर आज़माएँ।", hinglish: "Aapke paas abhi kisi doctor ka khali time nahin hai. Doosra shehar try karein." },
  "book.pickDoctor": { en: "Choose {clinic}", hi: "{clinic} चुनें", hinglish: "{clinic} chunein" },
  "book.error": { en: "We could not load doctors. Please try again.", hi: "डॉक्टरों की सूची नहीं खुल पाई। कृपया फिर कोशिश करें।", hinglish: "Doctors ki list nahin khul payi. Kripya phir koshish karein." },
  "book.unavailable": { en: "Booking is not available right now.", hi: "बुकिंग अभी उपलब्ध नहीं है।", hinglish: "Booking abhi available nahin hai." },
  "book.retry": { en: "Try again", hi: "फिर कोशिश करें", hinglish: "Phir koshish karein" },
  "book.back": { en: "Back", hi: "वापस", hinglish: "Wapas" },

  // ── choose a time
  "slot.title": { en: "Choose a time", hi: "समय चुनें", hinglish: "Time chunein" },
  "slot.day": { en: "Day", hi: "दिन", hinglish: "Din" },
  "slot.time": { en: "Time", hi: "समय", hinglish: "Time" },
  "slot.today": { en: "Today", hi: "आज", hinglish: "Aaj" },
  "slot.tomorrow": { en: "Tomorrow", hi: "कल", hinglish: "Kal" },
  "slot.none": { en: "This doctor has no free time now. Please go back and choose another.", hi: "इस डॉक्टर का अभी कोई खाली समय नहीं है। कृपया वापस जाकर दूसरा चुनें।", hinglish: "Is doctor ka abhi koi khali time nahin hai. Kripya wapas jaakar doosra chunein." },
  "slot.chosen": { en: "You chose {when}", hi: "आपने {when} चुना", hinglish: "Aapne {when} chuna" },

  // ── consent v2 (DRAFT FOR COUNSEL)
  "consent.for": { en: "Booking for", hi: "किसके लिए बुकिंग", hinglish: "Kiske liye booking" },
  "consent.me": { en: "Me", hi: "मेरे लिए", hinglish: "Mere liye" },
  "consent.age": { en: "{age} years", hi: "{age} साल", hinglish: "{age} saal" },
  "consent.child": { en: "A parent or guardian must be the one booking for a child.", hi: "बच्चे के लिए बुकिंग माता-पिता या अभिभावक को ही करनी होगी।", hinglish: "Bachche ke liye booking mata-pita ya guardian ko hi karni hogi." },
  "consent.needDetails": { en: "Add age and sex for {name} in Family first.", hi: "पहले परिवार में {name} की उम्र और लिंग जोड़ें।", hinglish: "Pehle Family mein {name} ki umar aur ling jodein." },
  "consent.always": { en: "Sent with every request so the clinic knows who is coming: {name}, {age}, {sex}.", hi: "हर अनुरोध के साथ भेजा जाता है ताकि क्लीनिक जान सके कौन आ रहा है: {name}, {age}, {sex}।", hinglish: "Har request ke saath bheja jaata hai taaki clinic jaan sake kaun aa raha hai: {name}, {age}, {sex}." },
  "consent.brief": { en: "Also share my one-page brief", hi: "मेरा एक पन्ने का सार भी साझा करें", hinglish: "Mera ek page ka brief bhi share karein" },
  "consent.seeBrief": { en: "See what the doctor will see", hi: "देखें डॉक्टर को क्या दिखेगा", hinglish: "Dekhein doctor ko kya dikhega" },
  "consent.briefLoading": { en: "Getting the brief", hi: "सार तैयार हो रहा है", hinglish: "Brief taiyaar ho raha hai" },
  "consent.required": { en: "Needed to book", hi: "बुक करने के लिए ज़रूरी", hinglish: "Book karne ke liye zaroori" },
  "consent.days": { en: "The clinic can see it for", hi: "क्लीनिक इसे देख सकेगा", hinglish: "Clinic ise dekh sakega" },
  "consent.daysN": { en: "{n} days", hi: "{n} दिन", hinglish: "{n} din" },
  "consent.stop": { en: "You can stop sharing at any time: Settings, then Shared with doctors.", hi: "आप कभी भी साझा करना रोक सकते हैं: सेटिंग्स, फिर \"डॉक्टरों के साथ साझा\"।", hinglish: "Aap kabhi bhi sharing rok sakte hain: Settings, phir \"Doctors ke saath shared\"." },
  "consent.agree": { en: "I agree to send this request to {clinic} and to share what is shown above, for the days I chose.", hi: "मैं यह अनुरोध {clinic} को भेजने और ऊपर दिखाई गई जानकारी चुने हुए दिनों तक साझा करने की सहमति देता/देती हूँ।", hinglish: "Main yeh request {clinic} ko bhejne aur upar dikhayi gayi jaankari chune hue dinon tak share karne ki sahmati deta/deti hoon." },
  "consent.note": { en: "This is a request. The clinic's doctor decides. Nothing is paid here.", hi: "यह एक अनुरोध है। क्लीनिक के डॉक्टर तय करते हैं। यहाँ कोई भुगतान नहीं होता।", hinglish: "Yeh ek request hai. Clinic ke doctor decide karte hain. Yahan koi payment nahin hota." },
  "consent.notDoctor": { en: "Rohini AI is not a doctor. It does not diagnose or advise treatment.", hi: "रोहिणी AI डॉक्टर नहीं है। यह निदान या इलाज की सलाह नहीं देता।", hinglish: "Rohini AI doctor nahin hai. Yeh diagnose ya ilaaj ki salah nahin deta." },
  "consent.sex.female": { en: "Female", hi: "महिला", hinglish: "Mahila" },
  "consent.sex.male": { en: "Male", hi: "पुरुष", hinglish: "Purush" },
  "consent.sex.other": { en: "Other", hi: "अन्य", hinglish: "Anya" },

  // ── sending
  "send.button": { en: "Send request", hi: "अनुरोध भेजें", hinglish: "Request bhejein" },
  "send.sending": { en: "Sending", hi: "भेज रहे हैं", hinglish: "Bhej rahe hain" },
  "send.sentTitle": { en: "Request sent", hi: "अनुरोध भेज दिया", hinglish: "Request bhej di" },
  "send.sentBody": { en: "{clinic} will answer here in the app.", hi: "{clinic} यहीं ऐप में जवाब देगा।", hinglish: "{clinic} yahin app mein jawab dega." },
  "send.mine": { en: "See my bookings", hi: "मेरी बुकिंग देखें", hinglish: "Meri bookings dekhein" },
  "send.err.generic": { en: "That did not go through. Please try again.", hi: "यह नहीं हो पाया। कृपया फिर कोशिश करें।", hinglish: "Yeh nahin ho paya. Kripya phir koshish karein." },
  "send.err.taken": { en: "That time was just taken. Please choose another time.", hi: "वह समय अभी भर गया। कृपया दूसरा समय चुनें।", hinglish: "Woh time abhi bhar gaya. Kripya doosra time chunein." },
  "send.err.pending": { en: "You already have 3 requests waiting. Please wait for an answer or cancel one.", hi: "आपके 3 अनुरोध पहले से इंतज़ार में हैं। कृपया जवाब का इंतज़ार करें या एक रद्द करें।", hinglish: "Aapki 3 requests pehle se intezaar mein hain. Kripya jawab ka intezaar karein ya ek cancel karein." },
  "send.err.many": { en: "Too many requests today. Please try again tomorrow.", hi: "आज बहुत अनुरोध हो गए। कृपया कल फिर कोशिश करें।", hinglish: "Aaj bahut requests ho gayi. Kripya kal phir koshish karein." },
  "send.err.already": { en: "You already have a request with this clinic. See my bookings.", hi: "इस क्लीनिक के साथ आपका अनुरोध पहले से है। मेरी बुकिंग देखें।", hinglish: "Is clinic ke saath aapki request pehle se hai. Meri bookings dekhein." },
  "send.err.version": { en: "The wording changed. Please reload the app and try again.", hi: "शब्द बदल गए हैं। कृपया ऐप दोबारा खोलकर फिर कोशिश करें।", hinglish: "Words badal gaye hain. Kripya app dobara kholkar phir koshish karein." },

  // ── my bookings
  "bk.title": { en: "My bookings", hi: "मेरी बुकिंग", hinglish: "Meri bookings" },
  "bk.intro": { en: "Your requests and what each clinic answered.", hi: "आपके अनुरोध और हर क्लीनिक का जवाब।", hinglish: "Aapki requests aur har clinic ka jawab." },
  "bk.empty": { en: "No bookings yet.", hi: "अभी कोई बुकिंग नहीं।", hinglish: "Abhi koi booking nahin." },
  "bk.error": { en: "We could not load your bookings.", hi: "आपकी बुकिंग नहीं खुल पाई।", hinglish: "Aapki bookings nahin khul payi." },
  "bk.chooseDoctor": { en: "Choose another doctor", hi: "दूसरा डॉक्टर चुनें", hinglish: "Doosra doctor chunein" },
  "bk.waiting.title": { en: "Waiting for the clinic", hi: "क्लीनिक के जवाब का इंतज़ार", hinglish: "Clinic ke jawab ka intezaar" },
  "bk.waiting.by": { en: "{clinic} will answer here in the app. If there is no answer by {by}, the request ends by itself.", hi: "{clinic} यहीं ऐप में जवाब देगा। {by} तक जवाब न मिले तो अनुरोध अपने आप खत्म हो जाएगा।", hinglish: "{clinic} yahin app mein jawab dega. {by} tak jawab na mile to request apne aap khatam ho jayegi." },
  "bk.waiting.next": { en: "What happens next: the clinic confirms, says no, or suggests another time. You will see it here and in your notices.", hi: "आगे क्या होगा: क्लीनिक पक्का करेगा, मना करेगा या दूसरा समय सुझाएगा। आप इसे यहाँ और सूचनाओं में देखेंगे।", hinglish: "Aage kya hoga: clinic confirm karega, mana karega ya doosra time sujhayega. Aap ise yahan aur notices mein dekhenge." },
  "bk.cancel": { en: "Cancel request", hi: "अनुरोध रद्द करें", hinglish: "Request cancel karein" },
  "bk.cancelAppt": { en: "Cancel appointment", hi: "अपॉइंटमेंट रद्द करें", hinglish: "Appointment cancel karein" },
  "bk.cancelAsk": { en: "Cancel this booking? The clinic is told and stops seeing your summary.", hi: "यह बुकिंग रद्द करें? क्लीनिक को बता दिया जाएगा और वह आपका सार देखना बंद कर देगा।", hinglish: "Yeh booking cancel karein? Clinic ko bata diya jayega aur woh aapka summary dekhna band kar dega." },
  "bk.cancelYes": { en: "Yes, cancel", hi: "हाँ, रद्द करें", hinglish: "Haan, cancel karein" },
  "bk.cancelNo": { en: "No, keep it", hi: "नहीं, रहने दें", hinglish: "Nahin, rehne dein" },
  "bk.cancelled": { en: "Cancelled. The clinic has been told.", hi: "रद्द हो गया। क्लीनिक को बता दिया गया है।", hinglish: "Cancel ho gaya. Clinic ko bata diya gaya hai." },
  "bk.confirmed.title": { en: "Confirmed", hi: "पक्का हुआ", hinglish: "Confirm ho gaya" },
  "bk.confirmed.body": { en: "{clinic} confirmed your time.", hi: "{clinic} ने आपका समय पक्का किया।", hinglish: "{clinic} ne aapka time confirm kiya." },
  "bk.calendar": { en: "Add to calendar", hi: "कैलेंडर में जोड़ें", hinglish: "Calendar mein jodein" },
  "bk.directions": { en: "Get directions", hi: "रास्ता देखें", hinglish: "Rasta dekhein" },
  "bk.call": { en: "Call the clinic", hi: "क्लीनिक को फ़ोन करें", hinglish: "Clinic ko phone karein" },
  "bk.change": { en: "Change time", hi: "समय बदलें", hinglish: "Time badlein" },
  "bk.changeAsk": { en: "To change the time, this booking is cancelled first. Then you choose another time.", hi: "समय बदलने के लिए यह बुकिंग पहले रद्द होगी। फिर आप दूसरा समय चुनें।", hinglish: "Time badalne ke liye yeh booking pehle cancel hogi. Phir aap doosra time chunein." },
  "bk.changeYes": { en: "Cancel and choose another", hi: "रद्द करें और दूसरा चुनें", hinglish: "Cancel karein aur doosra chunein" },
  "bk.proposed.title": { en: "{clinic} suggests another time", hi: "{clinic} दूसरा समय सुझा रहा है", hinglish: "{clinic} doosra time suggest kar raha hai" },
  "bk.proposed.was": { en: "You asked for {when}.", hi: "आपने {when} माँगा था।", hinglish: "Aapne {when} maanga tha." },
  "bk.proposed.accept": { en: "Accept this time", hi: "यह समय मंज़ूर", hinglish: "Yeh time manzoor" },
  "bk.proposed.decline": { en: "No, thanks", hi: "नहीं, धन्यवाद", hinglish: "Nahin, dhanyavaad" },
  "bk.proposed.by": { en: "Please answer by {by}.", hi: "कृपया {by} तक जवाब दें।", hinglish: "Kripya {by} tak jawab dein." },
  "bk.declined.title": { en: "The clinic could not take this request", hi: "क्लीनिक यह अनुरोध नहीं ले सका", hinglish: "Clinic yeh request nahin le saka" },
  "bk.declined.body": { en: "That is okay. You can choose another doctor. Your details are no longer shared.", hi: "कोई बात नहीं। आप दूसरा डॉक्टर चुन सकते हैं। आपकी जानकारी अब साझा नहीं है।", hinglish: "Koi baat nahin. Aap doosra doctor chun sakte hain. Aapki jaankari ab share nahin hai." },
  "bk.expired.title": { en: "No answer in time", hi: "समय पर जवाब नहीं मिला", hinglish: "Time par jawab nahin mila" },
  "bk.expired.body": { en: "The clinic did not answer in time, so the request ended. Your details are no longer shared. You can choose another doctor.", hi: "क्लीनिक ने समय पर जवाब नहीं दिया, इसलिए अनुरोध खत्म हो गया। आपकी जानकारी अब साझा नहीं है। आप दूसरा डॉक्टर चुन सकते हैं।", hinglish: "Clinic ne time par jawab nahin diya, isliye request khatam ho gayi. Aapki jaankari ab share nahin hai. Aap doosra doctor chun sakte hain." },
  "bk.cancelledMine.title": { en: "You cancelled this", hi: "आपने इसे रद्द किया", hinglish: "Aapne ise cancel kiya" },
  "bk.cancelledClinic.title": { en: "The clinic cancelled this appointment", hi: "क्लीनिक ने यह अपॉइंटमेंट रद्द किया", hinglish: "Clinic ne yeh appointment cancel kiya" },
  "bk.ended.body": { en: "You can choose another doctor.", hi: "आप दूसरा डॉक्टर चुन सकते हैं।", hinglish: "Aap doosra doctor chun sakte hain." },
  "bk.completed.title": { en: "Visit done", hi: "मुलाक़ात हो गई", hinglish: "Mulaqaat ho gayi" },
  "bk.noShow.title": { en: "Marked as not attended", hi: "आए नहीं के रूप में दर्ज", hinglish: "Aaye nahin ke roop mein darj" },
  "bk.reply": { en: "The clinic wrote: {reply}", hi: "क्लीनिक ने लिखा: {reply}", hinglish: "Clinic ne likha: {reply}" },
  "bk.shareUntil": { en: "The clinic can see your summary until {date}.", hi: "क्लीनिक आपका सार {date} तक देख सकता है।", hinglish: "Clinic aapka summary {date} tak dekh sakta hai." },
  "bk.fail": { en: "That did not go through. Please try again.", hi: "यह नहीं हो पाया। कृपया फिर कोशिश करें।", hinglish: "Yeh nahin ho paya. Kripya phir koshish karein." },

  // ── notices inbox
  "nt.title": { en: "Notices", hi: "सूचनाएँ", hinglish: "Notices" },
  "nt.intro": { en: "News about your bookings.", hi: "आपकी बुकिंग की खबरें।", hinglish: "Aapki bookings ki khabrein." },
  "nt.empty": { en: "No notices yet.", hi: "अभी कोई सूचना नहीं।", hinglish: "Abhi koi notice nahin." },
  "nt.error": { en: "We could not load your notices.", hi: "आपकी सूचनाएँ नहीं खुल पाईं।", hinglish: "Aapke notices nahin khul paye." },
  "nt.markAll": { en: "Mark all read", hi: "सब पढ़ा हुआ करें", hinglish: "Sab padha hua karein" },
  "nt.bell": { en: "Notices", hi: "सूचनाएँ", hinglish: "Notices" },
  "nt.bellN": { en: "Notices, {n} unread", hi: "सूचनाएँ, {n} अनपढ़ी", hinglish: "Notices, {n} unread" },
  "nt.unread": { en: "New", hi: "नई", hinglish: "Naya" },
  "nt.open": { en: "Open", hi: "खोलें", hinglish: "Kholein" },
  "nt.type.new_request": { en: "New appointment request", hi: "नया अपॉइंटमेंट अनुरोध", hinglish: "Naya appointment request" },
  "nt.type.confirmed": { en: "Appointment confirmed", hi: "अपॉइंटमेंट पक्का हुआ", hinglish: "Appointment confirm hua" },
  "nt.type.declined": { en: "Request declined", hi: "अनुरोध मना किया गया", hinglish: "Request decline hui" },
  "nt.type.proposed_other_time": { en: "Another time suggested", hi: "दूसरा समय सुझाया गया", hinglish: "Doosra time suggest kiya gaya" },
  "nt.type.proposal_accepted": { en: "Time accepted", hi: "समय मंज़ूर हुआ", hinglish: "Time manzoor hua" },
  "nt.type.proposal_declined": { en: "Time declined", hi: "समय नामंज़ूर हुआ", hinglish: "Time namanzoor hua" },
  "nt.type.cancelled_by_patient": { en: "Appointment cancelled", hi: "अपॉइंटमेंट रद्द हुआ", hinglish: "Appointment cancel hua" },
  "nt.type.cancelled_by_clinic": { en: "Appointment cancelled by the clinic", hi: "क्लीनिक ने अपॉइंटमेंट रद्द किया", hinglish: "Clinic ne appointment cancel kiya" },
  "nt.type.expired": { en: "Request expired", hi: "अनुरोध की समय-सीमा खत्म", hinglish: "Request ki time-seema khatam" },
  "nt.type.share_revoked": { en: "Sharing stopped", hi: "साझा करना रोका गया", hinglish: "Sharing roki gayi" },

  // ── shared with doctors
  "sh.title": { en: "Shared with doctors", hi: "डॉक्टरों के साथ साझा", hinglish: "Doctors ke saath shared" },
  "sh.row": { en: "Shared with doctors", hi: "डॉक्टरों के साथ साझा", hinglish: "Doctors ke saath shared" },
  "sh.intro": { en: "Clinics that can see something you sent. You can stop any of them at any time.", hi: "वे क्लीनिक जो आपका भेजा कुछ देख सकते हैं। आप किसी को भी कभी भी रोक सकते हैं।", hinglish: "Woh clinics jo aapka bheja kuch dekh sakte hain. Aap kisi ko bhi kabhi bhi rok sakte hain." },
  "sh.empty": { en: "You have not shared anything with a doctor.", hi: "आपने किसी डॉक्टर के साथ कुछ साझा नहीं किया है।", hinglish: "Aapne kisi doctor ke saath kuch share nahin kiya hai." },
  "sh.error": { en: "We could not load this list.", hi: "यह सूची नहीं खुल पाई।", hinglish: "Yeh list nahin khul payi." },
  "sh.what": { en: "Shared: {what}", hi: "साझा किया: {what}", hinglish: "Share kiya: {what}" },
  "sh.what.brief": { en: "one-page brief", hi: "एक पन्ने का सार", hinglish: "ek page ka brief" },
  "sh.what.name": { en: "name, age and sex", hi: "नाम, उम्र और लिंग", hinglish: "naam, umar aur ling" },
  "sh.what.phone": { en: "phone number", hi: "फ़ोन नंबर", hinglish: "phone number" },
  "sh.until": { en: "Until {date}", hi: "{date} तक", hinglish: "{date} tak" },
  "sh.opened": { en: "Opened {n} times", hi: "{n} बार खोला गया", hinglish: "{n} baar khola gaya" },
  "sh.notOpened": { en: "Not opened yet", hi: "अभी खोला नहीं गया", hinglish: "Abhi khola nahin gaya" },
  "sh.stopped": { en: "Sharing stopped", hi: "साझा करना बंद", hinglish: "Sharing band" },
  "sh.ended": { en: "Sharing ended", hi: "साझा करना खत्म", hinglish: "Sharing khatam" },
  "sh.stop": { en: "Stop sharing", hi: "साझा करना रोकें", hinglish: "Sharing rokein" },
  "sh.stopAsk": { en: "Stop sharing with {clinic}? A waiting or coming appointment there will be cancelled.", hi: "{clinic} के साथ साझा करना रोकें? वहाँ का इंतज़ार वाला या आने वाला अपॉइंटमेंट रद्द हो जाएगा।", hinglish: "{clinic} ke saath sharing rokein? Wahan ka waiting ya aane wala appointment cancel ho jayega." },
  "sh.stopYes": { en: "Yes, stop sharing", hi: "हाँ, रोकें", hinglish: "Haan, rokein" },
  "sh.stopNo": { en: "No, keep sharing", hi: "नहीं, जारी रखें", hinglish: "Nahin, jaari rakhein" },
  "sh.done": { en: "Sharing stopped.", hi: "साझा करना रोक दिया गया।", hinglish: "Sharing rok di gayi." },
  "sh.doneCancelled": { en: "Sharing stopped and the appointment was cancelled.", hi: "साझा करना रोका गया और अपॉइंटमेंट रद्द हुआ।", hinglish: "Sharing roki gayi aur appointment cancel hua." },
  "sh.fail": { en: "That did not go through. Please try again.", hi: "यह नहीं हो पाया। कृपया फिर कोशिश करें।", hinglish: "Yeh nahin ho paya. Kripya phir koshish karein." },

  // ── shared bits
  "common.loading": { en: "Loading", hi: "खुल रहा है", hinglish: "Khul raha hai" },
  "common.retry": { en: "Try again", hi: "फिर कोशिश करें", hinglish: "Phir koshish karein" },
  "ics.summary": { en: "Appointment at {clinic}", hi: "{clinic} में अपॉइंटमेंट", hinglish: "{clinic} mein appointment" },
  "ics.desc": { en: "Confirmed by the clinic in Rohini AI.", hi: "रोहिणी AI में क्लीनिक ने पक्का किया।", hinglish: "Rohini AI mein clinic ne confirm kiya." },
};

export function tvp(key: string, vars: Record<string, string | number> = {}, lang: Lang = "en"): string {
  const entry = VISIT_PATIENT[key];
  const template = (lang === "en" ? undefined : entry?.[lang]) ?? entry?.en ?? key;
  return template.replace(/\{(\w+)\}/g, (_, name: string) => String(vars[name] ?? `{${name}}`));
}

/** Cities for the "no location" fallback: a spot in each (city centre), so the nearest-first list still works with no typing. */
export const CITIES: { id: string; en: string; hi: string; lat: number; lng: number }[] = [
  { id: "delhi", en: "Delhi", hi: "दिल्ली", lat: 28.6139, lng: 77.209 },
  { id: "mumbai", en: "Mumbai", hi: "मुंबई", lat: 19.076, lng: 72.8777 },
  { id: "bengaluru", en: "Bengaluru", hi: "बेंगलुरु", lat: 12.9716, lng: 77.5946 },
  { id: "hyderabad", en: "Hyderabad", hi: "हैदराबाद", lat: 17.385, lng: 78.4867 },
  { id: "chennai", en: "Chennai", hi: "चेन्नई", lat: 13.0827, lng: 80.2707 },
  { id: "kolkata", en: "Kolkata", hi: "कोलकाता", lat: 22.5726, lng: 88.3639 },
  { id: "pune", en: "Pune", hi: "पुणे", lat: 18.5204, lng: 73.8567 },
  { id: "ahmedabad", en: "Ahmedabad", hi: "अहमदाबाद", lat: 23.0225, lng: 72.5714 },
  { id: "jaipur", en: "Jaipur", hi: "जयपुर", lat: 26.9124, lng: 75.7873 },
  { id: "lucknow", en: "Lucknow", hi: "लखनऊ", lat: 26.8467, lng: 80.9462 },
  { id: "indore", en: "Indore", hi: "इंदौर", lat: 22.7196, lng: 75.8577 },
  { id: "bhopal", en: "Bhopal", hi: "भोपाल", lat: 23.2599, lng: 77.4126 },
];
