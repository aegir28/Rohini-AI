"use client";

import { TestVersionBanner } from "@/components/app/test-version-notice";
import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { FlaskConical, ShieldAlert } from "lucide-react";
import { ReportMessage } from "@/components/app/report-message";
import { ReviewWait } from "@/components/app/constellation";
import { caseStatusLine, caseTitle } from "@/components/case/case-row";
import { CaseTitleEditor } from "@/components/case/case-title-editor";
import { DocumentList, type FileCheck } from "@/components/case/documents";
import { ErrorState, LoadingState } from "@/components/medical/states";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group";
import type { ChatMessage, RunOutcome, ScenarioId } from "@/domain/types";
import { useCaseOverview, useRun } from "@/features/case/hooks";
import { useUiLang } from "@/features/family/language";
import { useDraft } from "@/lib/use-draft";
import { afterStart } from "@/features/credits/hooks";
import { ta } from "@/i18n/app-text";
import { tc } from "@/i18n/chat-text";
import { api, ApiNotAvailableError } from "@/lib/api";
import { apiErrorText, isPaused } from "@/lib/api/error-text";
import { markSeen } from "@/lib/app/seen";
import { isReanalyseRequest, routeIntent, type CaseSection } from "@/lib/chat/intent";
import { conversationStage, documentIssues, resultIsArriving } from "@/lib/chat/stages";
import { prototype } from "@/lib/prototype";
import { invalidateQueries } from "@/lib/use-query";
import { cn } from "@/lib/utils";
import { ReanalyseDialog } from "@/components/report/reanalyse";
import { Composer } from "./composer";
import { AssistantMessage, Thread, UserMessage } from "./messages";
import { caseHref } from "@/lib/case-routes";
import { t, tr } from "@/i18n";

const SEX_LABEL = { F: "Female", M: "Male", X: "Other" } as const;

/** Where an answer's "From your case" line points. */
const SECTION_LABEL: Partial<Record<string, string>> = {
  report: "chat.section.report",
  summary: "chat.section.report",
  questions: "chat.section.questions",
  secondOpinion: "chat.section.secondOpinion",
  documents: "chat.section.documents",
};
const FALLBACK_PATH: Partial<Record<CaseSection, string>> = { report: "/report", summary: "/report", questions: "/questions", secondOpinion: "/second-opinion", documents: "/documents" };

interface Local {
  id: string;
  text: string;
  href?: string;
  hrefLabel?: string;
}

/**
 * One case as a conversation: the question, the review, the report as a message, and follow-ups in the same thread.
 * The case's own state decides what the thread shows. Follow-up questions go to the case's own "ask" service, which
 * answers only from this case; whatever goes wrong the person reads one calm sentence.
 */
export function CaseConversation({ caseId }: { caseId: string }) {
  const router = useRouter();
  const uiLang = useUiLang();
  const overview = useCaseOverview(caseId);
  const run = useRun(overview.data?.summary.runId);
  const [draft, setDraft] = useDraft(`case.${caseId}`);
  const [staged, setStaged] = useState<File[]>([]);
  const [fileErrors, setFileErrors] = useState<string[]>([]);
  const [chat, setChat] = useState<ChatMessage[]>([]);
  const [local, setLocal] = useState<Local[]>([]);
  const [pending, setPending] = useState<string | null>(null);
  const [remaining, setRemaining] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);
  const [notes, setNotes] = useState<string[]>([]);
  const [scenario, setScenario] = useState<ScenarioId | null>(null);
  const [simulate, setSimulate] = useState<RunOutcome | "auto">("auto");
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [reanalyseOpen, setReanalyseOpen] = useState(false);
  const [retrying, setRetrying] = useState(false);
  const tail = useRef<HTMLDivElement>(null);

  const o = overview.data;
  const resultsReady = !!o && conversationStage(o.summary.status, o.documents.length, o.analysisAvailable).hasResults;
  // A finished review whose result has not arrived yet: show a calm wait, never the intake notes (they flashed before the
  // result and jumped away). If the result never comes within 10 seconds, fall back to showing what we have.
  const finishedPending = !!o && resultIsArriving(o.summary.status, o.analysisAvailable, false);
  const [gaveUp, setGaveUp] = useState(false);
  useEffect(() => {
    if (!finishedPending) {
      setGaveUp(false);
      return;
    }
    const id = setTimeout(() => setGaveUp(true), 10_000);
    return () => clearTimeout(id);
  }, [finishedPending]);
  const settling = !!o && resultIsArriving(o.summary.status, o.analysisAvailable, gaveUp);

  // A finished review is no longer "new" in the drawer once it has been opened; earlier follow-ups come back with it.
  useEffect(() => {
    if (!resultsReady) return;
    markSeen(caseId);
    let cancelled = false;
    api
      .getCaseChat(caseId)
      .then((h) => {
        if (cancelled) return;
        setChat(h.messages);
        setRemaining(h.remaining);
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, [resultsReady, caseId]);

  useEffect(() => {
    if (chat.length || local.length || pending) tail.current?.scrollIntoView?.({ behavior: "smooth", block: "end" });
  }, [chat.length, local.length, pending]);

  if (overview.status === "loading") return <LoadingState rows={3} />;
  if (overview.status === "error") return <ErrorState onRetry={overview.reload} />;
  if (!o) return null;
  const { summary: c, documents } = o;
  const lang = c.reportLanguage ?? uiLang;
  const stage = conversationStage(c.status, documents.length, o.analysisAvailable);
  const issues = documentIssues(documents);
  const samples = prototype?.listSampleCases() ?? [];
  const selected = scenario ?? c.scenario ?? samples[0]?.id;

  const addFiles = ({ valid, errors }: FileCheck) => {
    setFileErrors(errors);
    if (valid.length) setStaged((prev) => [...prev, ...valid]);
  };

  const askCase = async (text: string) => {
    setLocal([]);
    if (!stage.hasResults) {
      setLocal([{ id: `l-${Date.now()}`, text: ta("ask.notYet", {}, lang) }]);
      return;
    }
    setPending(text);
    try {
      const reply = await api.askAboutCase(caseId, text, lang);
      setChat((prev) => [...prev, ...reply.messages]);
      setRemaining(reply.remaining);
    } catch (e) {
      if (isPaused(e)) {
        // The kill switch is on: say so kindly. Reading the report and the earlier answers stays open.
        setLocal([{ id: `l-${Date.now()}`, text: apiErrorText(e, tc("chat.retry", {}, lang)) }]);
        return;
      }
      const section = routeIntent(text);
      const path = section ? FALLBACK_PATH[section] : undefined;
      setLocal([
        {
          id: `l-${Date.now()}`,
          text: path ? `${tc("chat.retry", {}, lang)} ${tc("chat.offline", {}, lang)}` : tc("chat.retry", {}, lang),
          href: path ? caseHref(caseId, path) : undefined,
          hrefLabel: section ? tc(SECTION_LABEL[section] ?? "chat.section.report", {}, lang) : undefined,
        },
      ]);
    } finally {
      setPending(null);
    }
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
            problems.push(apiErrorText(e, ta("state.uploadFailed", {}, lang)));
          }
        }
        setNotes(problems);
        setStaged([]);
      }
      if (text) {
        setDraft("");
        setFileErrors([]);
        if (isReanalyseRequest(text)) setReanalyseOpen(true);
        else await askCase(text);
      } else {
        setDraft("");
        setFileErrors([]);
      }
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
          ? t("up.noReview")
          : apiErrorText(e, t("conv.startFailed")),
      ]);
    } finally {
      setBusy(false);
    }
  };

  // A stopped review is carried on (what was already done is kept); the credit is already back.
  const tryAgain = async () => {
    if (!c.runId) return review();
    setRetrying(true);
    try {
      await api.resumeAnalysis(c.runId);
    } catch (e) {
      afterStart(e);
    } finally {
      invalidateQueries();
      setRetrying(false);
    }
  };

  const hasIssues = issues.unreadable.length > 0 || issues.partial.length > 0 || issues.duplicates.length > 0 || issues.processing.length > 0;
  // What was hard to read in the records. While reviewing it is a message in the thread; once the result is here it
  // moves under "More about this case", so the thread shows only the answer.
  const issuesNote = hasIssues ? (
    <div role="status" className="space-y-2 rounded-xl bg-uncertain-soft/70 p-4 text-base">
                    {issues.processing.length > 0 && (
                      <p>{t("conv.stillReading")} {issues.processing.length === 1 ? "one report" : `${issues.processing.length} reports`}.</p>
                    )}
                    {issues.unreadable.map((d) => (
                      <p key={d.id}>
                        “{d.name}”: {d.note ?? ta("state.photoUnreadable", {}, lang)}
                      </p>
                    ))}
                    {issues.partial.map((d) => (
                      <p key={d.id}>
                        {t("conv.partial", { name: d.name })}{" "}
                        {d.note ?? t("conv.clearerCopy")}
                      </p>
                    ))}
                    {issues.duplicates.length > 0 && (
                      <p>{issues.duplicates.length === 1 ? t("conv.dupOne") : t("conv.dupMany", { n: issues.duplicates.length })}</p>
                    )}
                    {(issues.unreadable.length > 0 || issues.partial.length > 0) && stage.canAddReports && (
                      <p className="text-sm text-muted-foreground">{t("conv.attachOrRemove")}</p>
                    )}
                  </div>
  ) : null;
  const issuesBlock = issuesNote ? <AssistantMessage>{issuesNote}</AssistantMessage> : null;

  return (
    <div className="flex min-h-[calc(100dvh-11rem)] flex-col sm:min-h-[calc(100dvh-13.75rem)]">
      <title>{`${caseTitle(c)} · Rohini AI`}</title>
      <ReanalyseDialog caseId={caseId} open={reanalyseOpen} onOpenChange={setReanalyseOpen} />
      <div className="flex-1 space-y-6 py-4">
        <header className="space-y-0.5">
          <CaseTitleEditor c={c} className="text-2xl text-ink" />
          <p className="text-sm text-muted-foreground">{t("case.word")} {c.code} · {tr(caseStatusLine[c.status])}</p>
        </header>

        <Thread>
          <UserMessage>
            <p className="whitespace-pre-wrap">{c.concern}</p>
            <p className="text-sm text-muted-foreground">{t("new.age")} {c.ageYears} · {SEX_LABEL[c.sex]}</p>
          </UserMessage>

          {/* Once the result is here, the thread is the answer: the intake notes live under "More about this case". */}
          {settling && (
            <AssistantMessage>
              <LoadingState rows={2} />
            </AssistantMessage>
          )}

          {!stage.hasResults && !settling && (
          <AssistantMessage>
            {documents.length > 0 ? (
              <details className="group">
                <summary className="flex min-h-12 cursor-pointer items-center text-base font-medium">
                  {documents.length === 1 ? t("conv.addedOne") : t("conv.addedMany", { n: documents.length })}
                </summary>
                <div className="mt-3">
                  <DocumentList
                    documents={documents}
                    onRemove={stage.canAddReports ? async (id) => { await api.removeDocument(caseId, id); } : undefined}
                  />
                </div>
              </details>
            ) : (
              <p>{ta("ask.addHint", {}, lang)}</p>
            )}
            {stage.canAddReports && prototype && (
              <details className="no-print rounded-xl border border-dashed p-4 text-sm" open={documents.length === 0}>
                <summary className="flex min-h-12 cursor-pointer items-center gap-2 font-medium">
                  <FlaskConical aria-hidden className="size-4" /> {"No reports handy? Try a sample case (prototype)"}
                </summary>
                <div className="mt-4 space-y-4">
                  <p className="text-muted-foreground">
                    {"This prototype can’t read real files, and should never receive real medical information. Pick a fictional sample."}
                  </p>
                  <RadioGroup value={selected} onValueChange={(v) => setScenario(v as ScenarioId)} className="grid gap-2" aria-label={t("upload.sampleCase")}>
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
                    {t("upload.sampleAdd")}
                  </Button>
                  <div className="space-y-2 border-t pt-4">
                    <p className="font-medium">{"How should the simulated review end?"}</p>
                    <RadioGroup value={simulate} onValueChange={(v) => setSimulate(v as RunOutcome | "auto")} className="flex flex-wrap gap-x-5 gap-y-2" aria-label={"Simulated outcome"}>
                      {([["auto", t("up.simSample")], ["complete", t("up.simGood")], ["partial", t("up.simGaps")], ["failed", t("up.simFail")]] as const).map(([v, l]) => (
                        <label key={v} className="flex cursor-pointer items-center gap-2"><RadioGroupItem value={v} /> {l}</label>
                      ))}
                    </RadioGroup>
                  </div>
                </div>
              </details>
            )}
          </AssistantMessage>
          )}

          {!stage.hasResults && !settling && issuesBlock}


          {notes.length > 0 && (
            <AssistantMessage>
              <ul role="alert" className="space-y-1 rounded-xl bg-uncertain-soft/70 p-4 text-base">
                {notes.map((n) => <li key={n}>{n}</li>)}
              </ul>
            </AssistantMessage>
          )}

          {/* The review starts by itself when the case is sent. This quiet line is only for a case that has not started
              (no credits at the time, or reports added later). */}
          {stage.canReview && (
            <p className="text-base text-muted-foreground" data-testid="start-again">
              {ta("ask.startReview", {}, lang)}{" "}
              <button type="button" onClick={review} disabled={busy} className="inline-flex min-h-12 items-center font-medium text-primary underline underline-offset-4 disabled:opacity-60">
                {ta("ask.startButton", {}, lang)}
              </button>
            </p>
          )}

          {stage.reviewing && (
            <AssistantMessage>
              <ReviewWait progress={run.data?.progress ?? 0} startedAt={run.data?.startedAt} lang={lang} />
            </AssistantMessage>
          )}

          {stage.failed && (
            <AssistantMessage>
              <ReviewWait progress={run.data?.progress ?? 0} failed lang={lang} onRetry={retrying ? undefined : () => void tryAgain()} />
            </AssistantMessage>
          )}

          {stage.hasResults && (
            <AssistantMessage>
              <ReportMessage caseId={caseId} lang={lang} />
            </AssistantMessage>
          )}

          {chat.map((m) =>
            m.role === "user" ? (
              <UserMessage key={m.id}><p className="whitespace-pre-wrap">{m.text}</p></UserMessage>
            ) : (
              <AssistantMessage key={m.id}>
                <div
                  role={m.kind === "urgent" ? "alert" : undefined}
                  data-kind={m.kind}
                  className={cn(m.kind === "urgent" && "space-y-2 rounded-xl border border-urgent/50 bg-urgent-soft p-4")}
                >
                  {m.kind === "urgent" && <ShieldAlert aria-hidden className="size-5 text-urgent" />}
                  <p className="whitespace-pre-wrap">{m.text}</p>
                </div>
                {m.section && SECTION_LABEL[m.section] && FALLBACK_PATH[m.section as CaseSection] && (
                  <Link href={caseHref(caseId, FALLBACK_PATH[m.section as CaseSection]!)} className="inline-flex min-h-12 items-center text-sm font-medium text-primary underline underline-offset-4">
                    {ta("ask.fromCase", {}, lang)}: {tc(SECTION_LABEL[m.section]!, {}, lang)}
                  </Link>
                )}
                {m.sources.length > 0 && (
                  <p className="text-sm text-muted-foreground">{tc("chat.background", { titles: m.sources.map((s) => s.title).join(", ") }, lang)}</p>
                )}
              </AssistantMessage>
            ),
          )}

          {pending && (
            <>
              <UserMessage><p className="whitespace-pre-wrap">{pending}</p></UserMessage>
              <AssistantMessage>
                <p role="status" className="text-muted-foreground">{ta("ask.thinking", {}, lang)}</p>
              </AssistantMessage>
            </>
          )}

          {local.map((l) => (
            <AssistantMessage key={l.id}>
              <p role="status">{l.text}</p>
              {l.href && (
                <Link href={l.href} className="inline-flex min-h-12 items-center font-medium text-primary underline underline-offset-4">{l.hrefLabel}</Link>
              )}
            </AssistantMessage>
          ))}
        </Thread>

        <details className="no-print text-sm">
          <summary className="flex min-h-12 cursor-pointer items-center text-muted-foreground hover:text-foreground">{t("conv.more")}</summary>
          <div className="mt-2 space-y-3">
            {stage.hasResults && issuesNote}
            {stage.hasResults && (
              <p>
                <Link href={caseHref(caseId, "/second-opinion")} className="inline-flex min-h-12 items-center text-primary underline underline-offset-4" data-testid="second-opinion-link">
                  {t("tab.secondOpinion")}
                </Link>
              </p>
            )}
            <p>
              <Link href={caseHref(caseId, "/documents")} className="inline-flex min-h-12 items-center text-primary underline underline-offset-4">{t("conv.yourReports", { n: documents.length })}</Link>
            </p>
            <Button variant="outline" size="sm" onClick={() => setConfirmDelete(true)}>{t("conv.delete")}</Button>
          </div>
        </details>
        <div ref={tail} className="scroll-mb-44" />
      </div>

      <div className="sticky bottom-0 z-20 -mx-5 bg-gradient-to-t from-background via-background to-transparent px-5 pb-[max(0.75rem,env(safe-area-inset-bottom))] pt-6 sm:bottom-10 sm:pb-3">
        {stage.hasResults && remaining !== null && (
          <p data-testid="chat-left" className="bg-background pb-1 text-center text-sm text-muted-foreground">{ta("ask.questionsLeft", { n: remaining }, lang)}</p>
        )}
        <TestVersionBanner className="mb-2" />
        <Composer
          value={draft}
          onChange={setDraft}
          onSend={send}
          busy={busy}
          canSendEmpty
          label={t("conv.message")}
          placeholder={ta("composer.reply", {}, lang)}
          onFiles={stage.canAddReports ? addFiles : undefined}
          files={staged}
          onRemoveFile={(i) => setStaged((prev) => prev.filter((_, j) => j !== i))}
          errors={fileErrors}
        />
      </div>

      <Dialog open={confirmDelete} onOpenChange={setConfirmDelete}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle className="text-xl">{t("conv.deleteQ")}</DialogTitle>
            <DialogDescription>{t("conv.deleteBody")}</DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button variant="outline" onClick={() => setConfirmDelete(false)}>{t("conv.keep")}</Button>
            <Button variant="destructive" onClick={async () => { await api.deleteCase(caseId); router.push("/home"); }}>{t("conv.deleteAll")}</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
