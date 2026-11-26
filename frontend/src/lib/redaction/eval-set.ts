// SPIKE: a small, FICTIONAL evaluation set. Every name, number, address and hospital below is invented; any match with
// a real person or number is accidental. Documents are written by the spike author to look like Indian lab reports,
// prescriptions and discharge notes. The set is tiny and written by the same person who wrote the rules, so it says
// what the rules do on these texts and nothing about real records.
//
// Markup (stripped before redaction):
//   {{N:text}} patient name   {{R:text}} relative name   {{D:text}} doctor name   {{P:text}} phone   {{E:text}} email
//   {{I:text}} government id  {{M:text}} record id       {{B:text}} date of birth  {{A:text}} address  {{X:text}} PIN
//   <<text>>   clinical content that must survive redaction (dates of visit, age, lab values, doses)

export const EVAL_DOCS: readonly string[] = [
  // 1. English lab report, labelled fields
  `City Diagnostics (sample)
Patient Name: {{N:Ramesh Kumar Sharma}}   Age/Sex: <<54 Y / M>>
UHID: {{M:UH-2026-004411}}   Lab No: {{M:LB/88213}}
Mobile: {{P:98765 43210}}
Ref by: {{D:Dr. Anil Verma}}, MD
Collected: <<03/11/2026>>
HbA1c <<7.9 %>>   Fasting glucose <<142 mg/dL>>   Platelets <<2,50,000 /uL>>`,

  // 2. English prescription
  `Dr. {{D:Meera Iyer}} MBBS
Date: <<12/10/2026>>
Pt Name: {{N:Sunita Devi Rao}}  Age: <<38 yrs>>
Contact: {{P:+91 90000 11122}}
Rx: <<Tab Metformin 500 mg BD>>, <<Tab Telmisartan 40 mg OD>>
Review after <<2 weeks>>`,

  // 3. Hindi lab report
  `नाम: {{N:सुरेश चंद्र गुप्ता}}  आयु: <<62 वर्ष>>
मोबाइल: {{P:९८७६५४३२१०}}
पता: {{A:12, गांधी नगर, भोपाल}}
पंजीकरण संख्या: {{M:पंजी/२०२६/५५१}}
हीमोग्लोबिन <<१०.२ g/dL>>   दिनांक <<०५/११/२०२६>>`,

  // 4. Hindi prescription with titles
  `{{D:डॉ. अनिल शर्मा}}
रोगी का नाम: {{N:कमला देवी}}   उम्र: <<45 वर्ष>>
पति का नाम: {{R:मोहन लाल}}
<<टैबलेट पैरासिटामोल 500 mg>> दिन में तीन बार`,

  // 5. Discharge summary, English, with address and PIN
  `Discharge Summary
Name: {{N:Anita Joshi}}
Father's Name: {{R:Mahesh Joshi}}
Address: {{A:Flat 4B, Lotus Apartments, MG Road, Pune - 411001}}
Aadhaar: {{I:4521 8890 1234}}
Admitted <<01/11/2026>>, discharged <<04/11/2026>>. Haemoglobin <<9.1 g/dL>>.
{{N:Anita Joshi}} was advised rest. Mrs. {{N:Anita Joshi}} tolerated the procedure well.`,

  // 6. Email and ABHA
  `Patient: {{N:Farhan Qureshi}}
Email: {{E:farhan.q@example.test}}
ABHA No: {{I:91-1234-5678-9012}}
PAN: {{I:ABCDE1234F}}
BP <<138/88 mmHg>> on <<20/09/2026>>, age <<41>>`,

  // 7. DOB and PIN
  `Name: {{N:Priya Nair}}
DOB: {{B:14/03/1988}}   Age: <<38>>
PIN: {{X:682001}}
Creatinine <<0.9 mg/dL>>`,

  // 8. Titles in running text
  `Shri {{N:Prakash Chandra Tiwari}} visited the clinic on <<15/08/2026>>. His BP was <<150/95>>.
Referred to {{D:Dr. Kavita Menon}}.`,

  // 9. Hindi titles in running text
  `श्रीमती {{N:सीता वर्मा}} को <<10/09/2026>> को देखा गया। शुगर <<180 mg/dL>>।`,

  // 10. Landline and mobile, record id variants
  `Phone: {{P:0755-2345678}}
Mob: {{P:9123456780}}
MRN: {{M:MRN778899}}
IP No: {{M:IP/2026/0031}}
TSH <<6.2 mIU/L>>`,

  // 11. Report with a drug name field that must not be treated as a person
  `Drug name: <<Atorvastatin 20 mg>>
Test name: <<Lipid profile>>
Patient Name: {{N:Deepak Yadav}}   Collected <<22/10/2026>>
LDL <<162 mg/dL>>`,

  // 12. Tabular layout
  `Name    {{N:Rekha Pillai}}    Age <<29>>
Name: {{N:Rekha Pillai}}
Total cholesterol <<201 mg/dL>>`,

  // 13. Uppercase names (common in lab printouts)
  `PATIENT NAME : {{N:MOHD IRFAN ANSARI}}
AGE : <<33 YRS>>   SEX : MALE
PHONE : {{P:+91-98989-12121}}
ALT <<56 U/L>>`,

  // 14. Relative as informant, Hindi
  `पिता का नाम: {{R:रामप्रसाद यादव}}
नाम: {{N:अंकित यादव}}   आयु: <<8 वर्ष>>
वज़न <<22 kg>>`,

  // 15. S/o w/o forms
  `Patient: {{N:Vikram Singh Rathore}}  S/o {{R:Bhanwar Singh}}
Mobile No.: {{P:70000 55555}}
Pulse <<88/min>>`,

  // 16. Address with PIN on one line
  `Residence: {{A:H.No 221, Sector 9, Rohini, Delhi - 110085}}
Name: {{N:Neha Kapoor}}
Hb <<11.4 g/dL>>`,

  // 17. HARD: name with no label or title in free text (expected miss)
  `The patient, {{N:Imran}}, reported chest tightness on <<02/11/2026>> and was given <<aspirin 75 mg>>.`,

  // 18. HARD: OCR-damaged label (expected miss)
  `Narne: {{N:Gopal Krishna Das}}
Age: <<47>>
Glucose <<110 mg/dL>>`,

  // 19. HARD: Hindi name with no label (expected miss)
  `{{N:रवि}} को बुखार है, तापमान <<101 F>>।`,

  // 20. Clinical text with no identifiers: everything must stay
  `Dr. note: <<Platelets 1,50,000>>, <<ESR 22 mm/hr>>, <<BP 120/80>>, dated <<08/11/2026>>, age <<60>>.
Continue <<Tab Amlodipine 5 mg OD>>.`,
];

export type GoldKind = "N" | "R" | "D" | "P" | "E" | "I" | "M" | "B" | "A" | "X";

export interface Gold {
  kind: GoldKind;
  start: number;
  end: number;
  text: string;
}

export interface ParsedDoc {
  text: string;
  gold: Gold[];
  keep: { text: string; start: number }[];
}

/** Strip the markup, recording where each gold identifier and each must-keep string sits in the plain text. */
export function parseDoc(annotated: string): ParsedDoc {
  const gold: Gold[] = [];
  const keep: { text: string; start: number }[] = [];
  let out = "";
  const re = /\{\{([NRDPEIMBAX]):([^}]*)\}\}|<<([^>]*)>>/g;
  let cursor = 0;
  for (const m of annotated.matchAll(re)) {
    out += annotated.slice(cursor, m.index);
    cursor = m.index + m[0].length;
    if (m[1]) {
      gold.push({ kind: m[1] as GoldKind, start: out.length, end: out.length + m[2].length, text: m[2] });
      out += m[2];
    } else {
      keep.push({ text: m[3], start: out.length });
      out += m[3];
    }
  }
  out += annotated.slice(cursor);
  return { text: out, gold, keep };
}
