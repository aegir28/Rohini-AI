import { describe, expect, it } from "vitest";
import { redact, restore } from "@/lib/redaction/redact";
import { evaluate } from "@/lib/redaction/evaluate";
import { EVAL_DOCS, parseDoc } from "@/lib/redaction/eval-set";

// Spike tests. All text is fictional. These pin behaviour of the rules; they are not accuracy evidence.

describe("redact: English", () => {
  it("removes a labelled patient name and keeps age and lab values", () => {
    const r = redact("Patient Name: Ramesh Kumar Sharma   Age/Sex: 54 Y / M\nHbA1c 7.9 %");
    expect(r.text).toContain("[NAME_1]");
    expect(r.text).not.toContain("Ramesh");
    expect(r.text).toContain("54 Y / M");
    expect(r.text).toContain("HbA1c 7.9 %");
  });

  it("does not treat 'Drug name' or 'Test name' as a person", () => {
    const r = redact("Drug name: Atorvastatin 20 mg\nTest name: Lipid profile");
    expect(r.text).toBe("Drug name: Atorvastatin 20 mg\nTest name: Lipid profile");
  });

  it("removes Indian mobile formats", () => {
    for (const p of ["9876543210", "98765 43210", "+91 98765 43210", "+91-98765-43210", "098765 43210", "919876543210"]) {
      expect(redact(`Mobile: ${p}`).text, p).toBe("Mobile: [PHONE_1]");
    }
  });

  it("removes 12-digit ids, 14-digit ABHA, PAN, email", () => {
    expect(redact("Aadhaar 4521 8890 1234.").text).toContain("[ID_1]");
    expect(redact("ABHA 91-1234-5678-9012").text).toContain("[ID_1]");
    expect(redact("PAN ABCDE1234F here").text).toBe("PAN [ID_1] here");
    expect(redact("mail a.b@example.test now").text).toBe("mail [EMAIL_1] now");
  });

  it("removes record numbers only when labelled and containing a digit", () => {
    expect(redact("MRN: 778899 and UHID-UH2026/44").text).toBe("MRN: [RECORD_ID_1] and UHID-[RECORD_ID_2]");
    expect(redact("Patient: stable").text).toBe("Patient: [NAME_1]"); // known false positive, see report
  });

  it("removes PIN codes only when labelled or after a place name", () => {
    expect(redact("PIN: 462001").text).toBe("PIN: [PIN_1]");
    expect(redact("Bhopal - 462 001").text).toBe("Bhopal - [PIN_1]");
    expect(redact("Platelets 150000 /uL").text).toBe("Platelets 150000 /uL");
  });

  it("keeps dates of visit, removes labelled date of birth", () => {
    const r = redact("DOB: 14/03/1988  Visit: 03/11/2026");
    expect(r.text).toBe("DOB: [DOB_1]  Visit: 03/11/2026");
  });

  it("removes a name wherever it recurs once found", () => {
    const r = redact("Name: Anita Joshi\nAnita Joshi was advised rest. Joshi agreed.");
    expect(r.text).not.toMatch(/Joshi|Anita/);
  });

  it("uses the same token for the same value and restores for the user's own view", () => {
    const original = "Name: Neha Kapoor\nMobile: 9123456780\nNeha Kapoor, Hb 11.4 g/dL";
    const r = redact(original);
    expect(r.text.match(/\[NAME_1\]/g)?.length).toBe(2);
    expect(restore(r.text, r.map)).toBe(original);
  });

  it("can keep doctor names", () => {
    expect(redact("Ref by Dr. Anil Verma, MD", { doctorNames: "keep" }).text).toBe("Ref by Dr. Anil Verma, MD");
    expect(redact("Ref by Dr. Anil Verma, MD").text).toBe("Ref by [DOCTOR_1], MD");
  });

  it("removes known identifiers from a profile (family profile case)", () => {
    const r = redact("Imran reported chest tightness.", { knownIdentifiers: ["Imran"] });
    expect(r.text).toBe("[NAME_1] reported chest tightness.");
  });

  it("leaves text with no identifiers untouched", () => {
    const t = "Platelets 1,50,000, ESR 22 mm/hr, BP 120/80, dated 08/11/2026, age 60.";
    expect(redact(t).text).toBe(t);
  });
});

describe("redact: Hindi (Devanagari)", () => {
  it("removes labelled names, Devanagari-digit phones and addresses", () => {
    const r = redact("नाम: सुरेश चंद्र गुप्ता  आयु: ६२ वर्ष\nमोबाइल: ९८७६५४३२१०\nपता: १२, गांधी नगर, भोपाल");
    expect(r.text).toBe("नाम: [NAME_1]  आयु: ६२ वर्ष\nमोबाइल: [PHONE_1]\nपता: [ADDRESS_1]");
  });

  it("removes titled names, doctor names and relative names", () => {
    expect(redact("श्रीमती सीता वर्मा को देखा गया").text).toBe("[NAME_1] को देखा गया");
    expect(redact("डॉ. अनिल शर्मा").text).toBe("[DOCTOR_1]");
    expect(redact("पति का नाम: मोहन लाल").text).toBe("पति का नाम: [RELATIVE_1]");
  });
});

describe("known limits (these LEAK on purpose: they document why 'names removed' cannot be promised)", () => {
  it("misses an unlabelled name in free text", () => {
    expect(redact("The patient Imran reported chest tightness.").text).toContain("Imran");
  });
  it("misses a label damaged by OCR", () => {
    expect(redact("Narne: Gopal Krishna Das").text).toContain("Gopal");
  });
  it("misses an unlabelled Hindi name", () => {
    expect(redact("रवि को बुखार है").text).toContain("रवि");
  });
});

describe("fictional evaluation set (n documents, n identifiers: see EVAL_DOCS)", () => {
  it("parses every document", () => {
    expect(EVAL_DOCS.length).toBe(20);
    for (const d of EVAL_DOCS) expect(parseDoc(d).text).not.toMatch(/\{\{|\}\}|<<|>>/);
  });

  it("scores as recorded in the spike report", () => {
    const r = evaluate();
    // Regression pins for THIS tiny author-written set. Not an accuracy claim.
    expect(r.documents).toBe(20);
    expect(r.goldIdentifiers).toBe(50);
    expect(r.found).toBe(47);
    expect(r.redactions).toBe(47);
    expect(r.truePositives).toBe(47);
    expect(r.keepSurvived).toBe(r.keepStrings);
    expect(r.leaked.map((l) => l.doc)).toEqual([17, 18, 19]);
  });
});
