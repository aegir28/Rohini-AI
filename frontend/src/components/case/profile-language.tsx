"use client";

import { useEffect, useState } from "react";
import type { ReportLanguage } from "@/domain/types";
import { useCases } from "@/features/case/hooks";
import { LANGUAGE_EVENT, readDefaultLanguage, REPORT_LANGUAGE_PREFERENCES, REPORT_LANGUAGES, saveDefaultLanguage, type ReportLanguagePreference } from "@/features/settings/report-language";
import { api } from "@/lib/api";
import { invalidateQueries } from "@/lib/use-query";

/** Profile settings for the report language: the default for new cases, and each existing case. */
export function ProfileLanguage() {
  const cases = useCases();
  const [def, setDef] = useState<ReportLanguagePreference>("auto");
  const [busy, setBusy] = useState<string | null>(null);
  const [saved, setSaved] = useState<string | null>(null);
  // Follows the language buttons in Settings, so the two never disagree.
  useEffect(() => {
    const read = () => setDef(readDefaultLanguage());
    read();
    window.addEventListener(LANGUAGE_EVENT, read);
    return () => window.removeEventListener(LANGUAGE_EVENT, read);
  }, []);

  const change = async (caseId: string, language: ReportLanguage) => {
    setBusy(caseId);
    setSaved(null);
    try {
      await api.setReportLanguage(caseId, language);
      invalidateQueries();
      setSaved(caseId);
    } finally {
      setBusy(null);
    }
  };

  return (
    <section aria-labelledby="lang" className="space-y-4" data-testid="profile-language">
      <h2 id="lang" className="text-xl">Report language</h2>
      <fieldset className="space-y-2">
        <legend className="text-sm font-medium">Response Language</legend>
        <select
          aria-label="Response Language"
          value={def}
          onChange={(e) => {
            const value = e.target.value as ReportLanguagePreference;
            setDef(value);
            saveDefaultLanguage(value);
          }}
          className="h-12 rounded-lg border bg-background px-3 text-base"
        >
          {REPORT_LANGUAGE_PREFERENCES.map((language) => (
            <option key={language.value} value={language.value}>{language.label} — {language.hint}</option>
          ))}
        </select>
      </fieldset>
      {cases.data && cases.data.length > 0 && (
        <div className="space-y-2">
          <p className="text-sm font-medium">Your cases</p>
          <ul className="divide-y rounded-2xl border">
            {cases.data.map((c) => (
              <li key={c.id} className="flex flex-wrap items-center justify-between gap-3 p-3">
                <span className="min-w-0 truncate text-sm">{c.title ?? c.code}</span>
                <span className="flex items-center gap-2">
                  <label className="sr-only" htmlFor={`lang-${c.id}`}>Report language for {c.title ?? c.code}</label>
                  <select
                    id={`lang-${c.id}`}
                    value={c.reportLanguage ?? "en"}
                    disabled={busy === c.id}
                    onChange={(e) => void change(c.id, e.target.value as ReportLanguage)}
                    className="h-12 rounded-lg border bg-background px-3 text-base"
                  >
                    {REPORT_LANGUAGES.map((l) => (
                      <option key={l.value} value={l.value}>{l.label}</option>
                    ))}
                  </select>
                  {saved === c.id && <span role="status" className="text-xs text-muted-foreground">Saved</span>}
                </span>
              </li>
            ))}
          </ul>
          <p className="text-sm text-muted-foreground">A new language applies the next time the review is run. A finished report keeps the language it was made in.</p>
        </div>
      )}
    </section>
  );
}
