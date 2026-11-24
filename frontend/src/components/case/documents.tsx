"use client";

import { TestVersionBanner } from "@/components/app/test-version-notice";
import { useId, useRef, useState } from "react";
import { ChevronDown, Trash2, Upload } from "lucide-react";
import { CameraCapture } from "@/components/case/camera-capture";
import { FileKindIcon } from "@/components/medical/file-kind-icon";
import { displayName, fileKind, formatLabel, rememberPreview } from "@/lib/file-kind";
import { Button } from "@/components/ui/button";
import type { DocumentItem, DocumentStatus } from "@/domain/types";
import { formatSize } from "@/lib/format";
import { cn } from "@/lib/utils";
import { ACCEPT_ATTR, ACCEPT_HINT, MAX_FILE_MB, validateFiles, type FileCheck } from "@/lib/upload-rules";
import { t, tr } from "@/i18n";

export { ACCEPT_ATTR, ACCEPT_HINT, MAX_FILES_AT_ONCE, MAX_FILE_MB, validateFiles, type FileCheck } from "@/lib/upload-rules";

export function UploadDropzone({ onFiles, busy, prompt = tr("Drop files here") }: { onFiles: (check: FileCheck) => void; busy?: boolean; prompt?: string }) {
  const inputId = useId();
  const inputRef = useRef<HTMLInputElement>(null);
  const [over, setOver] = useState(false);

  const handle = (list: FileList | null) => {
    if (list && list.length) {
      const check = validateFiles(Array.from(list));
      check.valid.forEach(rememberPreview);
      onFiles(check);
    }
    if (inputRef.current) inputRef.current.value = "";
  };

  return (
    <div className="space-y-3">
    <TestVersionBanner />
    <div
      onDragOver={(e) => { e.preventDefault(); setOver(true); }}
      onDragLeave={() => setOver(false)}
      onDrop={(e) => { e.preventDefault(); setOver(false); handle(e.dataTransfer.files); }}
      className={cn(
        "flex flex-col items-center gap-4 rounded-2xl border border-dashed px-6 py-12 text-center transition-colors duration-200",
        over ? "border-primary bg-accent" : "border-border-strong bg-card-raised",
      )}
    >
      <Upload aria-hidden className="size-7 text-primary" />
      <div className="space-y-1">
        <p className="text-xl font-heading text-ink">{prompt}</p>
        <p className="text-sm text-muted-foreground">{tr(ACCEPT_HINT)} {t("upl.upTo", { mb: MAX_FILE_MB })}</p>
      </div>
      <input
        ref={inputRef} id={inputId} type="file" multiple accept={ACCEPT_ATTR}
        className="sr-only" onChange={(e) => handle(e.target.files)}
      />
      <Button type="button" size="lg" className="px-7" disabled={busy} onClick={() => inputRef.current?.click()}>
        {busy ? "Adding…" : "Choose files"}
      </Button>
      <CameraCapture onFiles={onFiles} disabled={busy} />
    </div>
    </div>
  );
}

/** Plain-language document status. */
export const docStatusText: Record<DocumentStatus, string> = {
  ready: "Ready ✓",
  processing: "Processing…",
  partially_read: "Only partly read",
  needs_attention: "Needs a clearer copy",
  failed: "Could not be read",
  duplicate: "Already added",
};

const docStatusCls: Record<DocumentStatus, string> = {
  ready: "text-primary",
  processing: "text-fact",
  partially_read: "text-uncertain",
  needs_attention: "text-uncertain",
  failed: "text-uncertain",
  duplicate: "text-muted-foreground",
};

/** Simple document rows. Technical details stay behind a disclosure. */
export function DocumentList({ documents, onRemove }: { documents: DocumentItem[]; onRemove?: (id: string) => void }) {
  return (
    <ul className="divide-y rounded-2xl border bg-card">
      {documents.map((d) => (
        <li key={d.id} className="flex items-start gap-2 px-4 py-3.5">
          <details className="group min-w-0 flex-1">
            <summary className="flex cursor-pointer list-none items-center gap-3">
              <FileKindIcon name={d.name} />
              <span className="min-w-0 flex-1">
                <span className="block truncate font-medium">{displayName(d.name)}</span>
                {fileKind(d.name) === "photo" && (
                  <span className="block text-xs font-medium text-photo">{t("dl.photo")}{formatLabel(d.name) ? ` · ${formatLabel(d.name)}` : ""}</span>
                )}
              </span>
              <span className={cn("shrink-0 text-sm", docStatusCls[d.status])}>{tr(docStatusText[d.status])}</span>
              <ChevronDown aria-hidden className="size-4 shrink-0 text-muted-foreground transition-transform group-open:rotate-180" />
            </summary>
            <dl className="mt-3 space-y-1 pl-12 text-sm text-muted-foreground">
              <div className="flex gap-2"><dt>{t("dl.file")}</dt><dd className="break-all text-foreground">{d.name}</dd></div>
              <div className="flex gap-2"><dt>{t("dl.size")}</dt><dd className="text-foreground">{d.pages !== undefined ? `${d.pages === 1 ? t("dl.pageOne") : t("dl.pages", { n: d.pages })} · ` : ""}{formatSize(d.sizeKb)}</dd></div>
              {d.ocrConfidence !== undefined && (
                <div className="flex gap-2"><dt>{t("dl.clarity")}</dt><dd className="text-foreground">{Math.round(d.ocrConfidence * 100)}%</dd></div>
              )}
              {d.note && <p className="pt-1">{d.note}</p>}
            </dl>
          </details>
          {onRemove && (
            <Button variant="ghost" size="icon-sm" aria-label={t("dl.remove", { name: d.name })} onClick={() => onRemove(d.id)}>
              <Trash2 aria-hidden />
            </Button>
          )}
        </li>
      ))}
    </ul>
  );
}
