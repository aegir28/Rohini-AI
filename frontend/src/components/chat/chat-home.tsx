"use client";

import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { ArrowRight, Check, LoaderCircle, Pencil } from "lucide-react";
import { type FileCheck } from "@/components/case/documents";
import { UrgentCareScreen } from "@/components/case/urgent-care-screen";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Label } from "@/components/ui/label";
import { BRAND } from "@/config/brand";
import { cn } from "@/lib/utils";
import type { ReportLanguage, SafetyCheckResult, Sex } from "@/domain/types";
import { detectReportLanguage, readDefaultLanguage, saveDefaultLanguage, type ReportLanguagePreference } from "@/features/settings/report-language";
import { api, ApiError } from "@/lib/api";
import { concernError, RED_FLAGS } from "@/lib/chat/intake";
import { PersonChips } from "@/components/family/person-chips";
import { readLastPerson, saveLastPerson, usePeople } from "@/features/family/hooks";
import { useUiLang } from "@/features/family/language";
import { betaNotice } from "@/i18n/beta-text";
import { tp } from "@/i18n/profile-text";
import { EditPersonSheet } from "@/components/profile/edit-person-sheet";
import { detailsLine, isComplete } from "@/lib/profile/details";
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
  const { data: family } = usePeople();
  const uiLang = useUiLang();
  const [pickedPerson, setPickedPerson] = useState<string | null>(null);
  const [editing, setEditing] = useState(false);
  const [phase, setPhase] = useState<Phase>("compose");
  const [draft, setDraft] = useState("");
  const [story, setStory] = useState("");
  const [staged, setStaged] = useState<File[]>([]);
  const [fileErrors, setFileErrors] = useState<string[]>([]);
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
  // Age and sex are asked once (sign-up, or "+ Add"); a case takes them from the chosen person's saved details.
  const known = person && isComplete(person) ? { ageYears: person.ageYears as number, ageMonths: person.ageMonths, sex: person.sex as Sex } : null;

  const addFiles = ({ valid, errors }: FileCheck) => {
    setFileErrors(errors);
    if (valid.length) setStaged((prev) => [...prev, ...valid]);
  };

  const send = () => {
    if (phase !== "compose") return;
    if (!known) {
      setError(tp("profile.needDetails", {}, uiLang));
      setEditing(true);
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
    if (phase !== "safety" || !known || !person) return;
    const ageYears = known.ageYears;
    const ageMonthsNum = known.ageYears < 2 ? known.ageMonths : undefined;
    const selectedSex = known.sex;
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
      const created = await api.createCase({ intent: "Something else", concern: story, ageYears, ageMonths: ageMonthsNum, sex: selectedSex, reportLanguage: resolvedLanguage, personId: person.id });
      saveLastPerson(person.id);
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
    <div className={cn("flex flex-col", started ? "min-h-[calc(100dvh-9rem)]" : "min-h-[calc(100dvh-8rem)] justify-center")}>
      <title>{`New conversation · ${BRAND.name}`}</title>

      <div className={started ? "flex-1" : undefined}>
        {!started ? (
          <div className="px-2 pb-6 pt-10 text-center sm:pt-16">
            <h1 id="welcome-h" className="text-3xl leading-tight sm:text-4xl">What would you like to understand?</h1>
            <p className="mt-2 text-xs text-muted-foreground" data-testid="beta-notice">{betaNotice(uiLang)}</p>
          </div>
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

      {person && <EditPersonSheet person={person} open={editing} onOpenChange={setEditing} />}

      {!started && (
        <div className="pb-[max(0.75rem,env(safe-area-inset-bottom))]">
          {people.length > 0 && (
            <PersonChips
              people={people}
              selectedId={person?.id ?? null}
              onSelect={(p) => { setPickedPerson(p.id); saveLastPerson(p.id); setError(null); }}
              canAdd={(family?.slotsLeft ?? 0) > 0}
              maxOthers={family?.maxOthers ?? 0}
            />
          )}
          {person && (
            <div className="mx-auto mb-3 flex max-w-2xl items-center gap-2 text-sm text-muted-foreground" data-testid="person-summary">
              <span>{detailsLine(person, uiLang)}</span>
              <button
                type="button"
                onClick={() => setEditing(true)}
                aria-label={tp("profile.line.edit", {}, uiLang)}
                className="inline-flex size-8 items-center justify-center rounded-full hover:bg-secondary hover:text-foreground focus-visible:outline-2 focus-visible:outline-ring"
              >
                <Pencil aria-hidden className="size-4" />
              </button>
            </div>
          )}
          {error && <p role="alert" className="mx-auto mb-3 max-w-2xl text-sm font-medium text-destructive">{error}</p>}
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
