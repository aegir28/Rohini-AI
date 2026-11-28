"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { HistoryBack } from "@/components/layout/history-back";
import { PageHeader } from "@/components/layout/page-header";
import { useUiLang } from "@/features/family/language";
import { api } from "@/lib/api";
import { ApiError } from "@/lib/api/http";
import type { DataExport } from "@/lib/api/http/data-rights";
import { sectionLabel, tdr } from "@/i18n/data-rights-text";

const FILE_NAME = "rohini-ai-my-data.json";

/** Saves the text as a file where the browser allows it. In the phone app a download may not be offered: Share and Copy are the way. */
function saveAsFile(text: string) {
  const url = URL.createObjectURL(new Blob([text], { type: "application/json" }));
  const a = document.createElement("a");
  a.href = url;
  a.download = FILE_NAME;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 10_000);
}

async function shareFile(text: string) {
  const file = new File([text], FILE_NAME, { type: "application/json" });
  if (navigator.canShare?.({ files: [file] })) await navigator.share({ files: [file], title: FILE_NAME }).catch(() => undefined);
  else if (navigator.share) await navigator.share({ title: FILE_NAME, text }).catch(() => undefined);
}

/** Owner-only download of everything held about the person, as one readable JSON file. */
export default function ExportPage() {
  const lang = useUiLang();
  const [data, setData] = useState<DataExport | null>(null);
  const [state, setState] = useState<"idle" | "busy" | "failed" | "limit">("idle");
  const [copied, setCopied] = useState(false);
  const [reading, setReading] = useState(false);
  const canShare = typeof navigator !== "undefined" && typeof navigator.share === "function";

  const prepare = async () => {
    setState("busy");
    setCopied(false);
    try {
      setData(await api.exportMyData());
      setState("idle");
    } catch (e) {
      setState(e instanceof ApiError && e.status === 429 ? "limit" : "failed");
    }
  };

  const copy = async () => {
    if (!data) return;
    try {
      await navigator.clipboard.writeText(data.text);
      setCopied(true);
    } catch {
      setReading(true); // no clipboard: show the text so it can be selected by hand
    }
  };

  return (
    <div className="mx-auto max-w-lg space-y-6" data-testid="export-page">
      <HistoryBack fallback="/profile/privacy" />
      <PageHeader title={tdr("dr.export.title", {}, lang)} description={tdr("dr.export.intro", {}, lang)} />
      <p className="text-sm text-muted-foreground">{tdr("dr.export.files", {}, lang)}</p>

      {!data && (
        <Button type="button" size="lg" className="min-h-12 w-full" disabled={state === "busy"} onClick={prepare} data-testid="export-make">
          {tdr(state === "busy" ? "dr.export.busy" : "dr.export.make", {}, lang)}
        </Button>
      )}
      {state === "failed" && <p role="alert" className="text-sm text-destructive">{tdr("dr.export.failed", {}, lang)}</p>}
      {state === "limit" && <p role="alert" className="text-sm text-destructive">{tdr("dr.export.limit", {}, lang)}</p>}

      {data && (
        <section className="space-y-4" aria-live="polite">
          <p role="status" className="font-medium">{tdr("dr.export.ready", {}, lang)}</p>
          <div className="space-y-2">
            <h2 className="text-base font-medium">{tdr("dr.export.inside", {}, lang)}</h2>
            <ul className="divide-y rounded-2xl border" data-testid="export-sections">
              {data.sections.map((s) => (
                <li key={s.key} className="flex min-h-12 items-center justify-between gap-3 px-4 py-2">
                  <span>{sectionLabel(s.key, lang)}</span>
                  <span className="font-medium">{s.count}</span>
                </li>
              ))}
            </ul>
          </div>
          <div className="flex flex-col gap-3">
            <Button type="button" className="min-h-12" onClick={() => saveAsFile(data.text)} data-testid="export-save">{tdr("dr.export.save", {}, lang)}</Button>
            {canShare && <Button type="button" variant="outline" className="min-h-12" onClick={() => void shareFile(data.text)}>{tdr("dr.export.share", {}, lang)}</Button>}
            <Button type="button" variant="outline" className="min-h-12" onClick={copy} data-testid="export-copy">{tdr("dr.export.copy", {}, lang)}</Button>
            <Button type="button" variant="ghost" className="min-h-12" onClick={() => setReading((r) => !r)}>{tdr("dr.export.read", {}, lang)}</Button>
          </div>
          {copied && <p role="status" className="text-sm">{tdr("dr.export.copied", {}, lang)}</p>}
          {reading && (
            <textarea
              readOnly
              value={data.text}
              rows={14}
              aria-label={tdr("dr.export.title", {}, lang)}
              className="w-full rounded-2xl border bg-card-raised p-3 font-mono text-xs"
              data-testid="export-text"
            />
          )}
        </section>
      )}
    </div>
  );
}
