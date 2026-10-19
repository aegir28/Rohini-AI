import type {
  CaseV1,
  Claim,
  CrossReviewData,
  EvidenceData,
  Fact,
  PatientReport,
  PerspectivesData,
  ReportItem,
  ReportSection,
  SpecialistId,
  SynthesisItem,
  Trace,
  TraceNode,
} from "@/domain/types";
import { SCHEMA_VERSIONS } from "@/domain/schemas";
import { t } from "@/i18n";
import { imageTypeLabel } from "@/lib/image-evidence";
import { specialistNames } from "./scenarios";
import type { ScenarioData, ScenarioImage } from "./scenarios/types";

/**
 * Derived-data builders. In the real system the backend computes these and
 * stores them; here we derive them from the scenario so there is exactly one
 * source of truth per case.
 */

const MAX_DEPTH = 5;

function formatFactText(f: Fact): string {
  return f.value ? `${f.label}: ${f.value}` : f.label;
}

export function buildTrace(sc: ScenarioData, itemId: string): Trace | null {
  const node = resolve(sc, itemId, 0, new Set());
  return node ? { schema_version: SCHEMA_VERSIONS.trace, itemId, root: node } : null;
}

function resolve(sc: ScenarioData, id: string, depth: number, seen: Set<string>): TraceNode | null {
  if (depth > MAX_DEPTH || seen.has(id)) return null;
  const nextSeen = new Set(seen).add(id);
  const kids = (ids: string[]) =>
    ids.map((x) => resolve(sc, x, depth + 1, nextSeen)).filter((n): n is TraceNode => n !== null);

  // Synthesis item (also the report sentence ID)
  const syn = sc.synthesis.items.find((i) => i.id === id);
  if (syn) {
    return { id, level: "synthesis", text: syn.text, kind: syn.kind, flag: syn.flag, label: "AI review summary item", children: kids(syn.derivedFrom) };
  }

  // Facts (including facts from a second-opinion document)
  const fact = [...sc.facts, ...sc.secondOpinionFacts].find((f) => f.id === id);
  if (fact) {
    return { id, level: "fact", text: formatFactText(fact), kind: "patient_fact", label: "Fact from your records", source: fact.source, children: [] };
  }

  // Timeline events and gaps
  const ev = sc.timeline.events.find((e) => e.id === id);
  if (ev) {
    return { id, level: "timeline", text: `${ev.title}. ${ev.detail}`, kind: "patient_fact", flag: ev.conflict ? "disagreement" : undefined, label: "Timeline event", children: kids([ev.factId]) };
  }
  const gap = sc.timeline.gaps.find((g) => g.id === id);
  if (gap) {
    return { id, level: "timeline", text: gap.text, kind: "interpretation", flag: "missing", label: "Timeline check", children: kids([gap.afterEventId]) };
  }

  // Specialist reports and their parts
  const report = sc.specialists.find((r) => r.id === id);
  if (report) {
    return { id, level: "specialist", text: `${report.name} perspective (v${report.version}). ${report.confidence.reason}`, kind: "interpretation", flag: report.status !== "complete" ? "uncertain" : undefined, label: report.name, children: [] };
  }
  for (const r of sc.specialists) {
    const finding = [...r.findings, ...r.considerations].find((f) => f.id === id);
    if (finding) {
      return {
        id, level: "specialist", text: finding.statement, kind: finding.kind, label: `${r.name} perspective`,
        children: [...kids(finding.factRefs), ...kids(finding.sourceIds ?? [])],
      };
    }
    const unc = r.uncertainties.find((u) => u.id === id);
    if (unc) return { id, level: "specialist", text: unc.text, kind: "interpretation", flag: "uncertain", label: `${r.name} perspective`, children: [] };
    const miss = r.missing_info.find((m) => m.id === id);
    if (miss) return { id, level: "specialist", text: `${miss.item}. ${miss.whyItMatters}`, kind: "interpretation", flag: "missing", label: `${r.name} perspective`, children: [] };
    const con = r.contradictions.find((c) => c.id === id);
    if (con) return { id, level: "specialist", text: con.description, kind: "interpretation", flag: "disagreement", label: `${r.name} perspective`, children: kids(con.between) };
  }

  // Cross-review rows
  const row = sc.matrix.find((m) => m.id === id);
  if (row) {
    return { id, level: "matrix", text: `${row.topic}. ${row.summary}`, kind: "interpretation", flag: row.relationship === "disagreement" ? "disagreement" : row.relationship === "missing_info" ? "missing" : undefined, label: "Cross-review", children: kids(row.itemIds) };
  }

  // Verified claims
  const claim = sc.claims.find((c) => c.id === id);
  if (claim) {
    return { id, level: "verification", text: claim.text, kind: claim.kind, status: claim.status, label: claim.removed ? "Claim removed before the report" : "Claim check", children: [...kids(claim.patientFactIds), ...kids(claim.externalSourceIds)] };
  }

  // External evidence sources
  const source = sc.sources.find((s) => s.id === id);
  if (source) {
    return { id, level: "evidence_source", text: source.title, kind: "external_evidence", label: "Reference evidence", externalSource: source, children: [] };
  }

  // Questions and comparison rows
  const q = sc.questions.find((x) => x.id === id);
  if (q) return { id, level: "question", text: q.text, kind: "interpretation", label: "Question", children: kids(q.linkedItemIds) };
  // Items made from an uploaded photo or scan (see imageReportItems): traced to the observations they rest on.
  const imageItem = Object.values(imageReportItems(sc)).flat().find((i) => i.id === id);
  if (imageItem) {
    return {
      id, level: "synthesis", text: imageItem.text, kind: imageItem.kind, flag: imageItem.flag, label: "Photo check",
      children: kids(imageItem.evidenceIds.filter((e) => e !== id)),
    };
  }
  const cmp = sc.comparison.rows.find((x) => x.id === id);
  if (cmp) return { id, level: "comparison", text: `${cmp.topic}. A: ${cmp.opinionA} B: ${cmp.opinionB}`, kind: "interpretation", label: "Comparison", children: kids([...cmp.evidenceA, ...cmp.evidenceB, ...cmp.itemIds]) };

  return null;
}


// ── Photos and scans ─────────────────────────────────────

const QUALITY_LINE: Record<"adequate" | "limited" | "insufficient", string> = {
  adequate: "Image quality is adequate.",
  limited: "Image quality is limited, so what can be seen is limited too.",
  insufficient: "The image quality is insufficient for reliable assessment.",
};

/**
 * The report items that come from uploaded photos and scans, in the same shape the backend sends (journey.py
 * `images_section`): `meta.role` says what each one is, and every item is traceable. Keyed by report section number.
 */
export function imageReportItems(sc: ScenarioData): Partial<Record<1 | 2 | 5 | 8 | 12, ReportItem[]>> {
  const images: ScenarioImage[] = sc.images ?? [];
  if (!images.length) return {};
  const out: Record<1 | 2 | 5 | 8 | 12, ReportItem[]> = { 1: [], 2: [], 5: [], 8: [], 12: [] };
  const read = images.filter((i) => i.quality !== "failed");
  const gap = (image: ScenarioImage, text: string, why: string, decision: string, question: string, short: string): ReportItem => ({
    id: `gap_image_${image.imageId}`, text, kind: "interpretation", flag: "missing", evidenceIds: [`gap_image_${image.imageId}`],
    meta: { item: short, why, decision, question, raised_by: "A check of your images", priority: image.quality === "insufficient" ? "medium" : "low" },
  });
  if (read.length) {
    out[1].push({
      id: "sum_images",
      text: `You uploaded ${read.length === 1 ? "an image" : "images"}: ${read.map((i) => `${i.imageId} (${imageTypeLabel(i.type).toLowerCase()})`).join(", ")}.`,
      kind: "interpretation",
      evidenceIds: read.flatMap((i) => i.observations.map((o) => o.factId)),
      meta: { role: "images", source_type: "image_observation" },
    });
  }
  for (const image of images) {
    const label = imageTypeLabel(image.type).toLowerCase();
    if (image.quality === "failed") {
      out[12].push({
        id: `imgfail_${image.imageId}`,
        text: `Image analysis could not be completed for ${image.imageId}. Specialist review continued using the other available case information.`,
        kind: "interpretation", flag: "uncertain", evidenceIds: [`imgfail_${image.imageId}`],
        meta: { role: "image_failed", image_id: image.imageId },
      });
      out[5].push(gap(image, `${image.imageId} could not be analysed`, "The image could not be read, so nothing in it is part of this report.", "Whether what the image shows matters to your care.", `Could the area shown in ${image.imageId} be looked at in person?`, `Analysis of ${image.imageId}`));
      continue;
    }
    const facts = image.observations.map((o) => o.factId);
    out[2].push({
      id: `img_${image.imageId}`,
      text: `${image.imageId} is ${/^[aeiou]/.test(label) ? "an" : "a"} ${label}. ${QUALITY_LINE[image.quality]}`,
      kind: "interpretation",
      flag: image.quality === "adequate" ? undefined : "uncertain",
      evidenceIds: facts.length ? facts : [`img_${image.imageId}`],
      meta: { role: "image", source_type: "image_observation", image_id: image.imageId, image_type: image.type, quality: image.quality },
    });
    for (const o of image.observations) {
      out[2].push({
        id: `imgobs_${o.factId}`, text: o.text, kind: "patient_fact", evidenceIds: [o.factId],
        meta: { role: "image_observation", source_type: "image_observation", image_id: image.imageId, image_type: image.type, label: o.text },
      });
    }
    if (image.crosscheck) {
      const x = image.crosscheck;
      const text = x.kind === "contradiction"
        ? `Your description says there is no ${x.sign}, while ${image.imageId} appears to show ${x.sign}. The image alone cannot establish what it is, so a clinician should look at it in person.`
        : `Your description says it is getting worse, and ${image.imageId} appears to show ${x.sign}. These two sources point the same way, which is worth showing to a doctor.`;
      const nodeId = `imgx_${x.kind}_${x.sign.replace(" ", "_")}`;
      const node: ReportItem = {
        id: nodeId, text, kind: "interpretation",
        flag: x.kind === "contradiction" ? "disagreement" : "uncertain", evidenceIds: facts,
        meta: { role: "image_crosscheck", kind: x.kind, sign: x.sign, image_id: image.imageId, patient_says: x.patientSays, source_type: "image_observation" },
      };
      out[2].push(node);
      out[8].push({ ...node, id: `iss_${nodeId}`, meta: { priority: "high", why: "Two sources differ, and neither is assumed to be right." }, evidenceIds: [nodeId] });
    }
    if (image.quality !== "adequate") {
      out[5].push(gap(image, `A clearer photograph or an in-person look for ${image.imageId}`, `The image quality ${image.quality === "insufficient" ? "is insufficient" : "is limited"}, so little or nothing can be said from it.`, "Whether the area can be judged from a photograph at all.", `Could you look at the area shown in ${image.imageId} in person, or would a clearer image help?`, `A clearer image for ${image.imageId}`));
    }
    out[12].push({
      id: `imglim_${image.imageId}_1`, text: `${image.imageId}: Only part of the area is in focus, so some details may be missing.`,
      kind: "interpretation", flag: "uncertain", evidenceIds: facts.length ? facts : [`imglim_${image.imageId}_1`],
      meta: { role: "image_limits", image_id: image.imageId },
    });
  }
  if (read.length) {
    out[12].unshift({
      id: "unc_images",
      text: "An image is described only as it appears. A photograph or a scan cannot show what causes what is visible, and Agent Jenny cannot make a diagnosis from one.",
      kind: "interpretation", flag: "uncertain", evidenceIds: read.flatMap((i) => i.observations.map((o) => o.factId)),
      meta: { role: "image_limits" },
    });
  }
  return out;
}

// ── Report ───────────────────────────────────────────────

const toItem = (s: SynthesisItem): ReportItem => ({ id: s.id, text: s.text, kind: s.kind, flag: s.flag, evidenceIds: [s.id] });

export function buildReport(sc: ScenarioData, caseId: string, runId: string, generatedAt: string): PatientReport {
  const byId = (ids: string[]) => ids.map((i) => sc.synthesis.items.find((s) => s.id === i)).filter((s): s is SynthesisItem => !!s).map(toItem);
  const p = sc.reportPlan;
  const NOT_WRITTEN = "Not written in your records";

  const note = (text: string, flag?: ReportItem["flag"]): ReportItem => ({ text, kind: "template", flag, evidenceIds: [] });
  const template = (key: Parameters<typeof t>[0]): ReportItem => ({ text: t(key), kind: "template", evidenceIds: [] });

  // 3. Medicines: one card per documented medicine; nothing is inferred about why it is taken.
  const meds = sc.facts.filter((f) => f.type === "medication");
  const medicines = meds.map<ReportItem>((m) => ({
    id: m.id,
    text: [m.label, m.value].filter(Boolean).join(" "),
    kind: "patient_fact",
    evidenceIds: [m.id],
    meta: {
      medicine: m.label,
      dose: m.value ?? NOT_WRITTEN,
      frequency: NOT_WRITTEN,
      duration: NOT_WRITTEN,
      reason: NOT_WRITTEN,
      reason_documented: "no",
      from: "records",
      quote: m.source.snippet,
      missing: "the reason it is used; how often it is taken; how long it has been taken",
      related_results: "Not checked in this demo.",
    },
  }));

  // 4. Tests that are already in the records.
  const tests = sc.facts
    .filter((f) => f.type === "lab_result" || f.type === "ecg" || f.type === "imaging" || f.type === "procedure_finding")
    .map<ReportItem>((f) => ({
      id: f.id,
      text: `${f.label}${f.value ? `: ${f.value}` : ""}`,
      kind: "patient_fact",
      evidenceIds: [f.id],
      meta: {
        test: f.label,
        result: f.value ?? "See the report",
        // Mirrors the backend's test rows: the kind, and the value exactly as the record states it.
        kind: f.type === "lab_result" ? "lab" : f.type === "ecg" ? "heart tracing" : f.type === "imaging" ? "imaging" : "procedure",
        ...(f.value ? { value: f.value } : {}),
        date: f.date,
        why: "The records do not say why this was done.",
        relation: "The records do not show how this result relates to your treatment.",
        quote: f.source.snippet,
        ...(f.flag ? { marked: `The document marks this result as ${f.flag}.` } : {}),
      },
    }));

  // 5. Missing information, each with why it matters and what to ask.
  const missing = byId(p.s10).map<ReportItem>((it) => ({
    ...it,
    meta: {
      item: it.text,
      why: "It could change how your doctor reads your records.",
      decision: "How completely your doctor can review your case.",
      question: "Could this missing information be provided or checked?",
      raised_by: "A review of your records",
    },
  }));

  // 7. Specialist review: counts, then the findings worth reading (never one paragraph per specialist).
  const finished = sc.specialists.filter((r) => r.status === "complete");
  const quiet = finished.filter((r) => r.findings.length === 0 && r.considerations.length === 0 && r.questions.length === 0);
  const unfinished = sc.specialists.filter((r) => r.status !== "complete");
  const findings = finished
    .flatMap((r) => r.findings.filter((f) => f.kind !== "patient_fact").map((f) => ({ r, f })))
    .sort((a, b) => ({ high: 0, medium: 1, low: 2 })[a.f.importance] - ({ high: 0, medium: 1, low: 2 })[b.f.importance])
    .slice(0, 6);
  const specialists: ReportItem[] = [
    {
      id: runId ? `spec_counts_${sc.id}` : "spec_counts",
      text: `${sc.specialists.length} perspectives were asked and ${finished.length} completed. ${findings.length} raised a point to discuss, ${quiet.length} found no material concern and ${unfinished.length} could not be completed.`,
      kind: "interpretation",
      evidenceIds: finished.slice(0, 5).map((r) => r.id).concat(finished.length ? [] : [`spec_counts_${sc.id}`]),
      meta: {
        asked: String(sc.specialists.length),
        completed: String(finished.length),
        // One outcome per completed perspective (the strongest thing it raised), so the counts add up to the total.
        material_concern: String(finished.filter((r) => r.findings.some((f) => f.importance === "high")).length),
        discussion_point: String(
          finished.filter((r) => !r.findings.some((f) => f.importance === "high") && (r.findings.length > 0 || r.considerations.length > 0 || r.questions.length > 0)).length,
        ),
        needs_information: "0",
        no_material_concern: String(quiet.length),
        unable_to_complete: String(unfinished.length),
      },
    },
    ...findings.map<ReportItem>(({ r, f }) => ({
      id: f.id,
      text: f.statement,
      kind: f.kind,
      evidenceIds: [f.id],
      meta: { by: r.name, outcome: f.importance === "high" ? "material_concern" : "discussion_point" },
    })),
    ...(unfinished.length ? [note(`These perspectives could not be completed and are not included: ${unfinished.map((r) => r.name).join(", ")}.`, "uncertain")] : []),
  ];

  // 8. Issues, by priority.
  const priorityOf = (id: string): string => {
    const imp = sc.synthesis.items.find((s) => s.id === id)?.impact;
    return imp === "high" || imp === "low" ? imp : "medium";
  };
  const issueIds = [...p.s8, ...p.s11, ...sc.synthesis.items.filter((s) => s.group === "disagreement").map((s) => s.id)].filter((id, i, a) => a.indexOf(id) === i);
  const issues = byId(issueIds)
    .map<ReportItem>((it) => ({ ...it, meta: { priority: priorityOf(it.id ?? ""), why: "Worth raising with a doctor." } }))
    .sort((a, b) => ({ high: 0, medium: 1, low: 2 })[a.meta!.priority as "high"] - ({ high: 0, medium: 1, low: 2 })[b.meta!.priority as "high"]);

  const usedSourceIds = new Set(sc.claims.filter((c) => !c.removed).flatMap((c) => c.externalSourceIds));
  const references: ReportItem[] = sc.sources
    .filter((s) => usedSourceIds.has(s.id))
    .map((s) => ({ id: s.id, text: `${s.title}. ${s.publisher}, ${s.year}`, kind: "external_evidence", evidenceIds: [s.id] }));

  const img = imageReportItems(sc);
  const sections: ReportSection[] = [
    { number: 1, type: "bullets", items: [...byId(p.s1), ...(img[1] ?? [])] },
    { number: 2, type: "bullets", items: [...byId([...p.s2, ...p.s4]), ...(img[2] ?? [])] },
    { number: 3, type: "medicines", items: medicines },
    { number: 4, type: "tests", items: tests },
    { number: 5, type: "missing", items: [...missing, ...(img[5] ?? [])] },
    { number: 6, type: "bullets", items: byId([...p.s6, ...p.s7, ...p.s9]) },
    { number: 7, type: "specialists", items: specialists },
    { number: 8, type: "priorities", items: [...issues, ...(img[8] ?? [])] },
    { number: 9, type: "questions", questionAudience: "current_doctor", items: sc.questions.filter((q) => q.audience === "current_doctor").map(qToItem) },
    { number: 10, type: "questions", questionAudience: "second_opinion_doctor", items: sc.questions.filter((q) => q.audience === "second_opinion_doctor").map(qToItem) },
    { number: 11, type: "references", items: references },
    { number: 12, type: "disclaimer", items: [...byId(p.s17), ...(img[12] ?? []), template("disclaimer.long")] },
  ];

  return { schema_version: SCHEMA_VERSIONS.report, id: `rep_${runId}`, caseId, runId, generatedAt, sections };
}

function qToItem(q: ScenarioData["questions"][number]): ReportItem {
  return { id: q.id, text: q.text, kind: "interpretation", evidenceIds: [q.id], meta: { priority: String(q.priority), category: q.category } };
}

// ── Aggregates ───────────────────────────────────────────

/**
 * Specialist reports carry the real case and run they belong to. Fixtures are
 * authored against the seeded case, so they are re-stamped for any other case
 * that reuses the same synthetic scenario.
 */
export function buildPerspectives(sc: ScenarioData, caseId: string, runId: string): PerspectivesData {
  return { routing: sc.routing, reports: sc.specialists.map((r) => ({ ...r, case_id: caseId, run_id: runId })) };
}

export function buildEvidence(sc: ScenarioData): EvidenceData {
  return { claims: sc.claims, sources: sc.sources };
}

export function summariseClaims(claims: Claim[]) {
  const byStatus = { supported: 0, partially_supported: 0, unclear: 0, contradicted: 0, insufficient_evidence: 0 };
  let removed = 0;
  for (const c of claims) {
    byStatus[c.status] += 1;
    if (c.removed) removed += 1;
  }
  return { total: claims.length, byStatus, removed };
}

export function buildCrossReview(sc: ScenarioData): CrossReviewData {
  const ids = new Set<SpecialistId>();
  sc.matrix.forEach((r) => Object.keys(r.cells).forEach((k) => ids.add(k as SpecialistId)));
  const ordered = sc.specialists.map((s) => s.specialist).filter((s) => ids.has(s));
  return { specialists: ordered.map((id) => ({ id, name: specialistNames[id] })), rows: sc.matrix };
}

// ── case.v1 ──────────────────────────────────────────────

/**
 * Derive the canonical structured case from the extracted facts. The backend
 * will produce this from document intelligence. It never contains names or any
 * identity field, only a pseudonymous case ID, age and sex.
 */
export function buildCaseV1(sc: ScenarioData, caseId: string): CaseV1 {
  const c = sc.seedCase;
  const byType = (type: Fact["type"]) => sc.facts.filter((f) => f.type === type);
  const item = (f: Fact) => ({ text: f.value ? `${f.label}: ${f.value}` : f.label, fact_ref: f.id });
  const test = (f: Fact) => ({ name: f.label, value: f.value, flag: f.flag, date: f.date, fact_ref: f.id });

  const missing = new Map<string, string>();
  for (const r of sc.specialists) for (const m of r.missing_info) if (!missing.has(m.item)) missing.set(m.item, m.whyItMatters);

  return {
    schema_version: SCHEMA_VERSIONS.case,
    case_id: caseId,
    demographics: { age: c.ageYears, sex: c.sex },
    chief_concern: c.concern,
    symptoms: byType("symptom").map((f) => ({ text: f.value ? `${f.label}: ${f.value}` : f.label, onset: f.date, fact_ref: f.id })),
    diagnoses: byType("diagnosis").map((f) => ({
      name: f.label,
      status: /suspected/i.test(`${f.label} ${f.value ?? ""}`) ? ("suspected" as const) : ("documented" as const),
      fact_ref: f.id,
    })),
    history: [],
    allergies: [],
    medications: byType("medication").map((f) => ({ name: f.label, dose: f.value, start: f.date, fact_ref: f.id })),
    investigations: {
      labs: byType("lab_result").map(test),
      imaging: [...byType("imaging"), ...byType("procedure_finding")].map(test),
      ecg: byType("ecg").map(test),
      pathology: [],
    },
    procedures: [],
    surgeries: [],
    treatment_history: byType("treatment_history").map(item),
    recommendations: byType("recommendation").map((f) => ({ by: "treating clinician", text: f.value ? `${f.label}: ${f.value}` : f.label, fact_ref: f.id })),
    proposed: { treatment: [], procedure: c.proposedTreatment ? [c.proposedTreatment] : [] },
    timeline_ref: `tl_${caseId}`,
    unresolved_questions: sc.synthesis.items.filter((i) => i.group === "uncertainty").map((i) => i.text),
    missing_information: [...missing].map(([it, why]) => ({ item: it, why_matters: why })),
    evidence_refs: sc.facts.map((f) => f.id),
    extensions: {},
  };
}
