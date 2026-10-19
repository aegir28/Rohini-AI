"use client";

/* The page picture comes from a short-lived signed address, not from Next's image pipeline. */
/* eslint-disable @next/next/no-img-element */
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Check, CircleAlert, EyeOff, Pencil, X } from "lucide-react";
import { ReanalyseDialog } from "@/components/report/reanalyse";
import { ErrorState, LoadingState } from "@/components/medical/states";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import type { EvidenceDocument, EvidenceLine, EvidenceMark, EvidenceReviewState } from "@/domain/types";
import { useCase, useEvidenceReview } from "@/features/case/hooks";
import {
  boxStyle,
  clarityWords,
  documentMessage,
  markWords,
  optimisticState,
  parseLineForm,
  reviewFailure,
  statusWords,
  stepIndex,
  type LineForm,
} from "@/features/evidence/logic";
import { setEvidenceLanguage, te as t } from "@/i18n/evidence-text";
import { api } from "@/lib/api";
import { MARK_TYPES } from "@/lib/api/http/evidence";
import { cn } from "@/lib/utils";

type Item = { kind: "line"; data: EvidenceLine } | { kind: "mark"; data: EvidenceMark };
type Overrides = Record<string, EvidenceReviewState>;

const BORDER: Record<string, string> = {
  unreviewed: "border-amber-500 bg-amber-400/15",
  confirmed: "border-emerald-600 bg-emerald-500/15",
  corrected: "border-sky-600 border-4 bg-sky-500/15",
  rejected: "border-rose-600 border-dashed bg-rose-500/10",
};

/** The printed lines and markings seen on a person's own prescription, with their review of each (confirm / correct / reject). */
export function EvidenceReview({ caseId }: { caseId: string }) {
  const q = useEvidenceReview(caseId);
  // The case's report language (English, Hindi or Hinglish) also words this screen; English when unknown.
  setEvidenceLanguage(useCase(caseId).data?.reportLanguage);
  const [reanalyse, setReanalyse] = useState(false);
  const [changedLines, setChangedLines] = useState(false);

  if (q.status === "loading" && !q.data) return <LoadingState rows={2} />;
  if (q.status === "error" && !q.data) {
    return <ErrorState title={t("evidence.title")} body={t("evidence.loadFailed")} onRetry={q.reload} />;
  }
  const data = q.data;
  return (
    <Card data-testid="evidence-review">
      <CardHeader>
        <CardTitle>{t("evidence.title")}</CardTitle>
        <CardDescription>{t("evidence.intro")}</CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-6">
        {!data || data.state === "not_present" || data.documents.length === 0 ? (
          <p className="text-sm text-muted-foreground" data-testid="evidence-none">
            {t("evidence.none")}
          </p>
        ) : (
          data.documents.map((doc) => (
            <DocumentEvidenceView
              key={doc.documentId}
              caseId={caseId}
              doc={doc}
              reload={q.reload}
              onLineChange={() => setChangedLines(true)}
            />
          ))
        )}
        {changedLines && (
          <div className="flex flex-col gap-2 rounded-lg bg-muted/40 p-3 text-sm">
            <p>{t("evidence.reanalyse.hint")}</p>
            <div>
              <Button size="sm" variant="outline" onClick={() => setReanalyse(true)}>
                {t("evidence.reanalyse.button")}
              </Button>
            </div>
          </div>
        )}
      </CardContent>
      <ReanalyseDialog caseId={caseId} open={reanalyse} onOpenChange={setReanalyse} />
    </Card>
  );
}

function DocumentEvidenceView(props: { caseId: string; doc: EvidenceDocument; reload: () => void; onLineChange: () => void }) {
  const { doc } = props;
  const message = documentMessage(doc);
  const hasPages = doc.pages.length > 0;
  return (
    <section aria-label={t("evidence.pageLabel", { page: 1 })} className="flex flex-col gap-3" data-state={doc.state}>
      {message && (
        <Alert data-testid="evidence-message">
          {doc.state === "unreadable" ? <EyeOff aria-hidden /> : <CircleAlert aria-hidden />}
          <AlertDescription>{message}</AlertDescription>
        </Alert>
      )}
      {hasPages && doc.pages.map((page) => <PageView key={page.page} {...props} page={page} />)}
      {doc.notes.length > 0 && (
        <div className="rounded-lg bg-muted/40 p-3 text-sm">
          <p className="font-medium">{t("evidence.notes")}</p>
          <ul className="list-disc pl-5">
            {doc.notes.map((n) => (
              <li key={n.annotationId}>{n.text}</li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}

function PageView({
  caseId,
  doc,
  page,
  reload,
  onLineChange,
}: {
  caseId: string;
  doc: EvidenceDocument;
  page: EvidenceDocument["pages"][number];
  reload: () => void;
  onLineChange: () => void;
}) {
  const [url, setUrl] = useState<string | null | undefined>(undefined); // undefined = loading, null = failed
  const [attempt, setAttempt] = useState(0);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [overrides, setOverrides] = useState<Overrides>({});
  const refs = useRef<Record<string, HTMLButtonElement | null>>({});

  useEffect(() => {
    let alive = true;
    api
      .getDocumentViewUrl(caseId, doc.documentId)
      .then((u) => alive && setUrl(u))
      .catch(() => alive && setUrl(null));
    return () => {
      alive = false;
    };
  }, [caseId, doc.documentId, attempt]);

  const items: Item[] = useMemo(
    () => [...page.lines.map((data) => ({ kind: "line" as const, data })), ...page.marks.map((data) => ({ kind: "mark" as const, data }))],
    [page],
  );
  const stateOf = (item: Item): EvidenceReviewState => overrides[item.data.id] ?? item.data.review;
  const selected = items.find((i) => i.data.id === selectedId) ?? null;

  const move = (index: number, key: string) => {
    const next = stepIndex(index, items.length, key);
    if (next === null) return false;
    refs.current[items[next].data.id]?.focus();
    return true;
  };

  return (
    <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_20rem]">
      <div className="flex flex-col gap-2">
        <div
          className="relative overflow-hidden rounded-xl border bg-muted/20"
          style={{ aspectRatio: `${page.width} / ${page.height}` }}
          data-testid="evidence-page"
        >
          {url ? (
            <img
              src={url}
              alt={t("evidence.pageLabel", { page: page.page })}
              className="absolute inset-0 size-full object-fill"
              onError={() => setUrl(null)}
            />
          ) : (
            <div className="absolute inset-0 grid place-items-center gap-2 p-4 text-center text-sm text-muted-foreground">
              {url === undefined ? (
                <span>{t("evidence.image.loading")}</span>
              ) : (
                <div className="flex flex-col items-center gap-2">
                  <span>{t("evidence.image.failed")}</span>
                  <Button size="sm" variant="outline" onClick={() => (setUrl(undefined), setAttempt((n) => n + 1))}>
                    {t("evidence.image.retry")}
                  </Button>
                </div>
              )}
            </div>
          )}
          {items.map((item, index) => {
            const st = stateOf(item);
            const label =
              item.kind === "line"
                ? `${t("evidence.kind.line")}: ${item.data.text}`
                : `${t("evidence.kind.mark")}: ${markWords(item.data.markType)}`;
            return (
              <button
                key={item.data.id}
                ref={(el) => {
                  refs.current[item.data.id] = el;
                }}
                type="button"
                data-testid={`overlay-${item.data.id}`}
                aria-label={`${label}. ${clarityWords(item.data.clarity)}. ${statusWords(st.status)}.`}
                aria-pressed={selectedId === item.data.id}
                onClick={() => setSelectedId(item.data.id)}
                onKeyDown={(e) => {
                  if (e.key === "Escape") setSelectedId(null);
                  else if (move(index, e.key)) e.preventDefault();
                }}
                className={cn(
                  "absolute min-h-6 min-w-6 rounded-sm border-2 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring",
                  BORDER[st.status],
                  selectedId === item.data.id && "ring-2 ring-primary",
                  item.kind === "mark" && "rounded-full",
                )}
                style={boxStyle(item.data.box)}
              />
            );
          })}
        </div>
        <p className="text-xs text-muted-foreground">{t("evidence.pageLabel", { page: page.page })}</p>
      </div>

      <div>
        {selected ? (
          <ItemPanel
            key={selected.data.id}
            caseId={caseId}
            docId={doc.documentId}
            item={selected}
            state={stateOf(selected)}
            lineText={selected.kind === "mark" && selected.data.lineId ? page.lines.find((l) => l.id === selected.data.lineId)?.text : undefined}
            setOverride={(id, st) =>
              setOverrides((prev) => {
                const next = { ...prev };
                if (st) next[id] = st;
                else delete next[id];
                return next;
              })
            }
            reload={reload}
            onClose={() => setSelectedId(null)}
            onLineChange={onLineChange}
          />
        ) : (
          <p className="text-sm text-muted-foreground">{t("evidence.pick")}</p>
        )}
      </div>
    </div>
  );
}

const EMPTY: LineForm = { medicine: "", strength: "", frequency: "", days: "" };

function ItemPanel({
  caseId,
  docId,
  item,
  state,
  lineText,
  setOverride,
  reload,
  onClose,
  onLineChange,
}: {
  caseId: string;
  docId: string;
  item: Item;
  state: EvidenceReviewState;
  lineText?: string;
  setOverride: (id: string, st: EvidenceReviewState | null) => void;
  reload: () => void;
  onClose: () => void;
  onLineChange: () => void;
}) {
  const [pending, setPending] = useState(false);
  const [editing, setEditing] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const [form, setForm] = useState<LineForm>(EMPTY);
  const [markType, setMarkType] = useState<string>(item.kind === "mark" ? item.data.markType : "unknown");
  const [errors, setErrors] = useState<Partial<Record<keyof LineForm | "form", string>>>({});
  const id = item.data.id;
  // The version the server last confirmed: what the next decision must be based on (not the optimistic one).
  const serverVersion = item.data.review.version;

  const decide = useCallback(
    async (action: "confirm" | "correct" | "reject", corrected?: Record<string, unknown>) => {
      if (pending) return;
      setPending(true);
      setProblem(null);
      setOverride(id, optimisticState(state, action, corrected));
      try {
        const done = await api.reviewEvidenceItem(caseId, docId, id, {
          itemKind: item.kind,
          action,
          expectedVersion: serverVersion,
          corrected,
        });
        setOverride(id, done.review);
        setEditing(false);
        if (item.kind === "line" && action !== "confirm") onLineChange();
        reload();
      } catch (e) {
        setOverride(id, null); // roll back to what the server last said
        const failure = reviewFailure(e);
        setProblem(failure.message);
        if (failure.kind === "conflict") reload();
      } finally {
        setPending(false);
      }
    },
    [pending, setOverride, id, state, caseId, docId, item.kind, serverVersion, onLineChange, reload],
  );

  const save = () => {
    if (item.kind === "mark") return void decide("correct", { annotation_type: markType });
    const parsed = parseLineForm(form);
    if (!parsed.ok) return setErrors(parsed.errors);
    setErrors({});
    void decide("correct", parsed.value);
  };

  const isLine = item.kind === "line";
  return (
    <div
      role="region"
      aria-label={isLine ? t("evidence.kind.line") : t("evidence.kind.mark")}
      data-testid="evidence-panel"
      className="fixed inset-x-0 bottom-0 z-40 max-h-[75vh] overflow-y-auto rounded-t-2xl border bg-background p-4 shadow-lg lg:static lg:z-auto lg:max-h-none lg:rounded-xl lg:shadow-none"
    >
      <div className="flex items-start justify-between gap-2">
        <div>
          <p className="text-sm font-medium">{isLine ? t("evidence.kind.line") : `${t("evidence.kind.mark")} · ${markWords(item.data.markType)}`}</p>
          <div className="mt-1 flex flex-wrap gap-2">
            <Badge variant="outline">{clarityWords(item.data.clarity)}</Badge>
            <Badge variant="secondary" data-testid="evidence-status">
              {statusWords(state.status)}
            </Badge>
          </div>
        </div>
        <Button size="sm" variant="ghost" className="lg:hidden" onClick={onClose}>
          {t("evidence.closePanel")}
        </Button>
      </div>

      <div className="mt-3 flex flex-col gap-3 text-sm">
        {isLine ? (
          <p className="rounded-lg bg-muted/40 p-3">{(item.data as EvidenceLine).text}</p>
        ) : (
          <>
            <p>{lineText ? t("evidence.mark.nextTo", { line: lineText }) : t("evidence.mark.unlinked")}</p>
            <Alert>
              <CircleAlert aria-hidden />
              <AlertTitle className="sr-only">{t("evidence.kind.mark")}</AlertTitle>
              <AlertDescription>{t("evidence.mark.note")}</AlertDescription>
            </Alert>
          </>
        )}

        {editing ? (
          <form
            className="flex flex-col gap-2"
            onSubmit={(e) => {
              e.preventDefault();
              save();
            }}
          >
            {isLine ? (
              (
                [
                  ["medicine", "evidence.field.medicine"],
                  ["strength", "evidence.field.strength"],
                  ["frequency", "evidence.field.frequency"],
                  ["days", "evidence.field.days"],
                ] as const
              ).map(([field, label]) => (
                <label key={field} className="grid gap-1">
                  <span>{t(label)}</span>
                  <input
                    className="h-10 rounded-lg border bg-background px-3"
                    value={form[field]}
                    inputMode={field === "days" ? "numeric" : undefined}
                    aria-invalid={!!errors[field]}
                    onChange={(e) => setForm((f) => ({ ...f, [field]: e.target.value }))}
                  />
                  {errors[field] && (
                    <span role="alert" className="text-destructive">
                      {errors[field]}
                    </span>
                  )}
                </label>
              ))
            ) : (
              <label className="grid gap-1">
                <span>{t("evidence.field.markType")}</span>
                <select className="h-10 rounded-lg border bg-background px-3" value={markType} onChange={(e) => setMarkType(e.target.value)}>
                  {MARK_TYPES.map((m) => (
                    <option key={m} value={m}>
                      {markWords(m)}
                    </option>
                  ))}
                </select>
              </label>
            )}
            {errors.form && (
              <span role="alert" className="text-destructive">
                {errors.form}
              </span>
            )}
            <div className="flex gap-2">
              <Button type="submit" size="sm" disabled={pending}>
                {pending ? t("evidence.saving") : t("evidence.save")}
              </Button>
              <Button type="button" size="sm" variant="ghost" disabled={pending} onClick={() => setEditing(false)}>
                {t("evidence.cancel")}
              </Button>
            </div>
          </form>
        ) : (
          <div className="grid gap-2">
            <Button size="sm" variant={state.status === "confirmed" ? "default" : "outline"} disabled={pending} onClick={() => void decide("confirm")}>
              <Check data-icon="inline-start" />
              {t(isLine ? "evidence.confirm.line" : "evidence.confirm.mark")}
            </Button>
            <Button size="sm" variant={state.status === "corrected" ? "default" : "outline"} disabled={pending} onClick={() => setEditing(true)}>
              <Pencil data-icon="inline-start" />
              {t("evidence.correct")}
            </Button>
            <Button size="sm" variant={state.status === "rejected" ? "destructive" : "outline"} disabled={pending} onClick={() => void decide("reject")}>
              <X data-icon="inline-start" />
              {t(isLine ? "evidence.reject.line" : "evidence.reject.mark")}
            </Button>
          </div>
        )}
        {problem && (
          <p role="alert" className="text-destructive" data-testid="evidence-problem">
            {problem}
          </p>
        )}
      </div>
    </div>
  );
}
