"use client";

import { TestVersionBanner } from "@/components/app/test-version-notice";
import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { ArrowRight, LoaderCircle } from "lucide-react";
import { SafetyCard } from "@/components/app/safety-card";
import { type FileCheck } from "@/components/case/documents";
import { Button } from "@/components/ui/button";
import { BRAND } from "@/config/brand";
import { cn } from "@/lib/utils";
import type { ReportLanguage, SafetyCheckResult, Sex } from "@/domain/types";
import { useAuth } from "@/features/auth/auth-context";
import { detectReportLanguage, readDefaultLanguage, saveDefaultLanguage, type ReportLanguagePreference } from "@/features/settings/report-language";
import { useDraft } from "@/lib/use-draft";
import { afterStart } from "@/features/credits/hooks";
import { offerPushAfterFirstReview } from "@/features/push/push";
import { api } from "@/lib/api";
import { apiErrorText, urgentFromError } from "@/lib/api/error-text";
import { ageDiffers, concernError, statedAge } from "@/lib/chat/intake";
import { PersonPicker } from "@/components/family/person-picker";
import { readLastPerson, saveLastPerson, usePeople } from "@/features/family/hooks";
import { useUiLang } from "@/features/family/language";
import { greeting, ta } from "@/i18n/app-text";
import { tp } from "@/i18n/profile-text";
import { EditPersonSheet } from "@/components/profile/edit-person-sheet";
import { isComplete } from "@/lib/profile/details";
import { Composer } from "./composer";
import { AssistantMessage, Thread, UserMessage } from "./messages";
import { caseHref } from "@/lib/case-routes";

type Phase = "compose" | "safety" | "creating" | "uploadIssues";

const CHIPS = [
  { label: "chip.1", text: "chip.1.text" },
  { label: "chip.2", text: "chip.2.text" },
  { label: "chip.3", text: "chip.3.text" },
] as const;

/**
 * A new case: an empty page that asks one question. Send is the start. One tap checks the words for danger signs, creates
 * the case, adds the reports and starts the review. If danger signs are mentioned, a calm card offers 112 / 108 and
 * "Continue anyway", and nothing is sent until the person chooses.
 */
export function ChatHome() {
  const router = useRouter();
  const { user } = useAuth();
  const { data: family } = usePeople();
  const uiLang = useUiLang();
  const [hour, setHour] = useState<number | null>(null);
  const [pickedPerson, setPickedPerson] = useState<string | null>(null);
  const [editing, setEditing] = useState(false);
  const [phase, setPhase] = useState<Phase>("compose");
  const [draft, setDraft] = useDraft("new");
  const [story, setStory] = useState("");
  const [staged, setStaged] = useState<File[]>([]);
  const [fileErrors, setFileErrors] = useState<string[]>([]);
  const [languagePreference, setLanguagePreference] = useState<ReportLanguagePreference>("auto");
  const [error, setError] = useState<string | null>(null);
  const [urgent, setUrgent] = useState<SafetyCheckResult | null>(null);
  const [caseId, setCaseId] = useState<string | null>(null);
  const [ageChoice, setAgeChoice] = useState<"text" | "saved" | null>(null);
  const [uploadProblems, setUploadProblems] = useState<string[]>([]);
  const [progress, setProgress] = useState<{ done: number; total: number } | null>(null);
  const tail = useRef<HTMLDivElement>(null);
  const box = useRef<HTMLDivElement>(null);

  useEffect(() => setLanguagePreference(readDefaultLanguage()), []);
  // The greeting follows the clock, read after mount so the first paint matches the saved page.
  useEffect(() => setHour(new Date().getHours()), []);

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

  // An age written in the story that is not the saved one: ask which to use, so a case is never reviewed for the wrong age.
  const stated = statedAge(draft);
  const mismatch = known && ageDiffers(stated, known.ageYears) ? { text: stated, saved: known.ageYears } : null;
  useEffect(() => setAgeChoice(null), [stated]);

  const addFiles = ({ valid, errors }: FileCheck) => {
    setFileErrors(errors);
    if (valid.length) setStaged((prev) => [...prev, ...valid]);
  };

  /** Create the case, add the reports and start the review. `knownSafe` is true once the person chose to continue. */
  const run = async (text: string, knownSafe: boolean) => {
    if (!known || !person) return;
    const written = statedAge(text);
    const useWritten = ageChoice === "text" && written !== null && ageDiffers(written, known.ageYears);
    const ageYears = useWritten ? written : known.ageYears;
    const ageMonthsNum = !useWritten && known.ageYears < 2 ? known.ageMonths : undefined;
    const selectedSex = known.sex;
    setPhase("creating");
    setError(null);
    try {
      // The safety check runs BEFORE a case or an analysis exists.
      if (!knownSafe) {
        const result = await api.safetyCheck({ text, currentSymptoms: [] });
        if (result.redFlag) {
          setUrgent(result);
          setPhase("safety");
          return;
        }
      }
      const resolvedLanguage: ReportLanguage = languagePreference === "auto" ? detectReportLanguage(text) : languagePreference;
      const created = await api.createCase({ intent: "Something else", concern: text, ageYears, ageMonths: ageMonthsNum, sex: selectedSex, reportLanguage: resolvedLanguage, personId: person.id });
      saveLastPerson(person.id);
      saveDefaultLanguage(languagePreference);
      setCaseId(created.id);
      setDraft(""); // the text is saved in the case now; the saved copy is no longer needed
      const problems: string[] = [];
      setProgress({ done: 0, total: staged.length });
      for (const [i, f] of staged.entries()) {
        try {
          await api.uploadDocument(created.id, { name: f.name, sizeKb: Math.max(1, Math.round(f.size / 1024)), blob: f });
        } catch (e) {
          problems.push(apiErrorText(e, ta("state.uploadFailed", {}, uiLang)));
        }
        setProgress({ done: i + 1, total: staged.length });
      }
      if (problems.length) {
        setUploadProblems(problems);
        setPhase("uploadIssues");
        return;
      }
      // Sending is the start: the review begins by itself. If it cannot (no credits left, or the service is busy), the
      // case still opens, and its page says so and offers to start it again.
      try {
        await api.startAnalysis(created.id);
        afterStart();
        // Once, at the moment it is useful: "tell me when it is ready?" (Android only; never asks twice).
        if (user?.email) void offerPushAfterFirstReview(user.email, uiLang);
      } catch (e) {
        afterStart(e);
      }
      router.push(caseHref(created.id));
    } catch (e) {
      const fromServer = urgentFromError(e); // the server's own screen found a red flag the client check did not
      if (fromServer) {
        setUrgent(fromServer);
        setPhase("safety");
        return;
      }
      setError(ta("new.saveFailed", {}, uiLang));
      setPhase("compose");
    }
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
    if (mismatch && !ageChoice) {
      setError(ta("age.choose", {}, uiLang));
      return;
    }
    setError(null);
    setFileErrors([]);
    const text = draft.trim();
    setStory(text);
    void run(text, false);
  };

  const fill = (text: string) => {
    setDraft(text);
    // Chips fill the box and never send. Put the cursor in it so the person can add their own words.
    requestAnimationFrame(() => box.current?.querySelector("textarea")?.focus());
  };

  const name = user?.displayName ?? null;

  return (
    <div className={cn("flex flex-col", started ? "min-h-[calc(100dvh-9rem)]" : "min-h-[calc(100dvh-8rem)] justify-center")}>
      <title>{`${ta("nav.newCase", {}, uiLang)} · ${BRAND.name}`}</title>

      <div className={started ? "flex-1" : undefined}>
        {!started ? (
          <div className="space-y-2 px-1 pb-6 pt-8 sm:pt-16">
            <h1 id="welcome-h" className="serif-title text-3xl text-ink" data-testid="greeting">
              {hour === null ? ta("nav.newCase", {}, uiLang) : greeting(name, hour, uiLang)}
            </h1>
            <p className="text-2xl leading-snug text-ink">{ta("new.ask", {}, uiLang)}</p>
            <p className="text-base text-muted-foreground">{ta("new.hint", {}, uiLang)}</p>
          </div>
        ) : (
          <div className="py-6">
            <Thread>
              <UserMessage files={staged.map((f) => f.name)}>
                <p className="whitespace-pre-wrap">{story}</p>
              </UserMessage>

              {phase === "safety" && urgent && (
                <AssistantMessage>
                  <SafetyCard result={urgent} lang={uiLang} onContinue={() => void run(story, true)} />
                </AssistantMessage>
              )}

              {(phase === "creating" || phase === "uploadIssues") && (
                <AssistantMessage>
                  <p role="status" className="flex items-center gap-2">
                    {phase === "creating" && <LoaderCircle aria-hidden className="size-4 animate-spin motion-reduce:animate-none" />}
                    {phase === "creating"
                      ? progress && progress.total > 0
                        ? ta("new.addingReports", { done: progress.done, total: progress.total }, uiLang)
                        : ta("new.reviewing", {}, uiLang)
                      : ta("new.caseReady", {}, uiLang)}
                  </p>
                  {phase === "uploadIssues" && caseId && (
                    <div className="space-y-3">
                      <ul role="alert" className="space-y-1 rounded-xl bg-uncertain-soft/70 p-4 text-base">
                        {uploadProblems.map((p, i) => <li key={`${i}-${p}`}>{p}</li>)}
                      </ul>
                      <Button size="lg" className="h-12 rounded-full px-6" onClick={() => router.push(caseHref(caseId))}>
                        {ta("new.continueCase", {}, uiLang)} <ArrowRight aria-hidden data-icon="inline-end" />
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
        <div ref={box} className="space-y-3 pb-[max(0.75rem,env(safe-area-inset-bottom))]">
          {/* Only someone who looks after family members is asked who the case is for; everyone else just types. */}
          {people.length > 1 && (
            <PersonPicker
              people={people}
              selectedId={person?.id ?? null}
              onSelect={(p) => { setPickedPerson(p.id); saveLastPerson(p.id); setError(null); }}
              canAdd={(family?.slotsLeft ?? 0) > 0}
              maxOthers={family?.maxOthers ?? 0}
            />
          )}
          {mismatch && (
            <div role="group" data-testid="age-mismatch" className="space-y-3 rounded-2xl border border-watch/50 bg-uncertain-soft/70 p-4 text-base">
              <p>{ta("age.mismatch", { text: String(mismatch.text), saved: String(mismatch.saved) }, uiLang)}</p>
              <div className="flex flex-wrap gap-2">
                <Button type="button" size="lg" variant={ageChoice === "text" ? "default" : "outline"} aria-pressed={ageChoice === "text"} className="h-12 rounded-full px-5" onClick={() => { setAgeChoice("text"); setError(null); }}>
                  {ta("age.useText", { text: String(mismatch.text) }, uiLang)}
                </Button>
                <Button type="button" size="lg" variant={ageChoice === "saved" ? "default" : "outline"} aria-pressed={ageChoice === "saved"} className="h-12 rounded-full px-5" onClick={() => { setAgeChoice("saved"); setError(null); }}>
                  {ta("age.keepSaved", { saved: String(mismatch.saved) }, uiLang)}
                </Button>
              </div>
            </div>
          )}
          {error && <p role="alert" className="text-base font-medium text-destructive">{error}</p>}
          <TestVersionBanner className="mb-2" />
          <Composer
            value={draft}
            onChange={setDraft}
            onSend={send}
            label={ta("new.label", {}, uiLang)}
            placeholder={ta("new.placeholder", {}, uiLang)}
            onFiles={addFiles}
            files={staged}
            onRemoveFile={(i) => setStaged((prev) => prev.filter((_, j) => j !== i))}
            errors={fileErrors}
            autoFocus
          />
          <ul aria-label={ta("nav.newCase", {}, uiLang)} className="flex flex-wrap gap-2" data-testid="suggestions">
            {CHIPS.map((c) => (
              <li key={c.label}>
                <button
                  type="button"
                  onClick={() => fill(ta(c.text, {}, uiLang))}
                  className="inline-flex min-h-12 items-center rounded-full border border-border-strong bg-card px-4 text-base hover:bg-card-raised focus-visible:outline-2 focus-visible:outline-ring"
                >
                  {ta(c.label, {}, uiLang)}
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
