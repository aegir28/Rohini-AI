"use client";

import { useId, useRef } from "react";
import { Camera } from "lucide-react";
import { Button } from "@/components/ui/button";
import { rememberPreview } from "@/lib/file-kind";
import { validateFiles, type FileCheck } from "@/lib/upload-rules";
import { cn } from "@/lib/utils";
import { t } from "@/i18n";

/**
 * "Take a photo": opens the phone's camera app and hands the picture back like any other file (so the same size and type
 * checks apply). In the Android app the system camera app does the work, so no camera permission is needed.
 */
export function CameraCapture({ onFiles, disabled, compact, className }: { onFiles: (check: FileCheck) => void; disabled?: boolean; compact?: boolean; className?: string }) {
  const id = useId();
  const input = useRef<HTMLInputElement>(null);
  return (
    <>
      <input
        ref={input}
        id={id}
        type="file"
        accept="image/*"
        capture="environment"
        tabIndex={-1}
        aria-hidden
        className="sr-only"
        onChange={(e) => {
          const list = e.target.files;
          if (list && list.length) {
            const check = validateFiles(Array.from(list));
            check.valid.forEach(rememberPreview);
            onFiles(check);
          }
          e.target.value = "";
        }}
      />
      {compact ? (
        <button
          type="button"
          disabled={disabled}
          onClick={() => input.current?.click()}
          aria-label={t("camera.aria")}
          className={cn("inline-flex h-10 items-center gap-2 rounded-full px-3 text-sm font-medium text-muted-foreground transition-colors hover:bg-secondary hover:text-foreground focus-visible:outline-2 focus-visible:outline-ring disabled:opacity-50", className)}
        >
          <Camera aria-hidden className="size-5" />
          <span className="hidden sm:inline">{t("camera.take")}</span>
        </button>
      ) : (
        <Button type="button" size="lg" variant="outline" className={cn("px-7", className)} disabled={disabled} onClick={() => input.current?.click()}>
          <Camera aria-hidden className="size-5" /> {t("camera.take")}
        </Button>
      )}
    </>
  );
}
