"use client";

import { useState } from "react";
import Link from "next/link";
import { ArrowRight, FileText, Loader2 } from "lucide-react";
import { RunProgress } from "@/components/medical/run-progress";
import { ProgressiveReport } from "@/components/medical/progressive-report";
import { Dashboard } from "@/components/dashboard/dashboard";
import { useCase, useCaseReport, useRun } from "@/features/case/hooks";
import { UploadDropzone, DocumentList, type FileCheck } from "@/components/case/documents";
import { LanguagePicker } from "@/components/case/language-picker";
import { UrgentCareScreen } from "@/components/case/urgent-care-screen";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import type { ReportLanguage, SafetyCheckResult, Sex } from "@/domain/types";
import { api } from "@/lib/api";
import { apiErrorText, urgentFromError } from "@/lib/api/error-text";
import { prototype } from "@/lib/prototype";
import { useCases, useDocuments } from "@/features/case/hooks";
import { INTENTS, RED_FLAGS } from "@/lib/chat/intake";
import { SEX_REQUIRED_MESSAGE, SexPicker } from "@/components/chat/sex-picker";
import { caseHref } from "@/lib/case-routes";
import { t, tr } from "@/i18n";

export default function NewCasePage() {
  const cases = useCases();
  const [caseId, setCaseId] = useState<string | null>(null);
  const [reviewing, setReviewing] = useState(false);
  const docs = useDocuments(caseId ?? "");
  const activeCase = useCase(caseId ?? "");
  const run = useRun(activeCase.data?.runId);
  const caseReport = useCaseReport(caseId ?? "");
  const [intent, setIntent] = useState<string>(INTENTS[0] ?? "My case");
  const [story, setStory] = useState("");
  const [age, setAge] = useState("");
  const [sex, setSex] = useState<Sex | null>(null);
  const [language, setLanguage] = useState<ReportLanguage>("en");
  const [consent, setConsent] = useState(false);
  const [errors, setErrors] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [urgent, setUrgent] = useState<SafetyCheckResult | null>(null);
  const [flags, setFlags] = useState<string[]>([]);

  if (urgent) return <UrgentCareScreen result={urgent} />;
  const documents = docs.data ?? [];
  const showUpload = Boolean(caseId);

  const addFiles = async ({ valid, errors: fileErrors }: FileCheck) => {
    setErrors(fileErrors);
    if (!caseId || !valid.length) return;
    setBusy(true);
    const failed: string[] = [];
    for (const file of valid) {
      try { await api.uploadDocument(caseId, { name: file.name, sizeKb: Math.max(1, Math.round(file.size / 1024)), blob: file }); }
      catch (e) { failed.push(apiErrorText(e, `${file.name} could not be added.`)); }
    }
    setErrors((current) => [...current, ...failed]);
    setBusy(false);
  };

  const startReview = async () => {
    const ageYears = Number(age);
    if (story.trim().length < 8) return setErrors([t("new.errTell")]);
    if (!Number.isFinite(ageYears) || ageYears < 1 || ageYears > 120) return setErrors([t("new.errAge")]);
    if (!sex) return setErrors([tr(SEX_REQUIRED_MESSAGE)]);
    if (!consent) return setErrors([t("new.errConsent")]);
    setBusy(true); setErrors([]);
    try {
      const safety = await api.safetyCheck({ text: story, currentSymptoms: flags });
      if (safety.redFlag) { setUrgent(safety); return; }
      const created = await api.createCase({ intent, concern: story.trim(), ageYears, sex });
      await api.setReportLanguage(created.id, language);
      setCaseId(created.id);
    } catch (e) {
      const fromServer = urgentFromError(e);
      if (fromServer) setUrgent(fromServer);
      else setErrors([apiErrorText(e, t("new.errSave"))]);
    }
    finally { setBusy(false); }
  };

  const beginAnalysis = async () => {
    if (!caseId || documents.length === 0) return;
    setBusy(true); setErrors([]);
    try { await api.startAnalysis(caseId); setReviewing(true); }
    catch (e) { setErrors([apiErrorText(e, t("new.startFailed"))]); }
    finally { setBusy(false); }
  };

  if (reviewing && caseId) {
    const finished = run.data?.status === "complete" || run.data?.status === "partial";
    return <main className="mx-auto max-w-4xl space-y-8"><div><p className="text-sm font-medium text-primary">{t("new.inProgress")}</p><h1 className="mt-2 text-3xl tracking-tight sm:text-5xl">{t("new.reading")}</h1><p className="mt-3 text-muted-foreground">{t("new.becomesReport")}</p></div>{run.data && !finished && <><RunProgress run={run.data} /><ProgressiveReport runId={run.data.id} caseId={caseId} /></>}{finished && caseReport.data && <Dashboard report={caseReport.data} caseId={caseId} />}</main>;
  }

  return <main className="mx-auto max-w-3xl">
    <div className="mb-8 flex items-center justify-between gap-4">
      <div><p className="text-sm font-medium text-primary">{t("new.kicker")}</p><h1 className="mt-2 text-3xl tracking-tight sm:text-5xl">{t("new.startWith")}</h1></div>
      <Link href="/cases" className="text-sm text-muted-foreground hover:text-foreground">{t("new.past")}</Link>
    </div>
    {!showUpload ? <section className="grid gap-8 rounded-3xl border bg-card p-5 shadow-sm sm:p-8" aria-labelledby="start-review">
      <div className="grid gap-3"><Label htmlFor="story" className="text-lg">{t("new.tell")}</Label><Textarea id="story" value={story} onChange={(e) => setStory(e.target.value)} placeholder={t("new.storyHint")} className="min-h-36 rounded-2xl text-base" autoFocus /></div>
      <div className="grid gap-5 sm:grid-cols-[1fr_auto]"><div className="grid gap-2"><Label htmlFor="age">{t("new.age")}</Label><Input id="age" type="number" min="1" max="120" value={age} onChange={(e) => setAge(e.target.value)} placeholder="e.g. 52" /></div><SexPicker value={sex} onChange={setSex} /></div>
      <fieldset className="grid gap-3"><legend className="text-sm font-medium">{t("new.about")}</legend><div className="flex flex-wrap gap-2">{INTENTS.slice(0, 5).map((item) => <button key={item} type="button" onClick={() => setIntent(item)} className={`rounded-full border px-4 py-2 text-sm ${intent === item ? "border-primary bg-accent" : "bg-background"}`}>{tr(item)}</button>)}</div></fieldset>
      <div className="grid gap-3"><LanguagePicker value={language} onChange={setLanguage} /><label className="flex items-start gap-3 text-sm text-muted-foreground"><Checkbox checked={consent} onCheckedChange={(value) => setConsent(value === true)} className="mt-0.5" />{t("new.consent")}</label></div>
      <div className="grid gap-3"><p className="text-sm font-medium">{t("new.safety")}</p><div className="flex flex-wrap gap-2">{RED_FLAGS.slice(0, 4).map((flag) => <label key={flag.id} className="flex items-center gap-2 rounded-full border px-3 py-2 text-sm"><Checkbox checked={flags.includes(flag.id)} onCheckedChange={(value) => setFlags((current) => value ? [...current, flag.id] : current.filter((id) => id !== flag.id))} />{tr(flag.label)}</label>)}</div></div>
      {errors.length > 0 && <p role="alert" className="rounded-xl bg-destructive/10 p-3 text-sm text-destructive">{errors[0]}</p>}
      <Button size="lg" onClick={startReview} disabled={busy} className="h-14 rounded-2xl text-base">{busy ? <Loader2 className="animate-spin" data-icon="inline-start" /> : null}{t("new.start")} <ArrowRight data-icon="inline-end" /></Button>
    </section> : <section className="grid gap-7" aria-labelledby="add-documents"><div><p className="text-sm font-medium text-primary">{t("new.started")}</p><h2 className="mt-2 text-3xl">{t("new.addDocs")}</h2><p className="mt-2 text-muted-foreground">{t("new.addDocsHelp")}</p></div><UploadDropzone onFiles={addFiles} busy={busy} />{prototype && (<p className="text-sm text-muted-foreground">{"Demo mode: uploaded documents are used only for this review."}</p>)}{documents.length > 0 && <DocumentList documents={documents} onRemove={(id) => caseId ? api.removeDocument(caseId, id) : Promise.resolve()} />}{errors.length > 0 && <p role="alert" className="rounded-xl bg-destructive/10 p-3 text-sm text-destructive">{errors[0]}</p>}<Button size="lg" onClick={beginAnalysis} disabled={busy || documents.length === 0} className="h-14 rounded-2xl text-base">{busy ? <Loader2 className="animate-spin" data-icon="inline-start" /> : null}{t("upload.review")} <ArrowRight data-icon="inline-end" /></Button></section>}
    {!showUpload && cases.data && cases.data.length > 0 && <section className="mt-12" aria-labelledby="recent-reviews"><div className="mb-4 flex items-center justify-between"><h2 id="recent-reviews" className="text-xl">{t("new.recent")}</h2><FileText className="text-muted-foreground" /></div><div className="divide-y rounded-2xl border bg-card">{cases.data.slice(0, 3).map((item) => <Link key={item.id} href={caseHref(item.id, "/report")} className="flex items-center justify-between gap-4 p-4 hover:bg-accent/40"><span className="truncate">{item.title}</span><ArrowRight className="text-muted-foreground" data-icon="inline-end" /></Link>)}</div></section>}
  </main>;
}
