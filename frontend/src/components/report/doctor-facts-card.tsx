"use client";

import { useCallback, useEffect, useState } from "react";
import { Check } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import type { CaseFact, FactState } from "@/domain/case-facts";
import { api } from "@/lib/api";
import { setLocale, t, type Locale } from "@/i18n";
import { cn } from "@/lib/utils";

const STATES: { value: FactState; key: "cfile.confirmed" | "cfile.corrected" | "cfile.notSure" }[] = [
  { value: "confirmed", key: "cfile.confirmed" },
  { value: "corrected", key: "cfile.corrected" },
  { value: "not_sure", key: "cfile.notSure" },
];

/**
 * Confirmed Case File v0, for the doctor who opened a shared case. A short list of the key facts, each in the records' own
 * words, and one tap each: Confirmed, Corrected (with a short typed correction) or Not sure; plus one "Looks right overall".
 * Nothing here links anywhere. The doctor decides: this only records what they say about the lines. No name or contact
 * detail is asked for. When the feature is off (the server answers "not available") or there is nothing to check, the card
 * renders nothing at all.
 */
export function DoctorFactsCard({ token }: { token: string }) {
  const [lang, setLang] = useState<Locale>("en");
  const [facts, setFacts] = useState<CaseFact[] | null>(null);
  const [overall, setOverall] = useState(false);
  const [editing, setEditing] = useState<string | null>(null);
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const r = await api.listSharedCaseFacts(token);
      setFacts(r.facts);
      setOverall(r.overall);
    } catch {
      setFacts([]); // off, expired, or anything else: show nothing rather than an error on a page that works without it
    }
  }, [token]);

  useEffect(() => {
    void load();
  }, [load]);

  if (!facts || facts.length === 0) return null;
  setLocale(lang); // only once there is something to show: the doctor picks English or Hindi here; every t() below reads it

  const answer = async (fact: CaseFact, state: FactState, correction?: string) => {
    setBusy(true);
    setProblem(null);
    try {
      await api.answerSharedCaseFact(token, fact.key, { state, correction });
      setFacts((cur) => (cur ?? []).map((f) => (f.key === fact.key ? { ...f, state, correction: state === "corrected" ? correction : undefined } : f)));
      setEditing(null);
    } catch {
      setProblem(t("cfile.error"));
    } finally {
      setBusy(false);
    }
  };

  const confirmAll = async () => {
    setBusy(true);
    setProblem(null);
    try {
      await api.confirmSharedCaseOverall(token);
      await load();
    } catch {
      setProblem(t("cfile.error"));
    } finally {
      setBusy(false);
    }
  };

  const tap = (fact: CaseFact, state: FactState) => {
    if (state === "corrected") {
      setEditing(fact.key);
      setDraft(fact.correction ?? "");
      return;
    }
    setEditing(null);
    void answer(fact, state);
  };

  return (
    <section className="surface space-y-4 p-5" aria-labelledby="cfile-title" data-testid="doctor-facts">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <h2 id="cfile-title" className="font-heading text-lg text-ink">{t("cfile.title")}</h2>
        <div className="flex gap-1" role="group" aria-label="Language">
          {(["en", "hi"] as const).map((l) => (
            <Button key={l} type="button" size="sm" variant={lang === l ? "default" : "outline"} aria-pressed={lang === l} onClick={() => setLang(l)}>
              {l === "en" ? "English" : "हिन्दी"}
            </Button>
          ))}
        </div>
      </div>
      <p className="text-sm text-muted-foreground">{t("cfile.intro")}</p>
      <ul className="space-y-3">
        {facts.map((f) => (
          <li key={f.key} className="space-y-2 border-t pt-3 first:border-t-0 first:pt-0" data-testid={`fact-${f.key}`}>
            <p>
              <span className="mr-2 text-xs uppercase tracking-wide text-muted-foreground">{t(`cfile.kind.${f.kind}`)}</span>
              <span className="font-medium">{f.label}</span>
            </p>
            <div className="flex flex-wrap gap-2" role="group" aria-label={f.label}>
              {STATES.map((s) => (
                <Button
                  key={s.value}
                  type="button"
                  size="sm"
                  variant={f.state === s.value || (s.value === "corrected" && editing === f.key) ? "default" : "outline"}
                  aria-pressed={f.state === s.value}
                  disabled={busy}
                  onClick={() => tap(f, s.value)}
                >
                  {t(s.key)}
                </Button>
              ))}
            </div>
            {editing === f.key && (
              <form
                className="flex flex-wrap items-end gap-2"
                onSubmit={(e) => {
                  e.preventDefault();
                  if (draft.trim()) void answer(f, "corrected", draft);
                }}
              >
                <label className="min-w-0 flex-1 text-sm">
                  <span className="mb-1 block text-muted-foreground">{t("cfile.correctionLabel")}</span>
                  <Input value={draft} onChange={(e) => setDraft(e.target.value)} maxLength={200} placeholder={t("cfile.correctionHint")} autoFocus />
                </label>
                <Button type="submit" size="sm" disabled={busy || !draft.trim()}>{t("cfile.save")}</Button>
              </form>
            )}
            {f.state === "corrected" && f.correction && editing !== f.key && (
              <p className={cn("flex items-center gap-1 text-sm")}>
                <Check aria-hidden className="size-4 text-ok" />
                {t("cfile.corrected")}: {f.correction}
              </p>
            )}
          </li>
        ))}
      </ul>
      {overall ? (
        <p role="status" className="flex items-center gap-2 text-sm"><Check aria-hidden className="size-4 text-ok" />{t("cfile.overallDone")}</p>
      ) : (
        <Button type="button" onClick={() => void confirmAll()} disabled={busy}>{t("cfile.overall")}</Button>
      )}
      {problem && <p role="alert" className="text-sm text-destructive">{problem}</p>}
      <p className="text-xs text-muted-foreground">{t("cfile.privacy")}</p>
    </section>
  );
}
