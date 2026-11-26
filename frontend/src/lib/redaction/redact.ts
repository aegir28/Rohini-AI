// SPIKE (not a product feature, imported nowhere, no UI): rule-based removal of direct identifiers from TEXT that is
// already extracted (a PDF text layer, or the output of an on-device OCR step that does not exist yet). English and
// Hindi (Devanagari). See company/engineering/on-device-redaction-spike.md for scope, limits and what may be claimed.
//
// It is best-effort pattern matching. It cannot find a name that has no label or title around it, it does nothing for
// pixels, and it must never be described as anonymising anything. Dates of visits, ages, lab values, doses and units
// are clinical content and are deliberately left alone.

export type Category =
  | "patient_name"
  | "relative_name"
  | "doctor_name"
  | "phone"
  | "email"
  | "url"
  | "gov_id"
  | "record_id"
  | "dob"
  | "address"
  | "pin";

export interface Entity {
  token: string; // e.g. "[PHONE_1]"
  category: Category;
  original: string;
  start: number; // offsets into the ORIGINAL text
  end: number;
}

export interface RedactionResult {
  text: string;
  entities: Entity[];
  counts: Partial<Record<Category, number>>;
  /** token -> original. Stays on the phone: it is the only way to show the user their own record again. */
  map: Record<string, string>;
}

export interface RedactOptions {
  /** "redact" (default): treat doctors' names as identifying. "keep": leave them (they are not the patient). */
  doctorNames?: "redact" | "keep";
  /** Exact strings already known to be identity (the profile's own name, phone). Matched everywhere. */
  knownIdentifiers?: readonly string[];
}

const TOKEN_LABEL: Record<Category, string> = {
  patient_name: "NAME",
  relative_name: "RELATIVE",
  doctor_name: "DOCTOR",
  phone: "PHONE",
  email: "EMAIL",
  url: "URL",
  gov_id: "ID",
  record_id: "RECORD_ID",
  dob: "DOB",
  address: "ADDRESS",
  pin: "PIN",
};

// Lower number wins an overlap.
const RANK: Record<Category, number> = {
  address: 0,
  email: 1,
  url: 2,
  gov_id: 4,
  phone: 3,
  record_id: 5,
  dob: 6,
  pin: 7,
  patient_name: 8,
  relative_name: 8,
  doctor_name: 8,
};

interface Span {
  start: number;
  end: number;
  category: Category;
}

const L = String.raw`\p{L}\p{M}\p{N}`;
const NB = `(?<![${L}])`; // not preceded by a letter, mark or digit (\b does not work for Devanagari)
const NA = `(?![${L}])`;

/** Devanagari digits to ASCII, one for one, so offsets stay valid. */
function normaliseDigits(s: string): string {
  return s.replace(/[०-९]/g, (c) => String(c.charCodeAt(0) - 0x0966));
}

// ---------- fixed-shape identifiers ----------
const EMAIL = new RegExp(String.raw`[\w.+-]+@[\w-]+(?:\.[\w-]+)*`, "gu");
const URL_RE = /\bhttps?:\/\/[^\s<>"']+|\bwww\.[^\s<>"']+/gi;
const ABHA14 = new RegExp(`${NB}\\d{2}-?\\d{4}-?\\d{4}-?\\d{4}(?![${L}])`, "gu");
const ID16 = new RegExp(`${NB}\\d{4}[ -]\\d{4}[ -]\\d{4}[ -]\\d{4}(?![${L}])`, "gu");
const ID12 = new RegExp(`${NB}\\d{4}[ -]?\\d{4}[ -]?\\d{4}(?![${L}])`, "gu");
const PAN = new RegExp(`${NB}[A-Z]{5}\\d{4}[A-Z]${NA}`, "gu");
const EPIC = new RegExp(`${NB}[A-Z]{3}\\d{7}${NA}`, "gu");
const MOBILE = new RegExp(
  `${NB}(?:(?:\\+|00)?91[ -]?|0)?(?:[6-9]\\d{4}[ -]?\\d{5}|[6-9]\\d{2}[ -]\\d{3}[ -]\\d{4})(?![${L}])`,
  "gu",
);
const LANDLINE = new RegExp(`${NB}0\\d{2,4}[ -]\\d{6,8}(?![${L}])`, "gu");
const PHONE_LABELLED = new RegExp(
  `${NB}(?:phone|ph|mobile|mob|contact|tel|whatsapp|cell|फोन|मोबाइल|संपर्क)\\.?(?:\\s*(?:no|number|नंबर|नं)\\.?)?\\s*[:\\-]\\s*(\\+?[\\d][\\d ()-]{5,18}\\d)`,
  "giu",
);
const RECORD_LABELLED = new RegExp(
  `${NB}(?:MRN|UHID|UMR|CR|IP|OP|IPD|OPD|Reg(?:istration)?|Patient|Pt|Case|Sample|Lab|Accession|Bill|Receipt|Barcode|Aadhaar|Aadhar|ABHA|PAN|` +
    `आधार|पंजीकरण|पंजीयन|रजिस्ट्रेशन)` +
    `(?:\\s*(?:No|Number|ID|Id|Num|#|संख्या|नंबर|नं|क्र|क्रमांक)\\.?)?\\s*[:#\\-]\\s*([A-Za-z0-9\u0900-\u097F][A-Za-z0-9\u0900-\u097F/\\-_.]{2,})`,
  "giu",
);
const PIN_LABELLED = new RegExp(
  `${NB}(?:pin\\s*code|pincode|pin|postal\\s*code|zip|पिन(?:\\s*कोड)?)\\s*[:\\-]?\\s*([1-9]\\d{2} ?\\d{3})(?!\\d)`,
  "giu",
);
const PIN_AFTER_PLACE = new RegExp(`[\\p{L}\\p{M}]\\s*[-,]\\s*([1-9]\\d{2} ?\\d{3})(?!\\d)`, "gu");
const DATE_BODY = String.raw`(?:\d{1,2}[/.\-]\d{1,2}[/.\-]\d{2,4}|\d{4}-\d{2}-\d{2}|\d{1,2}\s+[A-Za-z]{3,9}\.?,?\s+\d{4}|[A-Za-z]{3,9}\.?\s+\d{1,2},?\s+\d{4})`;
const DATE_ONLY = /^\d{1,2}[/.\-]\d{1,2}[/.\-]\d{2,4}$/; // a visit date after a label like "Visit:" is clinical, not a record id
const DOB = new RegExp(
  `${NB}(?:D\\.?O\\.?B\\.?|date\\s+of\\s+birth|born\\s+on|जन्म\\s*(?:तिथि|दिनांक)|जन्मतिथि)\\s*[:\\-]?\\s*(${DATE_BODY})`,
  "giu",
);
const ADDRESS = new RegExp(
  `(?:^|[\\s|;,])(?:address|addr|residence|r/o|resident\\s+of|पता)\\s*[:\\-]\\s*([^\\n|]{4,})`,
  "giu",
);

// ---------- names ----------
const REL = ["father", "husband", "mother", "wife", "spouse", "guardian", "relative", "attendant", "informant"];
const LABEL_PATIENT = [
  String.raw`patient(?:'s|’s)?\s+name`,
  String.raw`name\s+of\s+(?:the\s+)?patient`,
  String.raw`pt\.?\s*name`,
  String.raw`patient`,
  "रोगी का नाम",
  "मरीज़ का नाम",
  "मरीज का नाम",
  "मरीज़ का नाम",
  "पेशेंट",
];
const LABEL_BARE = [String.raw`name`, "नाम"]; // only at the start of a line or cell: "Drug name:" must not match
const LABEL_REL = [
  `(?:${REL.join("|")})(?:'s|’s)?\\s*(?:name)?`,
  String.raw`[sdwc]/o`,
  "(?:पिता|पति|माता|पत्नी|अभिभावक)(?: का नाम)?",
];
const SEP = String.raw`\s*[:\-–.]\s*`;
const RE_LABEL_PATIENT = new RegExp(`${NB}(?:${LABEL_PATIENT.join("|")})${SEP}`, "giu");
const RE_LABEL_BARE = new RegExp(`(?:^|[|;,\\t]|\\s{2,})[ \\t]*(?:${LABEL_BARE.join("|")})${SEP}`, "gimu");
const RE_LABEL_REL = new RegExp(`${NB}(?:${LABEL_REL.join("|")})${SEP}`, "giu");

const RE_SON_OF = new RegExp(`${NB}[sdwc]/o\\.?[ \\t]+`, "giu"); // "S/o Bhanwar Singh" (no colon)

const TITLE_PERSON = [
  "Mr", "Mrs", "Ms", "Miss", "Mstr", "Master", "Shri", "Sri", "Smt", "Sh", "Kumari", "Baby", "Late",
  "श्री", "श्रीमती", "श्रीमान", "सुश्री", "कुमारी", "मास्टर",
];
const TITLE_DOCTOR = ["Dr", "डॉ", "डॉक्टर"];
const RE_TITLE_PERSON = new RegExp(`${NB}(?:${TITLE_PERSON.join("|")})\\.?[ \\t]+`, "gu");
const RE_TITLE_DOCTOR = new RegExp(`${NB}(?:${TITLE_DOCTOR.join("|")})\\.?[ \\t]*`, "gu");

const TITLE_SET = new Set([...TITLE_PERSON, ...TITLE_DOCTOR].map((t) => t.toLowerCase()));
// A name stops where one of these starts (next field, a degree, a gender word).
const STOP = new Set([
  "age", "sex", "gender", "dob", "date", "phone", "mobile", "mob", "ph", "uhid", "mrn", "id", "no", "ref", "referred",
  "address", "dept", "department", "years", "year", "yrs", "yr", "male", "female", "md", "ms", "mbbs", "dnb", "dm", "mch",
  "bds", "frcs", "and", "with", "has", "is", "was", "reports", "complains", "presented", "visit", "hospital", "clinic",
  "आयु", "उम्र", "लिंग", "दिनांक", "तारीख", "फोन", "मोबाइल", "पता", "पुरुष", "महिला", "वर्ष", "साल",
  "अस्पताल", "क्लिनिक", "को", "ने", "का", "की", "के", "है", "और",
]);

const WORD = /^[\p{L}\p{M}][\p{L}\p{M}.'’-]*$/u;
const CAPITALISED = /^(?:[A-Z][a-z.'’-]*|[A-Z]{2,}\.?|[ऀ-ॿ][\p{L}\p{M}.]*)$/u;

/** Read up to `max` name words starting at `from`. Returns the end offset, or -1 if there is no name. */
function scanName(text: string, from: number, requireCapital: boolean, max = 4): number {
  let pos = from;
  let end = -1;
  let count = 0;
  const re = /([ \t]*)([^\s,;:|()[\]{}<>\d]+)/uy;
  while (count < max) {
    re.lastIndex = pos;
    const m = re.exec(text);
    if (!m) break;
    if (count > 0 && m[1].length === 0) break;
    const word = m[2];
    const bare = word.replace(/\.$/, "").toLowerCase();
    if (!WORD.test(word) || STOP.has(bare)) break;
    if (requireCapital && !CAPITALISED.test(word)) break;
    count += 1;
    pos = m.index + m[0].length;
    end = pos;
    if (/[.]$/.test(word) && !TITLE_SET.has(bare) && word.length > 2) break; // a sentence ended
  }
  // a lone title is not a name
  if (end >= 0) {
    const got = text.slice(from, end).trim().replace(/\.$/, "").toLowerCase();
    if (TITLE_SET.has(got)) return -1;
  }
  return end;
}

function collectNames(text: string, spans: Span[], doctors: boolean): void {
  const labelled: [RegExp, Category][] = [
    [RE_LABEL_PATIENT, "patient_name"],
    [RE_LABEL_BARE, "patient_name"],
    [RE_LABEL_REL, "relative_name"],
  ];
  for (const [re, category] of labelled) {
    for (const m of text.matchAll(re)) {
      const start = m.index + m[0].length;
      const end = scanName(text, start, false);
      if (end > start) spans.push({ start, end, category });
    }
  }
  for (const m of text.matchAll(RE_TITLE_PERSON)) {
    const start = m.index; // the title is part of the span: "Mrs. Sunita Rao" goes as one
    const end = scanName(text, m.index + m[0].length, true, 3);
    if (end > 0) spans.push({ start, end, category: "patient_name" });
  }
  for (const m of text.matchAll(RE_SON_OF)) {
    const start = m.index + m[0].length;
    const end = scanName(text, start, true, 3);
    if (end > start) spans.push({ start, end, category: "relative_name" });
  }
  if (doctors) {
    for (const m of text.matchAll(RE_TITLE_DOCTOR)) {
      const end = scanName(text, m.index + m[0].length, true, 3);
      if (end > 0) spans.push({ start: m.index, end, category: "doctor_name" });
    }
  }
}

function pushGroup(spans: Span[], m: RegExpMatchArray, group: number, category: Category): void {
  const value = m[group];
  if (value === undefined || m.index === undefined) return;
  const offset = m[0].lastIndexOf(value);
  const start = m.index + offset;
  spans.push({ start, end: start + value.length, category });
}

function escapeRe(s: string): string {
  return s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

const PROPAGATE_SKIP = new Set([...TITLE_SET, "kumar", "devi"]); // too common to treat as one person's name

/** Names found once are removed everywhere they recur (full string, and single words of 4+ letters). */
function propagate(text: string, spans: Span[], known: readonly string[]): void {
  const needles = new Set<string>();
  const kinds = new Map<string, Category>();
  for (const s of spans) {
    if (s.category !== "patient_name" && s.category !== "relative_name" && s.category !== "doctor_name") continue;
    const value = text.slice(s.start, s.end).trim();
    const full = value.replace(/^(?:\S+\.)\s+/, "");
    needles.add(full);
    kinds.set(full.toLowerCase(), s.category);
    for (const part of value.split(/\s+/)) {
      const bare = part.replace(/[.,]$/, "");
      if ([...bare].length >= 4 && !PROPAGATE_SKIP.has(bare.toLowerCase()) && WORD.test(bare)) {
        needles.add(bare);
        if (!kinds.has(bare.toLowerCase())) kinds.set(bare.toLowerCase(), s.category);
      }
    }
  }
  for (const k of known) if (k.trim().length >= 3) needles.add(k.trim());
  for (const needle of needles) {
    if (!needle) continue;
    const re = new RegExp(`${NB}${escapeRe(needle)}${NA}`, "giu");
    for (const m of text.matchAll(re)) {
      spans.push({ start: m.index, end: m.index + m[0].length, category: kinds.get(needle.toLowerCase()) ?? "patient_name" });
    }
  }
}

/** Remove direct identifiers from extracted text. Pure and deterministic. */
export function redact(input: string, options: RedactOptions = {}): RedactionResult {
  const text = input;
  const n = normaliseDigits(text); // same length as `text`; patterns that read digits run on this
  const spans: Span[] = [];
  const add = (re: RegExp, category: Category, src: string = n) => {
    for (const m of src.matchAll(re)) spans.push({ start: m.index, end: m.index + m[0].length, category });
  };

  add(EMAIL, "email", text);
  add(URL_RE, "url", text);
  add(ABHA14, "gov_id");
  add(ID16, "gov_id");
  add(ID12, "gov_id");
  add(PAN, "gov_id", text);
  add(EPIC, "gov_id", text);
  add(MOBILE, "phone");
  add(LANDLINE, "phone");
  for (const m of n.matchAll(PHONE_LABELLED)) pushGroup(spans, m, 1, "phone");
  for (const m of n.matchAll(RECORD_LABELLED)) if (/\d/.test(m[1] ?? "") && !DATE_ONLY.test(m[1] ?? "")) pushGroup(spans, m, 1, "record_id");
  for (const m of n.matchAll(DOB)) pushGroup(spans, m, 1, "dob");
  for (const m of n.matchAll(PIN_LABELLED)) pushGroup(spans, m, 1, "pin");
  for (const m of n.matchAll(PIN_AFTER_PLACE)) pushGroup(spans, m, 1, "pin");
  for (const m of text.matchAll(ADDRESS)) pushGroup(spans, m, 1, "address");

  collectNames(text, spans, options.doctorNames !== "keep");
  propagate(text, spans, options.knownIdentifiers ?? []);

  // Resolve overlaps: category rank first, then the longer span.
  const ordered = [...spans].sort(
    (a, b) => RANK[a.category] - RANK[b.category] || b.end - b.start - (a.end - a.start) || a.start - b.start,
  );
  const kept: Span[] = [];
  for (const s of ordered) {
    if (s.end <= s.start) continue;
    if (kept.some((k) => s.start < k.end && k.start < s.end)) continue;
    kept.push(s);
  }
  kept.sort((a, b) => a.start - b.start);

  const tokens = new Map<string, string>(); // "category|value" -> token
  const perCategory: Partial<Record<Category, number>> = {};
  const counts: Partial<Record<Category, number>> = {};
  const entities: Entity[] = [];
  const map: Record<string, string> = {};
  let out = "";
  let cursor = 0;
  for (const s of kept) {
    const original = text.slice(s.start, s.end);
    const key = `${s.category}|${n.slice(s.start, s.end).replace(/\s+/g, " ").toLowerCase()}`;
    let token = tokens.get(key);
    if (!token) {
      const idx = (perCategory[s.category] ?? 0) + 1;
      perCategory[s.category] = idx;
      token = `[${TOKEN_LABEL[s.category]}_${idx}]`;
      tokens.set(key, token);
      map[token] = original;
    }
    counts[s.category] = (counts[s.category] ?? 0) + 1;
    entities.push({ token, category: s.category, original, start: s.start, end: s.end });
    out += text.slice(cursor, s.start) + token;
    cursor = s.end;
  }
  out += text.slice(cursor);
  return { text: out, entities, counts, map };
}

/** Put the user's own values back, for their own screen only. Never send the result off the phone. */
export function restore(redacted: string, map: Readonly<Record<string, string>>): string {
  return redacted.replace(/\[[A-Z_]+_\d+\]/g, (t) => map[t] ?? t);
}
