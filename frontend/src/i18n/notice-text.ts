import type { Lang } from "@/domain/case-report";

/**
 * Notices in the person's language. The server stores a notice's `type` and `params` (the clinic's name and the time as
 * an instant, never a patient name or anything about health) and sends an English `title` and `body`. The screens write
 * the sentence from here; the server's English text is only the fallback when the type is unknown or the params are
 * missing (an older notice). Hindi and Hinglish are drafts for a native-speaker read.
 */
type Entry = { en: string; hi: string; hinglish: string };
export type NoticeAudience = "patient" | "clinic";
export type NoticeParams = { clinic?: string; at?: string };

export const NOTICE_TEXT: Record<string, Entry> = {
  // ── to the patient
  "patient.confirmed.title": { en: "Appointment confirmed", hi: "अपॉइंटमेंट पक्का हुआ", hinglish: "Appointment confirm hua" },
  "patient.confirmed.body": { en: "{clinic} confirmed your request for {when}.", hi: "{clinic} ने {when} के लिए आपका अनुरोध पक्का किया।", hinglish: "{clinic} ne {when} ke liye aapka request confirm kiya." },
  "patient.declined.title": { en: "Request declined", hi: "अनुरोध मना किया गया", hinglish: "Request decline hui" },
  "patient.declined.body": { en: "{clinic} could not take your request for {when}. You can try another time or clinic.", hi: "{clinic} {when} के लिए आपका अनुरोध नहीं ले सका। आप दूसरा समय या क्लीनिक आज़मा सकते हैं।", hinglish: "{clinic} {when} ke liye aapka request nahin le saka. Aap doosra time ya clinic try kar sakte hain." },
  "patient.proposed_other_time.title": { en: "Another time suggested", hi: "दूसरा समय सुझाया गया", hinglish: "Doosra time suggest kiya gaya" },
  "patient.proposed_other_time.body": { en: "{clinic} suggested {when}. Please accept or decline.", hi: "{clinic} ने {when} सुझाया है। कृपया मंज़ूर करें या मना करें।", hinglish: "{clinic} ne {when} suggest kiya hai. Kripya accept ya decline karein." },
  "patient.cancelled_by_clinic.title": { en: "Appointment cancelled by the clinic", hi: "क्लीनिक ने अपॉइंटमेंट रद्द किया", hinglish: "Clinic ne appointment cancel kiya" },
  "patient.cancelled_by_clinic.body": { en: "{clinic} cancelled your appointment for {when}. You can book another time.", hi: "{clinic} ने {when} का आपका अपॉइंटमेंट रद्द किया। आप दूसरा समय बुक कर सकते हैं।", hinglish: "{clinic} ne {when} ka aapka appointment cancel kiya. Aap doosra time book kar sakte hain." },
  "patient.expired.title": { en: "Request expired", hi: "अनुरोध की समय-सीमा खत्म", hinglish: "Request ki time-seema khatam" },
  "patient.expired.body": { en: "No answer came in time for your request for {when}. You can try again.", hi: "{when} के आपके अनुरोध का समय पर जवाब नहीं आया। आप फिर कोशिश कर सकते हैं।", hinglish: "{when} ke aapke request ka time par jawab nahin aaya. Aap phir koshish kar sakte hain." },

  // ── to the clinic
  "clinic.new_request.title": { en: "New appointment request", hi: "नया अपॉइंटमेंट अनुरोध", hinglish: "Naya appointment request" },
  "clinic.new_request.body": { en: "A patient asked for {when}. Open it to confirm, decline or suggest another time.", hi: "एक मरीज़ ने {when} माँगा है। पक्का करने, मना करने या दूसरा समय सुझाने के लिए खोलें।", hinglish: "Ek patient ne {when} maanga hai. Confirm, decline ya doosra time suggest karne ke liye kholein." },
  "clinic.rescheduled.title": { en: "Appointment time changed", hi: "अपॉइंटमेंट का समय बदला", hinglish: "Appointment ka time badla" },
  "clinic.rescheduled.body": { en: "A patient asked to move their visit to {when}. Open it to confirm, decline or suggest another time.", hi: "एक मरीज़ ने अपनी मुलाक़ात {when} पर करने को कहा है। पक्का करने, मना करने या दूसरा समय सुझाने के लिए खोलें।", hinglish: "Ek patient ne apni mulaqaat {when} par karne ko kaha hai. Confirm, decline ya doosra time suggest karne ke liye kholein." },
  "clinic.proposal_accepted.title": { en: "Time accepted", hi: "समय मंज़ूर हुआ", hinglish: "Time manzoor hua" },
  "clinic.proposal_accepted.body": { en: "A patient accepted {when}.", hi: "एक मरीज़ ने {when} मंज़ूर किया।", hinglish: "Ek patient ne {when} accept kiya." },
  "clinic.proposal_declined.title": { en: "Time declined", hi: "समय नामंज़ूर हुआ", hinglish: "Time namanzoor hua" },
  "clinic.proposal_declined.body": { en: "A patient declined the suggested time {when}.", hi: "एक मरीज़ ने सुझाया गया समय {when} मना किया।", hinglish: "Ek patient ne suggest kiya gaya time {when} mana kiya." },
  "clinic.cancelled_by_patient.title": { en: "Appointment cancelled", hi: "अपॉइंटमेंट रद्द हुआ", hinglish: "Appointment cancel hua" },
  "clinic.cancelled_by_patient.body": { en: "A patient cancelled the visit on {when}.", hi: "एक मरीज़ ने {when} की मुलाक़ात रद्द की।", hinglish: "Ek patient ne {when} ki mulaqaat cancel ki." },
  "clinic.expired.title": { en: "Request expired", hi: "अनुरोध की समय-सीमा खत्म", hinglish: "Request ki time-seema khatam" },
  "clinic.expired.body": { en: "A request for {when} expired without an answer.", hi: "{when} का एक अनुरोध बिना जवाब के समाप्त हो गया।", hinglish: "{when} ka ek request bina jawab ke expire ho gaya." },
  "clinic.share_revoked.title": { en: "A patient stopped sharing their summary", hi: "एक मरीज़ ने अपना सारांश साझा करना रोक दिया", hinglish: "Ek patient ne apni summary share karna rok diya" },
};

export type NoticeLike = { type: string; title: string; body: string; params?: NoticeParams };

const fill = (s: string, vars: Record<string, string>) => s.replace(/\{(\w+)\}/g, (_m, k: string) => vars[k] ?? "");

/**
 * The notice's title and body in the person's language. The title is always from the catalogue when the type is known
 * (else the server's English title). The body is written from the type and params; when the params the sentence needs
 * are missing it falls back to the server's English body, which is never wrong, only English.
 */
export function renderNotice(n: NoticeLike, audience: NoticeAudience, lang: Lang, when: (iso: string, lang: Lang) => string): { title: string; body: string } {
  const title = NOTICE_TEXT[`${audience}.${n.type}.title`];
  const body = NOTICE_TEXT[`${audience}.${n.type}.body`];
  const outTitle = title ? title[lang] : n.title;
  if (!body) return { title: outTitle, body: n.body };
  const needsClinic = body.en.includes("{clinic}");
  const ready = Boolean(n.params?.at) && (!needsClinic || Boolean(n.params?.clinic));
  if (!ready) return { title: outTitle, body: n.body };
  return { title: outTitle, body: fill(body[lang], { clinic: n.params?.clinic ?? "", when: when(n.params?.at as string, lang) }) };
}
