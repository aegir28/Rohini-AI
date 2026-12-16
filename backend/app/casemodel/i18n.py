"""Wording for everything the rules and the question engine say, in four registers generated from the same parameters:
`en` (detailed), `simple` (short sentences, plain words, about a 9-10 year old reading level), `hi` (Hindi) and
`hinglish` (Hindi in Latin script). Values (dates, names, numbers) are never translated; they are inserted as written.

Anything not covered here (a free-text finding from a model) is shown in English in every language: the report says so
instead of pretending. These strings are written by the Rohini AI team and have not had a native-speaker medical review."""

from typing import TypedDict


class Say(TypedDict):
    en: str
    simple: str
    hi: str
    hinglish: str


LANGS = ("en", "simple", "hi", "hinglish")

# (rule, variant) -> templates with {placeholders}
T: dict[tuple[str, str], Say] = {
    ("R01", "x"): {
        "en": "{Doc} is dated {when}, which is before the injury or onset the records give ({inj}). The dates cannot both describe the same event.",
        "simple": "{Doc} has the date {when}. That is before the injury date ({inj}). Both dates cannot be right for the same event.",
        "hi": "{doc} पर तारीख {when} है, जो रिकॉर्ड में दी गई चोट/शुरुआत की तारीख ({inj}) से पहले की है। दोनों तारीखें एक ही घटना की नहीं हो सकतीं।",
        "hinglish": "{doc} par date {when} hai, jo record mein di gayi chot ya shuruaat ki date ({inj}) se pehle ki hai. Dono dates ek hi ghatna ki nahin ho sakti.",
    },
    ("R01", "estimated"): {
        "en": "{Doc} is dated {when}, which is before the injury or onset the records give ({inj}, an estimate). The dates cannot both describe the same event.",
        "simple": "{Doc} has the date {when}. That is before the injury date ({inj}, a rough guess). Both dates cannot be right for the same event.",
        "hi": "{doc} पर तारीख {when} है, जो रिकॉर्ड में दी गई चोट/शुरुआत की तारीख ({inj}, अनुमानित) से पहले की है। दोनों तारीखें एक ही घटना की नहीं हो सकतीं।",
        "hinglish": "{doc} par date {when} hai, jo record mein di gayi chot ya shuruaat ki date ({inj}, anumaanit) se pehle ki hai. Dono dates ek hi ghatna ki nahin ho sakti.",
    },
    ("R02", "named"): {
        "en": "A patient name or initial ({names}) is written on {labels}, but {n} other document(s) carry no name at all. Nothing on the documents shows they belong to the same person.",
        "simple": "A name or initial ({names}) is on {labels}. {n} other document(s) have no name. Nothing shows they are all for the same person.",
        "hi": "{labels} पर मरीज़ का नाम या अक्षर ({names}) लिखा है, पर {n} अन्य दस्तावेज़ों पर कोई नाम नहीं है। कुछ भी यह नहीं दिखाता कि वे एक ही व्यक्ति के हैं।",
        "hinglish": "{labels} par mareez ka naam ya akshar ({names}) likha hai, par {n} baaki documents par koi naam nahin hai. Kuch nahin dikhata ki ve ek hi vyakti ke hain.",
    },
    ("R02", "other_person"): {
        "en": "{Doc} seems to belong to someone else (it shows {who}, which does not match this patient). Its results have been left out of this report. Please check whose report it is.",
        "simple": "{Doc} looks like another person's report (it shows {who}). We did not use it. Please check whose report it is.",
        "hi": "{doc} किसी और व्यक्ति की लगती है (उस पर {who} लिखा है, जो इस मरीज़ से मेल नहीं खाता)। इसके नतीजे इस रिपोर्ट में शामिल नहीं किए गए हैं। कृपया जाँचें कि यह किसकी रिपोर्ट है।",
        "hinglish": "{doc} kisi aur vyakti ki lagti hai (us par {who} likha hai, jo is mareez se match nahin karta). Iske results is report mein shaamil nahin kiye gaye. Kripya check karein ki yeh kiski report hai.",
    },
    ("R02", "conflict"): {
        "en": 'Two documents carry different names: "{a}" and "{b}".',
        "simple": 'Two documents show different names: "{a}" and "{b}".',
        "hi": 'दो दस्तावेज़ों पर अलग-अलग नाम हैं: "{a}" और "{b}"।',
        "hinglish": 'Do documents par alag-alag naam hain: "{a}" aur "{b}".',
    },
    ("R03", "x"): {
        "en": "The report lists {a} views; the image shows {b}.",
        "simple": "The report says {a} views were taken. The image shows only {b}.",
        "hi": "रिपोर्ट में {a} व्यू लिखे हैं; तस्वीर में {b} दिखते हैं।",
        "hinglish": "Report mein {a} views likhe hain; image mein {b} dikhte hain.",
    },
    ("R04", "x"): {
        "en": "The report is dated {a} and the image {b}: {days} days apart, so they may not show the same study.",
        "simple": "The report is dated {a}. The image is dated {b}. That is {days} days apart, so they may be different studies.",
        "hi": "रिपोर्ट की तारीख {a} है और तस्वीर की {b}: {days} दिन का अंतर, इसलिए हो सकता है वे एक ही जाँच न हों।",
        "hinglish": "Report ki date {a} hai aur image ki {b}: {days} din ka antar, isliye ho sakta hai ve ek hi jaanch na hon.",
    },
    # What a person can ask a hospital or lab for (the Missing records request). A request, never advice.
    ("ASK", "result"): {
        "en": "The result of the {what}",
        "simple": "The result of the {what}",
        "hi": "{what} का नतीजा",
        "hinglish": "{what} ka nateeja",
    },
    ("ASK", "prescription"): {
        "en": "The prescription for the medicines",
        "simple": "The prescription (doctor's slip) for the medicines",
        "hi": "दवाइयों की पर्ची (प्रिस्क्रिप्शन)",
        "hinglish": "Dawaiyon ki parchi (prescription)",
    },
    ("ASK", "images"): {
        "en": "The images of the {what} (film, CD or digital copy)",
        "simple": "The pictures of the {what} (film, CD or a digital copy)",
        "hi": "{what} की तस्वीरें (फ़िल्म, सीडी या डिजिटल कॉपी)",
        "hinglish": "{what} ki tasveerein (film, CD ya digital copy)",
    },
    ("ASK", "report"): {
        "en": "The written report of the {what}",
        "simple": "The written report of the {what}",
        "hi": "{what} की लिखी हुई रिपोर्ट",
        "hinglish": "{what} ki likhi hui report",
    },
    ("R05", "x"): {
        "en": "A {what} was advised, but no result for it is in the records.",
        "simple": "A {what} was advised, but its result is not in the records.",
        "hi": "{what} की सलाह दी गई थी, पर उसका नतीजा रिकॉर्ड में नहीं है।",
        "hinglish": "{what} ki salah di gayi thi, par uska nateeja record mein nahin hai.",
    },
    ("R06", "x"): {
        "en": "Medicines are mentioned{names}, but no prescription was provided, so the medicine names, doses and directions cannot be confirmed.",
        "simple": "Medicines are mentioned{names}, but there is no prescription. So the names, doses and directions cannot be checked.",
        "hi": "दवाइयों का ज़िक्र है{names}, पर पर्ची (प्रिस्क्रिप्शन) नहीं दी गई, इसलिए दवा का नाम, मात्रा और तरीका पक्का नहीं किया जा सकता।",
        "hinglish": "Dawaiyon ka zikr hai{names}, par prescription nahin di gayi, isliye dawa ka naam, matra aur tareeka pakka nahin kiya ja sakta.",
    },
    ("R07", "denied"): {
        "en": 'The image appears to show something like "{kind}", while the report says there is none. This is an AI observation, not a diagnosis.',
        "simple": 'The image seems to show something like "{kind}", but the report says there is none. This is an AI guess about how it looks, not a diagnosis.',
        "hi": 'तस्वीर में "{kind}" जैसा कुछ दिखता है, जबकि रिपोर्ट कहती है कि ऐसा कुछ नहीं है। यह AI का अवलोकन है, निदान नहीं।',
        "hinglish": 'Image mein "{kind}" jaisa kuch dikhta hai, jabki report kehti hai ki aisa kuch nahin hai. Yeh AI ka observation hai, diagnosis nahin.',
    },
    ("R07", "unmentioned"): {
        "en": 'The image appears to show something like "{kind}", which the report does not mention. This is an AI observation, not a diagnosis.',
        "simple": 'The image seems to show something like "{kind}", which the report does not mention. This is an AI guess about how it looks, not a diagnosis.',
        "hi": 'तस्वीर में "{kind}" जैसा कुछ दिखता है, जिसका रिपोर्ट में ज़िक्र नहीं है। यह AI का अवलोकन है, निदान नहीं।',
        "hinglish": 'Image mein "{kind}" jaisa kuch dikhta hai, jiska report mein zikr nahin hai. Yeh AI ka observation hai, diagnosis nahin.',
    },
    ("R08", "x"): {
        "en": "The records name both the right and the left {part}: they may describe different sides.",
        "simple": "The records mention both the right and the left {part}. They may be talking about different sides.",
        "hi": "रिकॉर्ड में दायां और बायां दोनों {part} का ज़िक्र है: हो सकता है वे अलग-अलग तरफ़ की बात कर रहे हों।",
        "hinglish": "Record mein daayan aur baayan dono {part} ka zikr hai: ho sakta hai ve alag-alag taraf ki baat kar rahe hon.",
    },
    ("R09", "x"): {
        "en": "{name} is printed as {value}: {why}. It may be a typing or unit error in the document; it has not been changed.",
        "simple": "{name} is printed as {value}. {why}. It may be a typing or unit mistake in the document. We did not change it.",
        "hi": "{name} {value} छपा है: {why}। यह दस्तावेज़ में टाइपिंग या इकाई की ग़लती हो सकती है; इसे बदला नहीं गया है।",
        "hinglish": "{name} {value} chhapa hai: {why}. Yeh document mein typing ya unit ki galti ho sakti hai; ise badla nahin gaya hai.",
    },
    ("R10", "second_imaging_study"): {
        "en": "No second X-ray taken after the first one was found in the records.",
        "simple": "The records have no second X-ray after the first one.",
        "hi": "रिकॉर्ड में पहले एक्स-रे के बाद कोई दूसरा एक्स-रे नहीं मिला।",
        "hinglish": "Record mein pehle X-ray ke baad koi doosra X-ray nahin mila.",
    },
    ("R10", "follow_up_plan"): {
        "en": "No written treatment or follow-up plan was found.",
        "simple": "No written treatment plan or follow-up plan was found.",
        "hi": "इलाज या फ़ॉलो-अप की कोई लिखित योजना नहीं मिली।",
        "hinglish": "Ilaaj ya follow-up ki koi likhi hui yojana nahin mili.",
    },
    ("R10", "observation"): {
        "en": "{text}",
        "simple": "{text}",
        "hi": "{text}",
        "hinglish": "{text}",
    },
    ("R11", "synthetic_label"): {
        "en": "Some documents are labelled as synthetic or fictional test material.",
        "simple": "Some documents say they are made-up test papers, not real records.",
        "hi": "कुछ दस्तावेज़ों पर लिखा है कि वे कृत्रिम/काल्पनिक परीक्षण सामग्री हैं।",
        "hinglish": "Kuch documents par likha hai ki ve nakli/kaalpanik test material hain.",
    },
    ("R11", "sample_watermark"): {
        "en": "Some documents are marked as a sample or specimen.",
        "simple": "Some documents are marked as a sample.",
        "hi": "कुछ दस्तावेज़ों पर 'सैंपल' लिखा है।",
        "hinglish": "Kuch documents par 'sample' likha hai.",
    },
    ("R11", "missing_signature"): {
        "en": "Some documents show no signature, stamp or registration number.",
        "simple": "Some documents have no signature, stamp or registration number.",
        "hi": "कुछ दस्तावेज़ों पर हस्ताक्षर, मुहर या पंजीकरण संख्या नहीं है।",
        "hinglish": "Kuch documents par signature, stamp ya registration number nahin hai.",
    },
    ("R11", "missing_stamp"): {
        "en": "Some documents show no stamp.",
        "simple": "Some documents have no stamp.",
        "hi": "कुछ दस्तावेज़ों पर मुहर नहीं है।",
        "hinglish": "Kuch documents par muhar nahin hai.",
    },
    ("R12", "x"): {
        "en": "{name} appears more than once on {when} with different values ({values}).",
        "simple": "{name} appears twice on {when} with different numbers ({values}).",
        "hi": "{name} {when} को एक से ज़्यादा बार अलग-अलग मान ({values}) के साथ आया है।",
        "hinglish": "{name} {when} ko ek se zyada baar alag-alag value ({values}) ke saath aaya hai.",
    },
}

# Section titles and fixed labels carried in the report JSON so the page is generated from the same JSON.
LABELS: dict[str, dict[str, str]] = {
    "summary": {"en": "Summary", "hi": "सारांश", "hinglish": "Saransh"},
    "alerts": {"en": "Alerts", "hi": "चेतावनियाँ", "hinglish": "Chetavaniyan"},
    "timeline": {"en": "Timeline", "hi": "समयरेखा", "hinglish": "Samayrekha"},
    "findings": {
        "en": "Findings by area",
        "hi": "क्षेत्र के अनुसार निष्कर्ष",
        "hinglish": "Kshetra ke anusaar nishkarsh",
    },
    "images": {"en": "Images", "hi": "तस्वीरें", "hinglish": "Tasveeren"},
    "labs": {"en": "Labs and vitals", "hi": "लैब और वाइटल्स", "hinglish": "Lab aur vitals"},
    "medicines": {"en": "Medicines", "hi": "दवाइयाँ", "hinglish": "Dawaiyan"},
    "tests": {"en": "Tests", "hi": "जाँचें", "hinglish": "Jaanchein"},
    "usual_practice": {
        "en": "Treatment compared with usual practice",
        "hi": "इलाज और सामान्य तरीक़े की तुलना",
        "hinglish": "Ilaaj aur saamanya tareeke ki tulna",
    },
    "specialist": {
        "en": "Which specialist, and what to bring",
        "hi": "कौन-सा विशेषज्ञ और क्या साथ ले जाएँ",
        "hinglish": "Kaun sa visheshagya aur kya saath le jaayein",
    },
    "gaps": {
        "en": "Gaps and uncertainties",
        "hi": "कमियाँ और अनिश्चितताएँ",
        "hinglish": "Kamiyan aur anishchitataen",
    },
    "questions": {"en": "Questions to ask", "hi": "पूछने के सवाल", "hinglish": "Poochne ke sawaal"},
    "seek_help": {"en": "When to seek help", "hi": "मदद कब लें", "hinglish": "Madad kab lein"},
    "disclaimer": {"en": "Important", "hi": "ज़रूरी बात", "hinglish": "Zaroori baat"},
    "current_doctor": {
        "en": "For your current doctor",
        "hi": "आपके मौजूदा डॉक्टर के लिए",
        "hinglish": "Aapke maujooda doctor ke liye",
    },
    "second_doctor": {
        "en": "For the second-opinion doctor",
        "hi": "दूसरी राय वाले डॉक्टर के लिए",
        "hinglish": "Doosri raay wale doctor ke liye",
    },
    "ai_badge": {
        "en": "AI observation - needs clinician confirmation",
        "hi": "AI अवलोकन - डॉक्टर की पुष्टि ज़रूरी",
        "hinglish": "AI observation - doctor ki pushti zaroori",
    },
    "user_badge": {
        "en": "Reported by you",
        "hi": "आपके द्वारा बताया गया",
        "hinglish": "Aapke dwara bataya gaya",
    },
    "uncertain_badge": {"en": "Uncertain", "hi": "अनिश्चित", "hinglish": "Anishchit"},
    "urgent": {
        "en": "Seek urgent care now",
        "hi": "तुरंत आपातकालीन मदद लें",
        "hinglish": "Turant emergency madad lein",
    },
}
DISCLAIMER: Say = {
    "en": "Rohini AI helps you prepare for a conversation with a doctor. It is not a diagnosis, not medical advice and not a doctor's opinion. Do not start, stop or change any medicine because of this report. This is a prototype for synthetic data only.",
    "simple": "Rohini AI helps you get ready to talk to a doctor. It does not say what disease you have. Do not start, stop or change any medicine on your own because of it. This is a test version for made-up data only.",
    "hi": "Rohini AI आपको डॉक्टर से बातचीत की तैयारी में मदद करता है। यह निदान, चिकित्सा सलाह या डॉक्टर की राय नहीं है। इस रिपोर्ट के आधार पर कोई दवा शुरू, बंद या बदलें नहीं। यह केवल कृत्रिम डेटा के लिए प्रोटोटाइप है।",
    "hinglish": "Rohini AI aapko doctor se baat ki taiyaari mein madad karta hai. Yeh diagnosis, medical salah ya doctor ki raay nahin hai. Is report ke aadhar par koi dawa shuru, band ya badli na karein. Yeh sirf nakli data ke liye prototype hai.",
}
EMERGENCY: Say = {
    "en": "If this is an emergency, call 112 now or go to the nearest emergency department.",
    "simple": "If this is an emergency, call 112 now or go to the nearest hospital emergency room.",
    "hi": "यदि यह आपातकाल है, तो अभी 112 पर कॉल करें या नज़दीकी आपातकालीन विभाग में जाएँ।",
    "hinglish": "Agar yeh emergency hai, to abhi 112 par call karein ya nazdeeki emergency department mein jaayein.",
}


# The second banner level: signs to be seen by a doctor TODAY, not an emergency now. Draft, needs a doctor's review.
SEE_TODAY: Say = {
    "en": "Please see a doctor today about these signs, not at a routine visit. If they get worse, or you cannot breathe, "
    "faint or have chest pain, call 112.",
    "simple": "Please see a doctor today about this. Do not wait for a routine visit. If it gets worse, call 112.",
    "hi": "इन लक्षणों के लिए आज ही डॉक्टर को दिखाएँ, अगली नियमित मुलाक़ात का इंतज़ार न करें। हालत बिगड़े, साँस न आए, बेहोशी या छाती में दर्द हो तो 112 पर कॉल करें।",
    "hinglish": "In lakshanon ke liye aaj hi doctor ko dikhayein, routine visit ka intezaar na karein. Haalat bigde, saans na aaye, behoshi ya chest mein dard ho to 112 par call karein.",
}


def say(rule: str, variant: str, **params: str) -> Say:
    """The four wordings of one rule message with its parameters inserted. `Doc` is `doc` with a capital first
    letter, for a sentence that starts with it."""
    tpl = T[(rule, variant)]
    if "doc" in params:
        params = {**params, "Doc": params["doc"][:1].upper() + params["doc"][1:]}
    return {k: tpl[k].format(**params) for k in LANGS}  # type: ignore[literal-required, return-value]


def _say4(en: str, hi: str, hinglish: str) -> Say:
    """The simple register is the plain English one: these lines are written simply to begin with."""
    return {"en": en, "simple": en, "hi": hi, "hinglish": hinglish}


# One-line points for the dashboard (simple words, about a 9-10 year old reading level). {x} is filled with a value.
SHORT: dict[str, Say] = {
    "R01": _say4(
        "A document is dated before the injury.",
        "एक दस्तावेज़ की तारीख चोट से पहले की है।",
        "Ek document ki date chot se pehle ki hai.",
    ),
    "R02": _say4(
        "The papers do not all show the same person's name.",
        "सभी कागज़ों पर एक ही व्यक्ति का नाम नहीं दिखता।",
        "Sabhi kaagzon par ek hi vyakti ka naam nahin dikhta.",
    ),
    "R03": _say4(
        "The report says {a} views were taken, but the picture shows {b}.",
        "रिपोर्ट में {a} व्यू लिखे हैं, पर तस्वीर में {b} दिखते हैं।",
        "Report mein {a} views likhe hain, par image mein {b} dikhte hain.",
    ),
    "R04": _say4(
        "The report and the picture have different dates.",
        "रिपोर्ट और तस्वीर की तारीखें अलग हैं।",
        "Report aur image ki dates alag hain.",
    ),
    "R05": _say4(
        "A test was advised, but its result is missing.",
        "एक जाँच की सलाह दी गई थी, पर उसका नतीजा नहीं है।",
        "Ek jaanch ki salah di gayi thi, par uska nateeja nahin hai.",
    ),
    "R06": _say4(
        "Medicines are mentioned, but there is no prescription.",
        "दवाइयों का ज़िक्र है, पर पर्ची नहीं है।",
        "Dawaiyon ka zikr hai, par prescription nahin hai.",
    ),
    "R07": _say4(
        "The picture may show something the report does not mention.",
        "तस्वीर में कुछ ऐसा दिख सकता है जो रिपोर्ट में नहीं है।",
        "Image mein kuch aisa dikh sakta hai jo report mein nahin hai.",
    ),
    "R08": _say4(
        "Both the right and the left side are named.",
        "दायां और बायां दोनों तरफ़ का नाम आया है।",
        "Daayan aur baayan dono taraf ka naam aaya hai.",
    ),
    "R09": _say4(
        "One number looks impossible and may be a typing mistake.",
        "एक संख्या असंभव लगती है, शायद टाइपिंग की ग़लती है।",
        "Ek number asambhav lagta hai, shayad typing ki galti hai.",
    ),
    "R10": _say4(
        "A usual follow-up step is not in the records.",
        "आम तौर पर होने वाला एक अगला कदम रिकॉर्ड में नहीं है।",
        "Aam taur par hone wala ek agla kadam record mein nahin hai.",
    ),
    "R12": _say4(
        "The same test has two different numbers on one day.",
        "एक ही दिन एक ही जाँच के दो अलग नंबर हैं।",
        "Ek hi din ek hi jaanch ke do alag number hain.",
    ),
    "problem": _say4("Main problem: {x}.", "मुख्य समस्या: {x}।", "Mukhya samasya: {x}."),
    "symptoms": _say4("You told us about: {x}.", "आपने बताया: {x}।", "Aapne bataya: {x}."),
    "labs_ok": _say4(
        "Blood values: {a} of {b} are in the normal range.",
        "खून की जाँच: {b} में से {a} सामान्य सीमा में हैं।",
        "Khoon ki jaanch: {b} mein se {a} normal range mein hain.",
    ),
    "labs_unclear": _say4(
        "{x} cannot be judged because the report does not say if it was fasting.",
        "{x} को परखा नहीं जा सकता, क्योंकि रिपोर्ट में खाली पेट का ज़िक्र नहीं है।",
        "{x} ko parkha nahin ja sakta, kyunki report mein khaali pet ka zikr nahin hai.",
    ),
    "no_followup": _say4(
        "No second X-ray or follow-up plan is in the records.",
        "रिकॉर्ड में दूसरा एक्स-रे या आगे की योजना नहीं है।",
        "Record mein doosra X-ray ya aage ki yojana nahin hai.",
    ),
}

# Card labels and values for the top row of the dashboard.
CARDS: dict[str, Say] = {
    "problem": _say4("Main problem", "मुख्य समस्या", "Mukhya samasya"),
    "status": _say4("Status", "स्थिति", "Sthiti"),
    "discuss": _say4("Items to discuss", "बात करने के मुद्दे", "Baat karne ke mudde"),
    "tests": _say4("Tests pending", "बाकी जाँचें", "Baaki jaanchein"),
    "status_check": _say4("Needs a closer look", "ध्यान से देखने की ज़रूरत", "Dhyan se dekhne ki zaroorat"),
    "status_ok": _say4("Looks consistent", "सब मेल खाता है", "Sab mel khaata hai"),
    "none_found": _say4("Not stated", "नहीं बताया गया", "Nahin bataya gaya"),
    "hint_discuss": _say4("Tap to see them", "देखने के लिए दबाएँ", "Dekhne ke liye dabayein"),
    "hint_status": _say4("{x} points to check", "{x} बातें जाँचने की हैं", "{x} baatein jaanchne ki hain"),
    "hint_tests": _say4("Not found in the records", "रिकॉर्ड में नहीं मिलीं", "Record mein nahin mili"),
}


def short(key: str, **params: str) -> Say:
    tpl = SHORT[key] if key in SHORT else CARDS[key]
    return {k: tpl[k].format(**params) for k in LANGS}  # type: ignore[literal-required, return-value]
