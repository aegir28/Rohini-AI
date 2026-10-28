"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { FlaskConical } from "lucide-react";
import { caseStatusLine, caseTitle } from "@/components/case/case-row";
import { CaseTitleEditor } from "@/components/case/case-title-editor";
import { DocumentList, type FileCheck } from "@/components/case/documents";
import { ErrorState, LoadingState } from "@/components/medical/states";
import { ProgressiveReport } from "@/components/medical/progressive-report";
import { RunProgress } from "@/components/medical/run-progress";
import { Button, buttonVariants } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group";
import type { RunOutcome, ScenarioId } from "@/domain/types";
import { useCaseOverview, useRun } from "@/features/case/hooks";
import { useDraft } from "@/lib/use-draft";
import { afterStart } from "@/features/credits/hooks";
import { api, ApiError, ApiNotAvailableError } from "@/lib/api";
import { isReanalyseRequest, routeIntent, SECTION_CHIPS, type CaseSection } from "@/lib/chat/intent";
import { conversationStage, documentIssues } from "@/lib/chat/stages";
import { prototype } from "@/lib/prototype";
import { cn } from "@/lib/utils";
import { EvidenceCard, QuestionsCard, ReportCard, ReviewerCard, SecondOpinionCard, SpecialistsCard, SummaryCard } from "./cards";
import { ReanalyseDialog } from "@/components/report/reanalyse";
import { Composer } from "./composer";
import { AssistantMessage, Thread, UserMessage } from "./messages";
import { caseHref } from "@/lib/case-routes";

interface Exchange {
  id: number;
  text: string;
  section: CaseSection | null;
}

const SEX_LABEL = { F: "Female", M: "Male", X: "Other" } as const;

function SectionCard({ section, caseId }: { section: Exclude<CaseSection, "documents">; caseId: string }) {
  switch (section) {
    case "summary": return <SummaryCard caseId={caseId} />;
    case "specialists": return <><SpecialistsCard caseId={caseId} /><ReviewerCard caseId={caseId} /></>;
    case "evidence": return <EvidenceCard caseId={caseId} />;
    case "report": return <ReportCard caseId={caseId} />;
    case "questions": return <QuestionsCard caseId={caseId} />;
    case "secondOpinion": return <SecondOpinionCard caseId={caseId} />;
  }
}

/**
 * One case as a conversation. The case's own state decides what the thread shows (reports, ready to review,
 * reviewing, results), and every result is a card with a way into its full page. The message box cannot talk to a
 * model (there is no such endpoint): a typed message is matched to the part of the case it asks about.
 */
export function CaseConversation({ caseId }: { caseId: string }) {
  const router = useRouter();
  const overview = useCaseOverview(caseId);
  const run = useRun(overview.data?.summary.runId);
  const [draft, setDraft] = useDraft(`case.${caseId}`);
  const [staged, setStaged] = useState<File[]>([]);
  const [fileErrors, setFileErrors] = useState<string[]>([]);
  const [exchanges, setExchanges] = useState<Exchange[]>([]);
  const [busy, setBusy] = useState(false);
  const [notes, setNotes] = useState<string[]>([]);
  const [scenario, setScenario] = useState<ScenarioId | null>(null);
  const [simulate, setSimulate] = useState<RunOutcome | "auto">("auto");
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [reanalyseOpen, setReanalyseOpen] = useState(false);
  const nextId = useRef(1);
  const tail = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (exchanges.length) tail.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [exchanges.length]);

  if (overview.status === "loading") return <LoadingState rows={3} />;
  if (overview.status === "error") return <ErrorState onRetry={overview.reload} />;
  const o = overview.data;
  if (!o) return null;
  const { summary: c, documents } = o;
  const stage = conversationStage(c.status, documents.length, o.analysisAvailable);
  const issues = documentIssues(documents);
  const samples = prototype?.listSampleCases() ?? [];
  const selected = scenario ?? c.scenario ?? samples[0]?.id;

  const addFiles = ({ valid, errors }: FileCheck) => {
    setFileErrors(errors);
    if (valid.length) setStaged((prev) => [...prev, ...valid]);
  };

  const ask = (text: string) => {
    if (isReanalyseRequest(text)) {
      setReanalyseOpen(true);
      return;
    }
    setExchanges((prev) => [...prev, { id: nextId.current++, text, section: routeIntent(text) }]);
  };

  const send = async () => {
    const text = draft.trim();
    setBusy(true);
    setNotes([]);
    try {
      if (staged.length && stage.canAddReports) {
        const problems: string[] = [];
        for (const f of staged) {
          try {
            await api.uploadDocument(caseId, { name: f.name, sizeKb: Math.max(1, Math.round(f.size / 1024)), blob: f });
          } catch (e) {
            problems.push(e instanceof ApiError ? e.message : `“${f.name}” could not be added. Please try again.`);
          }
        }
        setNotes(problems);
        setStaged([]);
      }
      if (text) ask(text);
      setDraft("");
      setFileErrors([]);
    } finally {
      setBusy(false);
    }
  };

  const review = async () => {
    setBusy(true);
    setNotes([]);
    // Prototype only: use the chosen sample case's synthetic documents, and decide how the demo run ends.
    if (prototype && selected && documents.length === 0) await prototype.attachSampleRecords(caseId, selected).catch(() => undefined);
    prototype?.setNextRunOutcome(caseId, simulate === "auto" ? undefined : simulate);
    try {
      await api.startAnalysis(caseId);
      afterStart();
    } catch (e) {
      afterStart(e);
      // The backend's own person-safe words (for example "Add at least one document").
      setNotes([
        e instanceof ApiNotAvailableError
          ? "Reviewing your case isn't available in this version yet. Your reports are saved."
          : e instanceof ApiError
            ? e.message
            : "I couldn't start the review. Please try again.",
      ]);
    } finally {
      setBusy(false);
    }
  };

  const reply = (ex: Exchange) => {
    if (ex.section === "documents") {
      return (
        <>
          <p>Here are the reports this case is based on.</p>
          <DocumentList documents={documents} />
        </>
      );
    }
    if (!ex.section) {
      const chips = stage.hasResults ? SECTION_CHIPS : [];
      return (
        <>
          <p>
            I can’t hold a free-form conversation yet, but I can show you any part of your case
            {stage.hasResults ? ":" : ". Once your review is finished you can ask for your findings, the evidence, your report or your questions."}
          </p>
          {chips.length > 0 && (
            <ul aria-label="Suggestions" className="flex flex-wrap gap-2">
              {chips.map((chip) => (
                <li key={chip.section}>
                  <button
                    type="button"
                    onClick={() => ask(chip.label)}
                    className="rounded-full border bg-card px-4 py-2 text-sm font-medium transition-colors hover:border-primary/50 hover:bg-accent/40 focus-visible:outline-2 focus-visible:outline-ring"
                  >
                    {chip.label}
                  </button>
                </li>
              ))}
            </ul>
          )}
        </>
      );
    }
    if (!stage.hasResults) return <p>That will be ready once the review of your case is finished.</p>;
    return (
      <>
        <p>Here you go.</p>
        <SectionCard section={ex.section} caseId={caseId} />
      </>
    );
  };

  return (
    <div className="flex min-h-[calc(100dvh-11rem)] flex-col sm:min-h-[calc(100dvh-13.75rem)]">
      <title>{`${caseTitle(c)} · Rohini AI`}</title>
      <ReanalyseDialog caseId={caseId} open={reanalyseOpen} onOpenChange={setReanalyseOpen} />
      <div className="flex-1 space-y-8 py-4">
        <header className="space-y-0.5">
          <CaseTitleEditor c={c} className="font-heading text-2xl text-ink sm:text-3xl" />
          <p className="text-sm text-muted-foreground">Case {c.code} · {caseStatusLine[c.status]}</p>
        </header>

        <Thread>
          <UserMessage>
            <p className="whitespace-pre-wrap">{c.concern}</p>
            <p className="text-sm text-muted-foreground">Age {c.ageYears} · {SEX_LABEL[c.sex]}</p>
          </UserMessage>

          <AssistantMessage>
            {documents.length > 0 ? (
              <>
                <details className="group">
                  <summary className="cursor-pointer text-sm font-medium">
                    {documents.length === 1 ? "1 report added" : `${documents.length} reports added`} · show
                  </summary>
                  <div className="mt-3">
                    <DocumentList
                      documents={documents}
                      onRemove={stage.canAddReports ? async (id) => { await api.removeDocument(caseId, id); } : undefined}
                    />
                  </div>
                </details>
              </>
            ) : (
              <p>You can add reports with the paperclip below, if you have them: reports, scans, prescriptions or discharge notes. They are optional.</p>
            )}
            {stage.canAddReports && prototype && (
              <details className="no-print rounded-2xl border border-dashed p-4 text-sm" open={documents.length === 0}>
                <summary className="flex cursor-pointer items-center gap-2 font-medium">
                  <FlaskConical aria-hidden className="size-4" /> No reports handy? Try a sample case (prototype)
                </summary>
                <div className="mt-4 space-y-4">
                  <p className="text-muted-foreground">
                    This prototype can’t read real files, and should never receive real medical information. Pick a fictional sample.
                  </p>
                  <RadioGroup value={selected} onValueChange={(v) => setScenario(v as ScenarioId)} className="grid gap-2" aria-label="Sample case">
                    {samples.map((s) => (
                      <label key={s.id} className="flex cursor-pointer items-start gap-3 rounded-xl border bg-card p-3.5 has-data-checked:border-primary has-data-checked:bg-accent/40">
                        <RadioGroupItem value={s.id} className="mt-1" />
                        <span>
                          <span className="block font-medium">{s.title}</span>
                          <span className="block text-muted-foreground">{s.blurb}</span>
                        </span>
                      </label>
                    ))}
                  </RadioGroup>
                  <Button
                    variant="outline"
                    disabled={busy || !selected}
                    onClick={async () => { if (!selected) return; setBusy(true); await prototype?.attachSampleRecords(caseId, selected); setBusy(false); }}
                  >
                    Add these sample reports
                  </Button>
                  <div className="space-y-2 border-t pt-4">
                    <p className="font-medium">How should the simulated review end?</p>
                    <RadioGroup value={simulate} onValueChange={(v) => setSimulate(v as RunOutcome | "auto")} className="flex flex-wrap gap-x-5 gap-y-2" aria-label="Simulated outcome">
                      {([["auto", "As the sample would"], ["complete", "All goes well"], ["partial", "Finishes with gaps"], ["failed", "Something fails"]] as const).map(([v, l]) => (
                        <label key={v} className="flex cursor-pointer items-center gap-2"><RadioGroupItem value={v} /> {l}</label>
                      ))}
                    </RadioGroup>
                  </div>
                </div>
              </details>
            )}
          </AssistantMessage>

          {(issues.unreadable.length > 0 || issues.partial.length > 0 || issues.duplicates.length > 0 || issues.processing.length > 0) && (
            <AssistantMessage>
              <div role="status" className="space-y-2 rounded-2xl bg-uncertain-soft/70 p-4 text-base">
                {issues.processing.length > 0 && (
                  <p>I’m still reading {issues.processing.length === 1 ? "one report" : `${issues.processing.length} reports`}.</p>
                )}
                {issues.unreadable.map((d) => (
                  <p key={d.id}>
                    I couldn’t read “{d.name}” well enough to use it safely.{" "}
                    {d.note ?? "A clearer copy, or the written report instead of a photo, would help."}
                  </p>
                ))}
                {issues.partial.map((d) => (
                  <p key={d.id}>
                    I could only read part of “{d.name}”. What I could read is in your summary; the rest is not.{" "}
                    {d.note ?? "A clearer copy of the other pages would help."}
                  </p>
                ))}
                {issues.duplicates.length > 0 && (
                  <p>{issues.duplicates.length === 1 ? "One report was" : `${issues.duplicates.length} reports were`} already added, so I kept just one copy.</p>
                )}
                {(issues.unreadable.length > 0 || issues.partial.length > 0) && stage.canAddReports && (
                  <p className="text-sm text-muted-foreground">You can attach another copy below, or remove this one and carry on.</p>
                )}
              </div>
            </AssistantMessage>
          )}

          {notes.length > 0 && (
            <AssistantMessage>
              <ul role="alert" className="space-y-1 rounded-2xl bg-uncertain-soft/70 p-4 text-sm">
                {notes.map((n) => <li key={n}>{n}</li>)}
              </ul>
            </AssistantMessage>
          )}

          {/* The review starts by itself when the case is sent. This quiet line is only for a case that has not started
              (no credits at the time, or reports added later). */}
          {stage.canReview && (
            <p className="text-sm text-muted-foreground" data-testid="start-again">
              This case has not been reviewed yet.{" "}
              <button type="button" onClick={review} disabled={busy} className="font-medium text-primary underline underline-offset-4 disabled:opacity-60">
                Start the review
              </button>
            </p>
          )}

          {stage.reviewing && (
            <AssistantMessage>
              <p>You can leave this page. I’ll keep going.</p>
              <div className="rounded-2xl border bg-card p-2 sm:p-4"><RunProgress run={run.data ?? { status: "running" }} /></div>
              <ProgressiveReport runId={c.runId} caseId={caseId} />
            </AssistantMessage>
          )}

          {stage.failed && (
            <AssistantMessage>
              <div className="rounded-2xl border bg-card p-2 sm:p-4"><RunProgress run={{ status: "failed" }} /></div>
              <Link href={caseHref(caseId, "/analysis")} className={cn(buttonVariants({ size: "lg" }), "rounded-2xl")}>Try again</Link>
            </AssistantMessage>
          )}

          {stage.hasResults && (
            <AssistantMessage>
              <p>Your review is ready. Here is what I found.</p>
              <SummaryCard caseId={caseId} />
              <SpecialistsCard caseId={caseId} />
              <EvidenceCard caseId={caseId} />
              <ReviewerCard caseId={caseId} />
              <QuestionsCard caseId={caseId} />
              <ReportCard caseId={caseId} />
              <SecondOpinionCard caseId={caseId} />
            </AssistantMessage>
          )}

          {exchanges.map((ex) => (
            <li key={ex.id} className="space-y-8">
              <ol className="space-y-8">
                <UserMessage><p>{ex.text}</p></UserMessage>
                <AssistantMessage>{reply(ex)}</AssistantMessage>
              </ol>
            </li>
          ))}
        </Thread>

        <details className="no-print text-sm">
          <summary className="cursor-pointer text-muted-foreground hover:text-foreground">More about this case</summary>
          <div className="mt-4 space-y-3">
            <p>
              <Link href={caseHref(caseId, "/documents")} className="text-primary underline underline-offset-4">Your reports ({documents.length})</Link>
            </p>
            <Button variant="outline" size="sm" onClick={() => setConfirmDelete(true)}>Delete this case</Button>
          </div>
        </details>
        <div ref={tail} className="scroll-mb-44" />
      </div>

      <div className="sticky bottom-0 z-20 -mx-5 bg-gradient-to-t from-background via-background to-transparent px-5 pb-[max(0.75rem,env(safe-area-inset-bottom))] pt-6 sm:bottom-10 sm:pb-3">
        <Composer
          value={draft}
          onChange={setDraft}
          onSend={send}
          busy={busy}
          canSendEmpty
          label="Message"
          placeholder={stage.canAddReports ? "Attach your reports, or ask about your case…" : "Ask for your findings, evidence, report or questions…"}
          onFiles={stage.canAddReports ? addFiles : undefined}
          files={staged}
          onRemoveFile={(i) => setStaged((prev) => prev.filter((_, j) => j !== i))}
          errors={fileErrors}
        />
      </div>

      <Dialog open={confirmDelete} onOpenChange={setConfirmDelete}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle className="font-heading text-xl">Delete this case?</DialogTitle>
            <DialogDescription>This removes the case, its reports and everything we prepared. It can’t be undone.</DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button variant="outline" onClick={() => setConfirmDelete(false)}>Keep it</Button>
            <Button variant="destructive" onClick={async () => { await api.deleteCase(caseId); router.push("/home"); }}>Delete everything</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
