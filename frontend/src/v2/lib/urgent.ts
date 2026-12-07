/**
 * The red-flag screen of the patient app: ONE table, used by the new-case screen (before any network call, credit check or
 * upload gate) and by the in-browser demo backend. Pure rules, no model, nothing stored or sent.
 *
 * It is a port of two backend tables, and `src/__tests__/v2/urgent.test.ts` runs the backend's own fixtures against it:
 *  - `serverScreen`: backend/app/safety/red_flags.py (what POST /cases refuses with 422 URGENT_HELP_NEEDED), English plus
 *    Hindi (Devanagari) and Hinglish (Roman Hindi).
 *  - `broadScreen`: backend/app/chat/safety.py `_URGENT` (what the follow-up chat answers first): wider words, English,
 *    Hindi and Hinglish, because someone typing to a chat should be told to get help even when the words are loose.
 */
export type UrgentCategory = "cardiac" | "stroke" | "breathing" | "bleeding" | "fainting" | "self_harm" | "seizure" | "allergy";

type Rule = [RegExp, UrgentCategory];

/** The same folding as the backend: NFC, lower case, the Devanagari nukta dropped (ज़ = ज), spaces collapsed. */
const fold = (t: string): string => t.normalize("NFD").replace(/़/g, "").normalize("NFC").replace(/\s+/g, " ").toLowerCase();

/* ---- backend/app/safety/red_flags.py ---- */
const SERVER_EN: Rule[] = [
  [/chest pain (right )?now|pain in (my )?chest (right )?now|crushing chest/i, "cardiac"],
  [/stroke|face (is )?drooping|slurred speech|sudden weakness/i, "stroke"],
  [/can'?t breathe|cannot breathe|breathless at rest|short of breath at rest|struggling to breathe/i, "breathing"],
  [/heavy bleeding|bleeding (heavily|a lot)|won'?t stop bleeding/i, "bleeding"],
  [/suicid|kill myself|end my life|want to die|harm myself/i, "self_harm"],
];
const GAP = "[^.?!।]{0,30}";
const NEAR = "[^.?!।]{0,20}";
const rx = (...parts: string[]): RegExp => new RegExp(fold(parts.join("|")), "i");
const SERVER_INDIC: Rule[] = [
  [
    rx(
      "आत्महत्या|aatmahatya|atmahatya",
      "मरना चाहत[ाी]|मर जाना चाहत[ाी]|मर जाऊं|मर जाऊँ|जान दे (?:दूं|दूँ|दूंगा|दूंगी)|जान देना चाहत[ाी]",
      "खुद को (?:खत्म|मार|नुकसान|चोट)|जीना नहीं चाहत[ाी]|जीने का मन नहीं|जिंदगी खत्म|ज़िंदगी खत्म",
      "marna chahta|marna chahti|mar jana chahta|mar jana chahti|mar jaun|mar jaaun|mar jaoon",
      "jaan de (?:dun|doon|dunga|dungi)|jaan dena chahta|jaan dena chahti|apni jaan le",
      "khud ko (?:khatam|maar|nuksan|chot|hurt)|jeena nahi[n]? chahta|jeena nahi[n]? chahti",
      "jeene ka (?:mann|man) nahi[n]?|zindagi khatam|jindagi khatam",
    ),
    "self_harm",
  ],
  [
    rx(
      "(?:सीने|छाती) ?(?:में|का|की|मे) (?:[^ ]+ ){0,2}(?:दर्द|भारीपन|जकड़न)" + GAP + "(?:हो रहा|हो रही|अभी|है)",
      "अभी" + GAP + "(?:सीने|छाती)" + GAP + "(?:दर्द|भारी)",
      "(?:seene|sine|seena|chhati|chati) ?(?:mein|me|main|ka|ki) (?:[a-z]+ ){0,2}(?:dard|bhaari|bhari|jakdan)" + GAP + "(?:ho raha|ho rahi|abhi|hai\\b)",
      "abhi" + GAP + "(?:seene|sine|chhati)" + GAP + "(?:dard|bhaari|bhari)",
    ),
    "cardiac",
  ],
  [
    rx(
      "चेहरा टेढ़ा|चेहरा टेढा|मुंह टेढ़ा|मुँह टेढ़ा|लकवा|ज़ुबान लड़खड़|जुबान लड़खड़",
      "अचानक" + NEAR + "बोलने में|बोलने में" + NEAR + "अचानक|अचानक" + NEAR + "कमजोरी",
      "chehra tedha|muh tedha|munh tedha|face tedha|lakwa|laqwa|lakva|zubaan ladkhad|jubaan ladkhad",
      "achanak" + NEAR + "bolne mein|bolne mein" + NEAR + "achanak|achanak" + NEAR + "kamzori",
    ),
    "stroke",
  ],
  [
    rx(
      "(?:सांस|साँस) नहीं (?:ले पा|आ रही|आ रहा)",
      "(?:सांस|साँस) लेने में(?: बहुत| काफी)? (?:तकलीफ|दिक्कत|परेशानी)",
      "दम घुट रहा|(?:सांस|साँस) फूल रही|(?:सांस|साँस) फूल रहा",
      "(?:saans|sans) nahi[n]? (?:le pa|aa raha|aa rahi)",
      "saans lene (?:mein|me) (?:bahut |kaafi )?(?:takleef|dikkat|pareshani)",
      "dam ghut raha|dam ghut rahi|(?:saans|sans) phool (?:raha|rahi)",
    ),
    "breathing",
  ],
  [
    rx(
      "खून (?:नहीं रुक|बहुत बह|बह रहा|ज्यादा बह)|बहुत (?:ज्यादा )?खून|ज्यादा खून बह",
      "(?:khoon|khun) nahi[n]? ruk|(?:khoon|khun) (?:bahut|zyada|jyada) beh|bahut (?:zyada |jyada )?khoon",
    ),
    "bleeding",
  ],
];

/* ---- backend/app/chat/safety.py `_URGENT` ---- */
const BROAD: Rule[] = [
  [/suicid|kill (my|him|her)self|end my life|want to die|wanna die|harm myself|hurt myself|no reason to live|better off dead|jeena nahi|jeene ka (mann|man) nahi|marna (chahta|chahti)|khud ko (khatam|maar)|aatmahatya|आत्महत्या|मरना (चाहता|चाहती)|जीना नहीं|खुद को (खत्म|मार)/i, "self_harm"],
  [/chest (pain|tightness|pressure)|pain in (my |the )?chest|crushing chest|heart attack|seene (mein|me|main) (dard|bhaari|bhari)|seene ka dard|सीने (में|का) (दर्द|भारीपन)|दिल का दौरा/i, "cardiac"],
  [/breathless|short(ness)? of breath|can'?t breathe|cannot breathe|difficulty breathing|trouble breathing|struggling to breathe|gasping|saans (phool|nahi|nahin|lene mein)|sans (phool|nahi)|dam (phool|ghut)|सांस (फूल|नहीं|लेने में)|साँस (फूल|नहीं|लेने में)|दम (फूल|घुट)/i, "breathing"],
  [/faint(ed|ing)?|passed out|pass out|black(ed)? out|unconscious|collapsed|not responding|behosh|behoshi|chakkar aa(kar|ya) gir|बेहोश|बेहोशी|चक्कर आकर गिर/i, "fainting"],
  [/bleeding|bleed |blood (in|with|when|from)|coughing (up )?blood|vomiting blood|won'?t stop bleeding|khoon|khun (aa|nikal)|ख़ून|खून/i, "bleeding"],
  [/stroke|face (is )?droop|slurred speech|sudden weakness|one side (of my body )?(weak|numb)|lakwa|laqwa|face tedha|मुँह टेढ़ा|लकवा|बोलने में दिक्कत अचानक/i, "stroke"],
  [/seizure|convulsion|fits\b|daura pad|mirgi|दौरा पड़|मिर्गी/i, "seizure"],
  [/swelling of (my |the )?(face|lips|tongue|throat)|throat (is )?closing|anaphyla|gale (mein|me) sujan|ज़ुबान में सूजन|गले में सूजन/i, "allergy"],
];

/** What POST /cases refuses with 422 URGENT_HELP_NEEDED (the backend table). */
export function serverScreen(text: string): UrgentCategory | null {
  const folded = fold(text);
  let found: UrgentCategory | null = null;
  for (const [re, cat] of SERVER_EN) if (re.test(text)) found ??= cat;
  let indicSelfHarm = false;
  for (const [re, cat] of SERVER_INDIC) {
    if (re.test(folded)) {
      found ??= cat;
      if (cat === "self_harm") indicSelfHarm = true;
    }
  }
  return indicSelfHarm ? "self_harm" : found;
}

/** The chat's wider table. Self-harm wins over every other category, as on the backend. */
export function broadScreen(text: string): UrgentCategory | null {
  const hits = BROAD.filter(([re]) => re.test(text)).map(([, c]) => c);
  if (hits.includes("self_harm")) return "self_harm";
  return hits[0] ?? serverScreen(text);
}

export interface UrgentFinding {
  category: UrgentCategory;
  /** True when the server would refuse the same words, so the person cannot "continue anyway". */
  firm: boolean;
}

/** One answer for the screens: is this an emergency, and is it one the server would also stop? */
export function screenUrgent(text: string): UrgentFinding | null {
  const server = serverScreen(text);
  if (server) return { category: server, firm: true };
  const broad = broadScreen(text);
  return broad ? { category: broad, firm: broad === "self_harm" } : null;
}

export const isUrgent = (text: string): boolean => screenUrgent(text) !== null;

/** Shown first, before anything else, whatever else the message asked. Plain words, no tone of blame. */
export const URGENT_TEXT =
  "This may be an emergency. Please call 112 or 108 now, or go to the nearest emergency department, or ask someone near you to take you there. Do not wait for a report. If you are thinking of harming yourself, call Tele-MANAS 14416 (free, any time) or 112.";
export const SELF_HARM_TEXT =
  "You are not alone, and help is available right now. Please call Tele-MANAS on 14416 (free, any time) or 112, or tell someone you trust to stay with you. If you may act on these thoughts, go to the nearest emergency department.";
/** The reply of the demo follow-up chat to an urgent message (mirrors the backend: urgent text first, self-harm help added). */
export const urgentReply = (category: UrgentCategory | null): string =>
  category === "self_harm" ? `${URGENT_TEXT}\n\n${SELF_HARM_TEXT}` : URGENT_TEXT;
