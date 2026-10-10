import type { PatientReport } from "@/domain/types";

/**
 * The calm "what to do next" summary: the report's own questions (already de-duplicated and capped by the backend)
 * and, only when the Interim Doctor's validated assessment raised one, a warning sign with its urgency.
 */
export interface NextSteps {
  questions: { id: string; text: string }[];
  warnings: { id: string; text: string; urgency: "soon" | "urgent_review" }[];
}

const MAX_QUESTIONS = 5;

export function buildNextSteps(report: PatientReport): NextSteps {
  const questions = (report.sections.find((s) => s.number === 9)?.items ?? [])
    .filter((i) => i.kind !== "template" && !!i.id)
    .slice(0, MAX_QUESTIONS)
    .map((i) => ({ id: i.id as string, text: i.text }));
  const warnings = report.sections
    .flatMap((s) => s.items)
    .filter((i) => !!i.id && i.id.startsWith("idoc_warn_"))
    .flatMap((i) => {
      const u = i.meta?.urgency;
      if (u !== "soon" && u !== "urgent_review") return [];
      const urgency: "soon" | "urgent_review" = u;
      return [{ id: i.id as string, text: i.text, urgency }];
    });
  return { questions, warnings };
}
