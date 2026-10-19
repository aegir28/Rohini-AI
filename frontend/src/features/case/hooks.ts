"use client";

import { api } from "@/lib/api";
import { useQuery } from "@/lib/use-query";

/**
 * Feature-level data hooks. Screens only ever call these; they never import
 * the mock directly. Swapping the backend therefore needs no screen changes.
 */

export const useCases = () => useQuery("cases", () => api.listCases());
export const useCase = (id: string) => useQuery(`case:${id}`, () => api.getCase(id));
/** A case that is being reviewed is re-read until it finishes, so its conversation turns into results by itself. */
export const useCaseOverview = (id: string) =>
  useQuery(`overview:${id}`, () => api.getCaseOverview(id), {
    refetchInterval: (o) => (o && o.summary.status === "processing" ? 1500 : false),
  });
/** The printed prescription lines and marks seen on the page, with the person's review of each. */
export const useEvidenceReview = (id: string) => useQuery(`evidence-review:${id}`, () => api.getEvidenceReview(id));
export const useDocuments = (id: string) => useQuery(`docs:${id}`, () => api.getDocuments(id));
export const useTimeline = (id: string) => useQuery(`timeline:${id}`, () => api.getTimeline(id));
export const usePerspectives = (id: string) => useQuery(`persp:${id}`, () => api.getPerspectives(id));
export const useEvidence = (id: string) => useQuery(`evidence:${id}`, () => api.getEvidence(id));
export const useCrossReview = (id: string) => useQuery(`review:${id}`, () => api.getCrossReview(id));
export const useSynthesis = (id: string) => useQuery(`synthesis:${id}`, () => api.getSynthesis(id));
export const useReport = (id: string) => useQuery(`report:${id}`, () => api.getReport(id));
export const useCaseReport = (id: string) => useQuery(`case-report:${id}`, () => api.getCaseReport(id));
/** The report built from the case alone, while the analysis is still running: polled until it appears, then kept. */
export const useRunCaseReport = (runId: string | undefined, enabled: boolean) =>
  useQuery(`run-case-report:${runId ?? "none"}`, () => (runId ? api.getRunCaseReport(runId) : Promise.resolve(null)), {
    enabled: enabled && !!runId,
    refetchInterval: (report) => (report ? false : 4000),
  });
export const useQuestions = (id: string) => useQuery(`questions:${id}`, () => api.getQuestions(id));
export const useComparison = (id: string) => useQuery(`comparison:${id}`, () => api.getComparison(id));

export const useRun = (runId: string | undefined) =>
  useQuery(
    `run:${runId ?? "none"}`,
    () => (runId ? api.getRun(runId) : Promise.resolve(null)),
    {
      enabled: !!runId,
      refetchInterval: (run) => (run && run.status === "running" ? 700 : false),
    },
  );

export const useSecondOpinion = (id: string) =>
  useQuery(`so:${id}`, () => api.getSecondOpinion(id), {
    refetchInterval: (s) => (s && s.status === "processing" ? 900 : false),
  });

export const useTrace = (caseId: string, itemId: string | null) =>
  useQuery(`trace:${caseId}:${itemId ?? "none"}`, () => (itemId ? api.getTrace(caseId, itemId) : Promise.resolve(null)), {
    enabled: !!itemId,
  });

export const useReportVersions = (id: string) => useQuery(`versions:${id}`, () => api.listReportVersions(id));
export const useWhatChanged = (runId: string | undefined) =>
  useQuery(`changed:${runId ?? "none"}`, () => (runId ? api.getWhatChanged(runId) : Promise.resolve(null)), { enabled: !!runId });
/** True only for an administrator; everyone else (and any failure) reads false, so admin tools stay hidden. */
export const useIsAdmin = () => useQuery("admin-status", () => api.getAdminStatus().catch(() => false));
