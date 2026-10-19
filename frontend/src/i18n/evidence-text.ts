import type { Lang } from "@/domain/case-report";
import { en, type MessageKey } from "./en";

/**
 * Hindi and Hinglish for every `evidence.*` string, in the same three languages the report already uses. The UI
 * catalogue itself is English only, so these live next to it; a key missing here falls back to English.
 * Wording is written by the Agent Jenny team; it is plain, never technical, and never says a marking shows what the patient did.
 */
type Translated = { hi: string; hinglish: string };
const TR: Partial<Record<MessageKey, Translated>> = {
  "evidence.title": { hi: "आपके पर्चे पर Agent Jenny ने क्या देखा", hinglish: "Aapke parche par Agent Jenny ne kya dekha" },
  "evidence.intro": {
    hi: "Agent Jenny ने जो पंक्तियाँ पढ़ीं और जो निशान देखे, उन्हें जाँच लें। निशान सिर्फ़ पन्ने पर दिखी चीज़ें हैं; वे आपकी दवाइयाँ नहीं बदलते।",
    hinglish: "Agent Jenny ne jo lines padhi aur jo nishaan dekhe, unhein check kar lein. Nishaan sirf page par dikhi cheezein hain; woh aapki dawaiyan nahin badalte.",
  },
  "evidence.none": { hi: "आपके दस्तावेज़ों में कोई पर्चा नहीं मिला।", hinglish: "Aapke documents mein koi parcha nahin mila." },
  "evidence.loadFailed": { hi: "अभी इसे नहीं दिखा पाए।", hinglish: "Abhi ise nahin dikha paaye." },
  "evidence.state.unreadable": { hi: "यह पन्ना पढ़ा नहीं जा सका।", hinglish: "Yeh page padha nahin ja saka." },
  "evidence.state.detectorUnavailable": {
    hi: "इस बार हम इस पन्ने पर निशान नहीं जाँच पाए। छपी पंक्तियाँ फिर भी दिख रही हैं।",
    hinglish: "Is baar hum is page par nishaan check nahin kar paaye. Chhapi lines phir bhi dikh rahi hain.",
  },
  "evidence.state.lowConfidence": {
    hi: "इस पन्ने के कुछ हिस्से साफ़ नहीं थे, इसलिए निशानों को पंक्तियों से नहीं जोड़ा गया।",
    hinglish: "Is page ke kuch hisse saaf nahin the, isliye nishaanon ko lines se nahin joda gaya.",
  },
  "evidence.fix.image_quality_poor": {
    hi: "फ़ोटो पढ़ना मुश्किल है। कृपया ज़्यादा साफ़ फ़ोटो जोड़ें: ज़्यादा रोशनी, फ़ोन स्थिर, और पन्ने के चारों किनारे फ़ोटो में।",
    hinglish: "Photo padhna mushkil hai. Kripya zyada saaf photo jodein: zyada roshni, phone sthir, aur page ke chaaron kinare photo mein.",
  },
  "evidence.fix.image_not_readable": {
    hi: "यह फ़ाइल तस्वीर के रूप में खुल नहीं सकी। कृपया फ़ोटो दोबारा जोड़ें।",
    hinglish: "Yeh file tasveer ke roop mein khul nahin saki. Kripya photo dobara jodein.",
  },
  "evidence.fix.file_not_available": {
    hi: "अभी यह फ़ाइल नहीं खुल सकी। कृपया इसे दोबारा जोड़ें।",
    hinglish: "Abhi yeh file nahin khul saki. Kripya ise dobara jodein.",
  },
  "evidence.fix.default": { hi: "कृपया इस पन्ने की ज़्यादा साफ़ फ़ोटो जोड़ें।", hinglish: "Kripya is page ki zyada saaf photo jodein." },
  "evidence.image.loading": { hi: "पन्ना खुल रहा है…", hinglish: "Page khul raha hai…" },
  "evidence.image.failed": { hi: "पन्ने की तस्वीर नहीं दिखाई जा सकी।", hinglish: "Page ki tasveer nahin dikhai ja saki." },
  "evidence.image.retry": { hi: "फिर दिखाएँ", hinglish: "Phir dikhayein" },
  "evidence.pageLabel": { hi: "पर्चे का पन्ना {page}", hinglish: "Parche ka page {page}" },
  "evidence.pick": { hi: "देखने के लिए घेरे हुए हिस्से को चुनें।", hinglish: "Dekhne ke liye ghere hue hisse ko chunein." },
  "evidence.closePanel": { hi: "बंद करें", hinglish: "Band karein" },
  "evidence.kind.line": { hi: "छपी पंक्ति", hinglish: "Chhapi line" },
  "evidence.kind.mark": { hi: "पन्ने पर दिखा निशान", hinglish: "Page par dikha nishaan" },
  "evidence.clarity.clear": { hi: "साफ़", hinglish: "Saaf" },
  "evidence.clarity.not_fully_clear": { hi: "पूरी तरह साफ़ नहीं", hinglish: "Poori tarah saaf nahin" },
  "evidence.clarity.could_not_be_read": { hi: "पढ़ा नहीं जा सका", hinglish: "Padha nahin ja saka" },
  "evidence.status.unreviewed": { hi: "अभी जाँचा नहीं", hinglish: "Abhi check nahin kiya" },
  "evidence.status.confirmed": { hi: "पुष्टि हुई", hinglish: "Pushti hui" },
  "evidence.status.corrected": { hi: "सुधारा गया", hinglish: "Sudhara gaya" },
  "evidence.status.rejected": { hi: "ख़ारिज किया", hinglish: "Kharij kiya" },
  "evidence.mark.note": {
    hi: "कोई निशान यह नहीं बता सकता कि दवा शुरू की गई, बंद की गई, ली गई, लिखी गई या बदली गई।",
    hinglish: "Koi nishaan yeh nahin bata sakta ki dawai shuru ki gayi, band ki gayi, li gayi, likhi gayi ya badli gayi.",
  },
  "evidence.mark.nextTo": { hi: "इस पंक्ति के पास: {line}", hinglish: "Is line ke paas: {line}" },
  "evidence.mark.unlinked": { hi: "यह किसी पंक्ति से जुड़ा नहीं है।", hinglish: "Yeh kisi line se juda nahin hai." },
  "evidence.mark.type.tick_check": { hi: "सही का निशान", hinglish: "Sahi ka nishaan" },
  "evidence.mark.type.cross": { hi: "क्रॉस", hinglish: "Cross" },
  "evidence.mark.type.circle": { hi: "गोला", hinglish: "Gola" },
  "evidence.mark.type.underline": { hi: "रेखांकन", hinglish: "Underline" },
  "evidence.mark.type.strike_through": { hi: "शब्दों पर लकीर", hinglish: "Shabdon par lakeer" },
  "evidence.mark.type.arrow": { hi: "तीर", hinglish: "Teer" },
  "evidence.mark.type.handwritten_correction": { hi: "हाथ से लिखा नोट", hinglish: "Haath se likha note" },
  "evidence.mark.type.checkbox": { hi: "डिब्बा", hinglish: "Dibba" },
  "evidence.mark.type.unknown": { hi: "दूसरा निशान", hinglish: "Doosra nishaan" },
  "evidence.confirm.line": { hi: "यह पंक्ति सही पढ़ी गई है", hinglish: "Yeh line sahi padhi gayi hai" },
  "evidence.confirm.mark": { hi: "यह निशान पन्ने पर है", hinglish: "Yeh nishaan page par hai" },
  "evidence.correct": { hi: "सुधारें", hinglish: "Sudharein" },
  "evidence.reject.line": { hi: "यह पर्चे की पंक्ति नहीं है", hinglish: "Yeh parche ki line nahin hai" },
  "evidence.reject.mark": { hi: "यहाँ कुछ नहीं है", hinglish: "Yahan kuch nahin hai" },
  "evidence.save": { hi: "सुधार सहेजें", hinglish: "Sudhaar save karein" },
  "evidence.cancel": { hi: "रद्द करें", hinglish: "Cancel karein" },
  "evidence.field.medicine": { hi: "दवा का नाम", hinglish: "Dawai ka naam" },
  "evidence.field.strength": { hi: "मात्रा (जैसे 500 mg)", hinglish: "Matra (jaise 500 mg)" },
  "evidence.field.frequency": { hi: "कितनी बार (जैसे BD, TDS, 1-0-1)", hinglish: "Kitni baar (jaise BD, TDS, 1-0-1)" },
  "evidence.field.days": { hi: "कितने दिन", hinglish: "Kitne din" },
  "evidence.field.markType": { hi: "यह कैसा निशान है?", hinglish: "Yeh kaisa nishaan hai?" },
  "evidence.saving": { hi: "सहेजा जा रहा है…", hinglish: "Save ho raha hai…" },
  "evidence.error.save": { hi: "अभी इसे सहेज नहीं पाए। कृपया फिर कोशिश करें।", hinglish: "Abhi ise save nahin kar paaye. Kripya phir koshish karein." },
  "evidence.error.conflict": {
    hi: "यह कहीं और बदल गया था। हमने इसे ताज़ा कर दिया है, कृपया फिर देखें।",
    hinglish: "Yeh kahin aur badal gaya tha. Humne ise taaza kar diya hai, kripya phir dekhein.",
  },
  "evidence.error.invalid": { hi: "कृपया जानकारी जाँचकर फिर कोशिश करें।", hinglish: "Kripya jaankari check karke phir koshish karein." },
  "evidence.reanalyse.hint": {
    hi: "छपी पंक्तियों में आपके बदलाव अगली बार दोबारा जाँच करने पर इस्तेमाल होंगे। आपकी पिछली रिपोर्ट सुरक्षित रहती है।",
    hinglish: "Chhapi lines mein aapke badlav agli baar dobara jaanch karne par istemaal honge. Aapki pichhli report surakshit rehti hai.",
  },
  "evidence.reanalyse.button": { hi: "मेरे सुधारों के साथ दोबारा जाँचें", hinglish: "Mere sudharon ke saath dobara jaanchein" },
  "evidence.notes": { hi: "आपके डॉक्टर के लिए", hinglish: "Aapke doctor ke liye" },
};

export const EVIDENCE_KEYS = Object.keys(en).filter((k) => k.startsWith("evidence.")) as MessageKey[];
export const translatedKeys = (): MessageKey[] => Object.keys(TR) as MessageKey[];

let active: Lang = "en";
/** The language of the case the evidence belongs to (its report language). Called by the component before it renders. */
export function setEvidenceLanguage(lang: Lang | undefined) {
  active = lang ?? "en";
}

/** An evidence string in the active language, English when a translation is missing. `{vars}` are filled in. */
export function te(key: MessageKey, vars: Record<string, string | number> = {}, lang: Lang = active): string {
  const template = (lang === "en" ? undefined : TR[key]?.[lang]) ?? en[key] ?? key;
  return template.replace(/\{(\w+)\}/g, (_, name: string) => String(vars[name] ?? `{${name}}`));
}
export const tek = (key: string, vars?: Record<string, string | number>, lang?: Lang) => te(key as MessageKey, vars, lang);
