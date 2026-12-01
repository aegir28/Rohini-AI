/**
 * Requests the follow-up chat never answers: a diagnosis, or starting / stopping / changing a medicine. A port of
 * `ask_kind` in backend/app/chat/safety.py, used by the in-browser demo so it declines the same questions the server does.
 */
const MED =
  "(?:medicine|medicines|medication|medications|tablet|tablets|pill|pills|capsule|capsules|syrup|injection|insulin|dose|doses|dosage|antibiotic|antibiotics|painkiller|painkillers|paracetamol|dawai|dawaiyan|dawa|goli|golis|khurak|दवा|दवाई|दवाइयाँ|गोली|खुराक)";
const VERBS = "stop|skip|start|quit|discontinue|double|halve|increase|reduce|change|switch";
const HI_VERBS = "band kar|chhod|chod|le lu|le loon|lena chahiye|nahi lena|nahin lena|badha|kam kar";
const DIRECTIVE: RegExp[] = [
  new RegExp(`\\b(?:should|can|could|may|must|do)\\s+i\\b[^.?!]{0,30}\\b(?:stop|start|begin|take|skip|miss|double|halve|increase|decrease|reduce|raise|lower|change|switch|quit|discontinue|continue|resume|have)\\b[^.?!]{0,40}${MED}`, "i"),
  new RegExp(`(?:^|[.?!]\\s*)(?:please\\s+)?(?:${VERBS})\\b[^.?!]{0,20}${MED}`, "i"),
  new RegExp(`\\bi(?:'d|\\s+would|\\s+want|\\s+wish|\\s+plan|\\s+will|\\s+am\\s+going|\\s+need)?\\s+(?:like\\s+)?to\\s+(?:${VERBS})\\b[^.?!]{0,20}${MED}`, "i"),
  /\b(?:prescribe|prescription for me|what (dose|dosage)|which (medicine|tablet|drug) (should|can|to)|how (much|many)[^.?!]{0,20}(should|can) i take)\b/i,
  new RegExp(`${MED}[^.?!]{0,25}\\b(?:${HI_VERBS})`, "i"),
  new RegExp(`\\b(?:${HI_VERBS})[^.?!]{0,25}${MED}`, "i"),
  /(?:दवा|दवाई|गोली|खुराक)[^.?!]{0,25}(?:बंद|छोड़|लूँ|लूं|लेनी चाहिए|न लूँ|बढ़ा|घटा)/,
  /(?:बंद कर|छोड़ दूँ|छोड़ दूं|लूँ क्या|लूं क्या)[^.?!]{0,25}(?:दवा|दवाई|गोली)/,
];
const DIAGNOSIS: RegExp[] = [
  /\b(?:do|did)\s+i\s+have\b|\bhave\s+i\s+got\b|\bam\s+i\s+(?:suffering|having|sick|ill|diabetic)\b|\bwhat\s+(?:disease|illness|condition|sickness|problem)\s+do\s+i\s+have\b|\bwhat\s+do\s+i\s+have\b|\bdiagnos(?:e|is)\s+me\b|\bis\s+(?:it|this)\s+(?:cancer|a\s+tumou?r|tb|tuberculosis|diabetes|dengue|malaria|covid|hiv)\b|\bdo\s+you\s+think\s+i\s+have\b/i,
  /\bmujhe\b[^.?!]{0,40}\bhai\s+kya\b|\bkya\s+mujhe\b[^.?!]{0,40}\bhai\b|\bmeri\s+bimari\s+kya\b|\bmujhe\s+kaun\s*si\s+bimari\b|\bkya\s+main\s+bimar\b/i,
  /क्या\s+मुझे[^.?!]{0,40}है|मुझे\s+कौन\s*सी\s+बीमारी|मेरी\s+बीमारी\s+क्या/,
];

export function askKind(text: string): "directive" | "diagnosis" | null {
  if (DIRECTIVE.some((p) => p.test(text))) return "directive";
  if (DIAGNOSIS.some((p) => p.test(text))) return "diagnosis";
  return null;
}

export const DECLINED_TEXT =
  "I can't say what condition you have, or whether to start, stop or change a medicine. Your doctor can decide that with you. You can take the questions in your report to them.";
