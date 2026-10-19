"use client";

import { SexPicker } from "./sex-picker";
import { useEffect, useId, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowRight, Check, LoaderCircle } from "lucide-react";
import { type FileCheck } from "@/components/case/documents";
import { UrgentCareScreen } from "@/components/case/urgent-care-screen";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { BRAND } from "@/config/brand";
import type { AgeGroup, ReportLanguage, SafetyCheckResult, Sex } from "@/domain/types";
import { detectReportLanguage, readDefaultLanguage, saveDefaultLanguage, type ReportLanguagePreference } from "@/features/settings/report-language";
import { api, ApiError } from "@/lib/api";
import { concernError, parseAge, RED_FLAGS, STARTERS } from "@/lib/chat/intake";
import { cn } from "@/lib/utils";
import { useAuth } from "@/features/auth/auth-context";
import { useCases } from "@/features/case/hooks";
import { PersonChips, personLabel } from "@/components/family/person-chips";
import { readLastPerson, saveLastPerson, usePeople } from "@/features/family/hooks";
import { useUiLang } from "@/features/family/language";
import { tf } from "@/i18n/family-text";
import { Composer } from "./composer";
import { AssistantMessage, Thread, UserMessage } from "./messages";

type Phase = "compose" | "safety" | "creating" | "uploadIssues" | "urgent";

/**
 * A new conversation. The first message is what the person wants help with. Two short cards then ask for the
 * few things the review needs (age and sex, and whether anything urgent is happening), and the case is created.
 * The safety check always runs before a case exists. Reports attached to the first message are added to the case
 * once it exists.
 */
export function ChatHome() {
  const router = useRouter();
  const { user, acceptConsent } = useAuth();
  const { data: recentCases } = useCases();
  const { data: family } = usePeople();
  const uiLang = useUiLang();
  const [pickedPerson, setPickedPerson] = useState<string | null>(null);
  const consentId = useId();
  const ids = { age: useId(), err: useId() };
  const [phase, setPhase] = useState<Phase>("compose");
  const [draft, setDraft] = useState("");
  const [intent, setIntent] = useState("");
  const [story, setStory] = useState("");
  const [staged, setStaged] = useState<File[]>([]);
  const [fileErrors, setFileErrors] = useState<string[]>([]);
  const [age, setAge] = useState(user?.patientAgeYears?.toString() ?? "");
  const [ageMonths, setAgeMonths] = useState(user?.patientAgeMonths?.toString() ?? "");
  const [ageGroup, setAgeGroup] = useState<AgeGroup>((user?.patientAgeGroup as AgeGroup) ?? "unknown");
  const [typedSex, setSex] = useState<Sex | null>(user?.patientSex as Sex | null);
  const [languagePreference, setLanguagePreference] = useState<ReportLanguagePreference>("auto");
  const [flags, setFlags] = useState<string[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [urgent, setUrgent] = useState<SafetyCheckResult | null>(null);
  const [caseId, setCaseId] = useState<string | null>(null);
  const [uploadProblems, setUploadProblems] = useState<string[]>([]);
  const [progress, setProgress] = useState<{ done: number; total: number } | null>(null);
  const tail = useRef<HTMLDivElement>(null);

  useEffect(() => setLanguagePreference(readDefaultLanguage()), []);

  // Keep the newest message in view, like any chat.
  useEffect(() => {
    tail.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [phase, error, progress]);

  const started = phase !== "compose";
  // The person this case is for: the one picked, else the one used last, else the owner's own entry.
  const people = family?.people ?? [];
  const person = people.find((p) => p.id === (pickedPerson ?? readLastPerson())) ?? people.find((p) => p.isSelf) ?? null;
  // A person with a known age and sex needs no age/sex typed: the case takes them from the person.
  const known = person && person.ageYears !== undefined && person.sex ? { ageYears: person.ageYears, sex: person.sex } : null;
  const ageNum = known ? known.ageYears : parseAge(age);
  const sex = known ? known.sex : typedSex;

  const pickStarter = (id: string) => {
    const s = STARTERS.find((x) => x.id === id);
    if (!s) return;
    setIntent(s.intent);
    setDraft(s.prompt);
  };

  const addFiles = ({ valid, errors }: FileCheck) => {
    setFileErrors(errors);
    if (valid.length) setStaged((prev) => [...prev, ...valid]);
  };

  const send = () => {
    if (phase !== "compose") return;
    if (!user?.consentedAt) {
      setError("Please confirm the safety notice before starting your review.");
      return;
    }
    if (ageNum === null || !sex) {
      setError("Add a valid age and sex before sending. They help Agent Jenny read the case correctly.");
      return;
    }
    const problem = concernError(draft);
    if (problem) {
      setFileErrors([problem]);
      return;
    }
    setFileErrors([]);
    setStory(draft.trim());
    setError(null);
    setPhase("safety");
  };

  const finish = async () => {
    if (phase !== "safety" || ageNum === null || !sex) return;
    const ageYears = ageNum;
    const ageMonthsNum = known ? person?.ageMonths : ageMonths === "" ? undefined : Number(ageMonths);
    if (ageMonthsNum !== undefined && (!Number.isInteger(ageMonthsNum) || ageMonthsNum < 0 || ageMonthsNum > 11)) {
      setError("Months must be a whole number from 0 to 11.");
      return;
    }
    const selectedSex = sex;
    setPhase("creating");
    setError(null);
    try {
      // The safety check runs BEFORE a case or an analysis exists.
      const result = await api.safetyCheck({ text: story, currentSymptoms: flags });
      if (result.redFlag) {
        setUrgent(result);
        setPhase("urgent");
        return;
      }
      const resolvedLanguage: ReportLanguage = languagePreference === "auto" ? detectReportLanguage(story) : languagePreference;
      const created = await api.createCase({ intent: intent || "Something else", concern: story, ageYears, ageMonths: ageMonthsNum, ageGroup: known || ageGroup === "unknown" ? undefined : ageGroup, sex: selectedSex, reportLanguage: resolvedLanguage, personId: known && person ? person.id : undefined });
      if (known && person) saveLastPerson(person.id);
      saveDefaultLanguage(languagePreference);
      setCaseId(created.id);
      const problems: string[] = [];
      setProgress({ done: 0, total: staged.length });
      for (const [i, f] of staged.entries()) {
        try {
          await api.uploadDocument(created.id, { name: f.name, sizeKb: Math.max(1, Math.round(f.size / 1024)), blob: f });
        } catch (e) {
          problems.push(e instanceof ApiError ? e.message : `“${f.name}” could not be added. You can add it again in the next step.`);
        }
        setProgress({ done: i + 1, total: staged.length });
      }
      if (problems.length) {
        setUploadProblems(problems);
        setPhase("uploadIssues");
        return;
      }
      router.push(`/cases/${created.id}`);
    } catch {
      setError("I couldn’t save this. Please try again.");
      setPhase("safety");
    }
  };

  if (phase === "urgent" && urgent) return <UrgentCareScreen result={urgent} />;

  return (
    <div className="flex min-h-[calc(100dvh-11rem)] flex-col sm:min-h-[calc(100dvh-13.75rem)]">
      <title>{`New conversation · ${BRAND.name}`}</title>

      <div className="flex-1">
        {!started ? (
          <section aria-labelledby="welcome-h" className="flex flex-col gap-5 py-6 sm:gap-6 sm:py-8">
            <div className="space-y-3 text-center sm:text-left">
              <h1 id="welcome-h" className="text-4xl leading-[1.1] sm:text-5xl">How can I help with your case?</h1>
              <p className="mx-auto max-w-xl text-lg text-muted-foreground sm:mx-0">
                Tell me what your doctor said, and add your reports. I’ll prepare a clear summary and the questions worth asking.
              </p>
            </div>
            <ul aria-label="Ways to start" className="grid gap-2.5 sm:grid-cols-2">
              {STARTERS.map((s) => (
                <li key={s.id}>
                  <button
                    type="button"
                    onClick={() => pickStarter(s.id)}
                    aria-pressed={intent === s.intent}
                    className={cn(
                      "flex h-full w-full items-center justify-between gap-3 rounded-2xl border bg-card px-5 py-4 text-left text-base transition-colors hover:border-primary/50 hover:bg-accent/40 focus-visible:outline-2 focus-visible:outline-ring",
                      intent === s.intent && "border-primary bg-accent/50",
                    )}
                  >
                    {s.label}
                    <ArrowRight aria-hidden className="size-4 shrink-0 text-muted-foreground" />
                  </button>
                </li>
              ))}
            </ul>
            {recentCases && recentCases.length > 0 && (
              <section aria-labelledby="recent-reviews-heading" className="space-y-3 pt-4">
                <h2 id="recent-reviews-heading" className="text-sm font-semibold text-muted-foreground">Your recent reviews</h2>
                <div className="grid gap-2 sm:grid-cols-3">
                  {recentCases.slice(0, 3).map((review) => (
                    <Link key={review.id} href={`/cases/${review.id}/report`} className="flex min-h-11 items-center rounded-2xl border bg-card px-4 py-3 text-left text-sm transition-colors hover:border-primary/50 hover:bg-accent/40">
                      <span className="truncate">
                        {review.title}
                        {people.length > 1 && review.personName && <span className="text-muted-foreground"> · {review.personRelation === "self" ? tf("family.me", {}, uiLang) : review.personName}</span>}
                      </span>
                    </Link>
                  ))}
                </div>
              </section>
            )}
          </section>
        ) : (
          <div className="py-6">
            <Thread>
              <UserMessage files={staged.map((f) => f.name)}>
                <p className="whitespace-pre-wrap">{story}</p>
              </UserMessage>

              {phase === "safety" && (
                <AssistantMessage>
                  <p>One safety check first. Is any of this happening to you right now?</p>
                  {phase === "safety" ? (
                    <div className="space-y-3">
                      <fieldset className="space-y-2.5">
                        <legend className="sr-only">Symptoms happening right now</legend>
                        {RED_FLAGS.map((o) => (
                          <Label
                            key={o.id}
                            className="flex cursor-pointer items-start gap-3 rounded-2xl border bg-card p-4 text-base font-normal has-data-checked:border-urgent/50 has-data-checked:bg-urgent-soft"
                          >
                            <Checkbox
                              checked={flags.includes(o.id)}
                              onCheckedChange={(v) => setFlags((p) => (v === true ? [...p, o.id] : p.filter((f) => f !== o.id)))}
                              className="mt-1"
                            />
                            <span>{o.label}</span>
                          </Label>
                        ))}
                      </fieldset>
                      {error && <p role="alert" className="text-sm font-medium text-destructive">{error}</p>}
                      <Button size="lg" className="h-12 rounded-2xl px-6" onClick={finish} disabled={phase !== "safety"}>
                        {flags.length ? "Continue" : "None of these. Continue"} <ArrowRight aria-hidden data-icon="inline-end" />
                      </Button>
                    </div>
                  ) : (
                    <p className="flex items-center gap-2 text-muted-foreground">
                      <Check aria-hidden className="size-4 text-primary" />
                      Nothing urgent
                    </p>
                  )}
                </AssistantMessage>
              )}

              {(phase === "creating" || phase === "uploadIssues") && (
                <AssistantMessage>
                  <p role="status" className="flex items-center gap-2">
                    {phase === "creating" && <LoaderCircle aria-hidden className="size-4 animate-spin motion-reduce:animate-none" />}
                    {phase === "creating"
                      ? progress && progress.total > 0
                        ? `Adding your reports (${progress.done} of ${progress.total})…`
                        : "Setting up your case…"
                      : "Your case is set up."}
                  </p>
                  {phase === "uploadIssues" && caseId && (
                    <div className="space-y-3">
                      <ul role="alert" className="space-y-1 rounded-2xl bg-uncertain-soft/70 p-4 text-sm">
                        {uploadProblems.map((p) => <li key={p}>{p}</li>)}
                      </ul>
                      <Button size="lg" className="h-12 rounded-2xl px-6" onClick={() => router.push(`/cases/${caseId}`)}>
                        Continue to my case <ArrowRight aria-hidden data-icon="inline-end" />
                      </Button>
                    </div>
                  )}
                </AssistantMessage>
              )}
            </Thread>
            <div ref={tail} className="scroll-mb-44" />
          </div>
        )}
      </div>

      {!started && (
        <div className="mt-5 border-t border-border/70 pt-5 pb-[max(0.75rem,env(safe-area-inset-bottom))] sm:mt-6 sm:pt-6">
          {!user?.consentedAt && (
            <label htmlFor={consentId} className="mx-auto mb-3 flex max-w-2xl items-start gap-3 rounded-2xl border bg-card p-4 text-sm leading-relaxed shadow-sm">
              <Checkbox id={consentId} onCheckedChange={(checked) => { if (checked) acceptConsent(); }} className="mt-0.5" />
              <span>I understand this is a demo. I will only use fictional information, never real medical records. Agent Jenny helps me prepare for a doctor conversation and is not medical advice.</span>
            </label>
          )}
          {people.length > 0 && (
            <PersonChips
              people={people}
              selectedId={person?.id ?? null}
              onSelect={(p) => { setPickedPerson(p.id); saveLastPerson(p.id); setError(null); }}
              canAdd={(family?.slotsLeft ?? 0) > 0}
              maxOthers={family?.maxOthers ?? 0}
            />
          )}
          {known && person ? (
            <p className="mx-auto mb-3 max-w-2xl rounded-2xl border bg-card/90 p-3 text-sm" data-testid="person-summary">
              {tf("family.forName", { name: personLabel(person, uiLang) }, uiLang)} · {person.ageYears !== undefined && person.ageYears < 1 && person.ageMonths !== undefined ? tf("family.ageMonthsOld", { n: person.ageMonths }, uiLang) : tf("family.ageYearsOld", { n: person.ageYears ?? 0 }, uiLang)} · {tf(`family.sex.${person.sex}`, {}, uiLang)}
            </p>
          ) : (
          <div className="mx-auto mb-3 flex max-w-2xl flex-wrap items-end gap-3 rounded-2xl border bg-card/90 p-3">
            <div className="space-y-1.5">
              <Label htmlFor={ids.age} className="text-xs">Age</Label>
              <Input id={ids.age} type="number" inputMode="numeric" min={0} max={120} value={age} onChange={(e) => setAge(e.target.value)} placeholder="Years" className="h-10 w-24" aria-describedby={ids.err} />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor={`${ids.age}-months`} className="text-xs">Months</Label>
              <Input id={`${ids.age}-months`} type="number" inputMode="numeric" min={0} max={11} value={ageMonths} onChange={(e) => setAgeMonths(e.target.value)} placeholder="0–11" className="h-10 w-20" aria-describedby={ids.err} />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor={`${ids.age}-group`} className="text-xs">Age group</Label>
              <select id={`${ids.age}-group`} value={ageGroup} onChange={(e) => setAgeGroup(e.target.value as AgeGroup)} className="h-10 rounded-xl border bg-background px-3 text-sm">
                <option value="unknown">Unknown / approximate</option>
                <option value="newborn">Newborn</option>
                <option value="infant">Infant</option>
                <option value="child">Child</option>
                <option value="adolescent">Adolescent</option>
                <option value="adult">Adult</option>
                <option value="older_adult">Older adult</option>
              </select>
            </div>
            <SexPicker value={typedSex} onChange={(v) => { setSex(v); setError(null); }} invalid={false} describedBy={ids.err} />
            <p className="basis-full text-xs text-muted-foreground">Age and sex help Agent Jenny read reports accurately. Add them before sending. Response language follows your message unless you choose an override in Settings.</p>
          </div>
          )}
          <Composer
            value={draft}
            onChange={setDraft}
            onSend={send}
            label="Describe what you would like help with"
            placeholder="What did your doctor tell you? Write in your own words…"
            onFiles={addFiles}
            files={staged}
            onRemoveFile={(i) => setStaged((prev) => prev.filter((_, j) => j !== i))}
            errors={fileErrors}
            autoFocus
          />
        </div>
      )}
    </div>
  );
}
