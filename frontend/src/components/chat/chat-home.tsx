"use client";

import { useEffect, useId, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { ArrowRight, Check, LoaderCircle } from "lucide-react";
import { type FileCheck } from "@/components/case/documents";
import { UrgentCareScreen } from "@/components/case/urgent-care-screen";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { BRAND } from "@/config/brand";
import type { SafetyCheckResult, Sex } from "@/domain/types";
import { api, ApiError } from "@/lib/api";
import { concernError, parseAge, RED_FLAGS, STARTERS } from "@/lib/chat/intake";
import { cn } from "@/lib/utils";
import { Composer } from "./composer";
import { AssistantMessage, Thread, UserMessage } from "./messages";

type Phase = "compose" | "details" | "safety" | "creating" | "uploadIssues" | "urgent";

const SEX: readonly (readonly [Sex, string])[] = [["F", "Female"], ["M", "Male"], ["X", "Other"]];
const SEX_LABEL: Record<Sex, string> = { F: "female", M: "male", X: "another sex" };

/**
 * A new conversation. The first message is what the person wants help with. Two short cards then ask for the
 * few things the review needs (age and sex, and whether anything urgent is happening), and the case is created.
 * The safety check always runs before a case exists. Reports attached to the first message are added to the case
 * once it exists.
 */
export function ChatHome() {
  const router = useRouter();
  const ids = { age: useId(), err: useId() };
  const [phase, setPhase] = useState<Phase>("compose");
  const [draft, setDraft] = useState("");
  const [intent, setIntent] = useState("");
  const [story, setStory] = useState("");
  const [staged, setStaged] = useState<File[]>([]);
  const [fileErrors, setFileErrors] = useState<string[]>([]);
  const [age, setAge] = useState("");
  const [sex, setSex] = useState<Sex>("F");
  const [flags, setFlags] = useState<string[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [urgent, setUrgent] = useState<SafetyCheckResult | null>(null);
  const [caseId, setCaseId] = useState<string | null>(null);
  const [uploadProblems, setUploadProblems] = useState<string[]>([]);
  const [progress, setProgress] = useState<{ done: number; total: number } | null>(null);
  const tail = useRef<HTMLDivElement>(null);

  // Keep the newest message in view, like any chat.
  useEffect(() => {
    tail.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [phase, error, progress]);

  const started = phase !== "compose";
  const ageNum = parseAge(age);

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
    const problem = concernError(draft);
    if (problem) {
      setFileErrors([problem]);
      return;
    }
    setFileErrors([]);
    setStory(draft.trim());
    setDraft("");
    setError(null);
    setPhase("details");
  };

  const confirmDetails = () => {
    if (ageNum === null) {
      setError("Please add your age (or the patient’s age).");
      return;
    }
    setError(null);
    setPhase("safety");
  };

  const finish = async () => {
    if (ageNum === null) return;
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
      const created = await api.createCase({ intent: intent || "Something else", concern: story, ageYears: ageNum, sex });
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
    <div className="flex min-h-[calc(100dvh-9.5rem)] flex-col">
      <title>{`New conversation · ${BRAND.name}`}</title>

      <div className="flex-1">
        {!started ? (
          <section aria-labelledby="welcome-h" className="flex h-full flex-col justify-center gap-8 py-6 sm:py-12">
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
          </section>
        ) : (
          <div className="py-6">
            <Thread>
              <UserMessage files={staged.map((f) => f.name)}>
                <p className="whitespace-pre-wrap">{story}</p>
              </UserMessage>

              <AssistantMessage>
                <p>Thank you. {staged.length ? "I have your reports. " : ""}Two quick details so I read them correctly:</p>
                {phase === "details" ? (
                  <div className="space-y-5 rounded-2xl border bg-card p-4 sm:p-5">
                    <div className="space-y-2">
                      <Label htmlFor={ids.age}>Age</Label>
                      <Input
                        id={ids.age}
                        type="number"
                        inputMode="numeric"
                        min={1}
                        max={120}
                        value={age}
                        autoFocus
                        onChange={(e) => setAge(e.target.value)}
                        onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); confirmDetails(); } }}
                        placeholder="e.g. 52"
                        aria-describedby={error ? ids.err : undefined}
                        className="w-28"
                      />
                    </div>
                    <fieldset className="space-y-2">
                      <legend className="mb-2 text-sm font-medium">Sex</legend>
                      <div role="radiogroup" aria-label="Sex" className="flex gap-2">
                        {SEX.map(([v, label]) => (
                          <button
                            key={v}
                            type="button"
                            role="radio"
                            aria-checked={sex === v}
                            onClick={() => setSex(v)}
                            className={cn(
                              "rounded-full border px-4 py-2 text-sm font-medium transition-colors focus-visible:outline-2 focus-visible:outline-ring",
                              sex === v ? "border-primary bg-primary text-primary-foreground" : "bg-card hover:bg-secondary",
                            )}
                          >
                            {label}
                          </button>
                        ))}
                      </div>
                    </fieldset>
                    <p className="text-sm text-muted-foreground">
                      I use age and sex only to understand your reports. Your name is never part of an analysis.
                    </p>
                    {error && <p id={ids.err} role="alert" className="text-sm font-medium text-destructive">{error}</p>}
                    <Button size="lg" className="h-12 rounded-2xl px-6" onClick={confirmDetails}>
                      Continue <ArrowRight aria-hidden data-icon="inline-end" />
                    </Button>
                  </div>
                ) : (
                  <p className="flex items-center gap-2 text-muted-foreground">
                    <Check aria-hidden className="size-4 text-primary" />
                    Age {age}, {SEX_LABEL[sex]}
                  </p>
                )}
              </AssistantMessage>

              {phase !== "details" && (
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
                      <Button size="lg" className="h-12 rounded-2xl px-6" onClick={finish}>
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
        <div className="sticky bottom-0 z-20 -mx-5 bg-gradient-to-t from-background via-background to-transparent px-5 pb-[max(0.75rem,env(safe-area-inset-bottom))] pt-6 sm:bottom-10 sm:pb-3">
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
