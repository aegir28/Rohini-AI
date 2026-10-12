import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { publicReviewState, RunProgress } from "@/components/medical/run-progress";
import { conversationStage } from "@/lib/chat/stages";
import type { AnalysisRun } from "@/domain/types";

const run = (status: AnalysisRun["status"]) => ({ status, steps: [{ n: 1, status: "running", note: "internal" }] }) as unknown as AnalysisRun;

const INTERNAL = [
  "Your documents",
  "Your medical history",
  "Specialist perspectives",
  "Supporting evidence",
  "Preparing your summary",
  "Supported Documents",
  "intake_safety",
  "internal",
];

describe("the public review status", () => {
  it("maps only the run's own status, never invented progress", () => {
    expect(publicReviewState(run("running"))).toBe("in_progress");
    expect(publicReviewState(run("complete"))).toBe("ready");
    expect(publicReviewState(run("partial"))).toBe("ready_with_gaps");
    expect(publicReviewState(run("failed"))).toBe("needs_attention");
  });

  it("shows one short line while running and 'Report ready' only when finished", () => {
    expect(renderToStaticMarkup(<RunProgress run={run("running")} />)).toContain("Preparing your review…");
    expect(renderToStaticMarkup(<RunProgress run={run("running")} />)).not.toContain("Report ready");
    expect(renderToStaticMarkup(<RunProgress run={run("complete")} />)).toContain("Report ready");
    expect(renderToStaticMarkup(<RunProgress run={run("partial")} />)).toContain("Report ready");
  });

  it("a run that stopped is never called an error: it is 'taking a little longer'", () => {
    const html = renderToStaticMarkup(<RunProgress run={run("failed")} />);
    expect(html).toContain("taking a little longer than usual");
    for (const word of ["error", "failed", "couldn’t", "retry", "skipped", "specialist", "%"]) expect(html.toLowerCase()).not.toContain(word);
  });

  it("never shows the five internal stage labels or step notes, in any state", () => {
    for (const s of ["running", "complete", "partial", "failed"] as const) {
      const html = renderToStaticMarkup(<RunProgress run={run(s)} />);
      for (const label of INTERNAL) expect(html).not.toContain(label);
    }
  });
});

describe("attachments are optional", () => {
  it("lets a case with no reports be reviewed from the written description", () => {
    expect(conversationStage("awaiting_upload", 0, false)).toMatchObject({ canAddReports: true, canReview: true });
    expect(conversationStage("draft", 0, false).canReview).toBe(true);
  });
  it("still blocks a second start while a review runs or after it finished", () => {
    expect(conversationStage("processing", 0, false).canReview).toBe(false);
    expect(conversationStage("complete", 0, true).canReview).toBe(false);
  });
});
