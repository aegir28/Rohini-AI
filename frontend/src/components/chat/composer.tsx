"use client";

import { FictionalAckCheckbox, useFictionalAck } from "@/features/privacy/fictional-ack";
import { useEffect, useId, useRef } from "react";
import { ArrowUp, Paperclip, X } from "lucide-react";
import { FileKindIcon } from "@/components/medical/file-kind-icon";
import { fileKind, rememberPreview } from "@/lib/file-kind";
import { ACCEPT_ATTR, ACCEPT_HINT, MAX_FILE_MB, validateFiles, type FileCheck } from "@/components/case/documents";
import { t } from "@/i18n";
import { cn } from "@/lib/utils";

interface ComposerProps {
  value: string;
  onChange: (value: string) => void;
  onSend: () => void;
  placeholder: string;
  /** Accessible name of the message box. */
  label: string;
  /** Without this the paperclip is not shown. */
  onFiles?: (check: FileCheck) => void;
  /** Files waiting to be sent with the next message. */
  files?: File[];
  onRemoveFile?: (index: number) => void;
  errors?: string[];
  disabled?: boolean;
  /** Something is happening: the send button waits, the box stays readable. */
  busy?: boolean;
  /** Allow sending with no text (for example when only files are attached). */
  canSendEmpty?: boolean;
  autoFocus?: boolean;
}

/**
 * The one message box. It sits at the bottom of the screen like any chat product: a large text area, a paperclip
 * for reports, and a send button. Enter sends, Shift+Enter starts a new line.
 */
export function Composer({
  value,
  onChange,
  onSend,
  placeholder,
  label,
  onFiles,
  files = [],
  onRemoveFile,
  errors = [],
  disabled,
  busy,
  canSendEmpty,
  autoFocus,
}: ComposerProps) {
  const ids = { hint: useId(), err: useId(), file: useId() };
  const area = useRef<HTMLTextAreaElement>(null);
  const picker = useRef<HTMLInputElement>(null);
  const fictional = useFictionalAck(); // files can be attached only after the fictional-data confirmation

  // Grow with the text, up to about eight lines.
  useEffect(() => {
    const el = area.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 208)}px`;
  }, [value]);

  const hasContent = value.trim().length > 0 || (canSendEmpty && files.length > 0);
  const canSend = !disabled && !busy && !!hasContent;

  const submit = () => {
    if (canSend) onSend();
  };

  return (
    <div className="space-y-2">
      {errors.length > 0 && (
        <ul id={ids.err} role="alert" className="space-y-1 rounded-2xl bg-uncertain-soft/70 px-4 py-3 text-sm">
          {errors.map((e) => <li key={e}>{e}</li>)}
        </ul>
      )}
      <form
        onSubmit={(e) => { e.preventDefault(); submit(); }}
        className="rounded-[1.75rem] border border-border bg-card-raised p-2 transition-colors focus-within:border-primary focus-within:ring-2 focus-within:ring-primary"
      >
        {files.length > 0 && (
          <ul aria-label="Attached reports" className="flex flex-wrap gap-2 px-2 pb-1 pt-1">
            {files.map((f, i) => (
              <li
                key={`${f.name}-${i}`}
                data-kind={fileKind(f.name, f.type)}
                className={cn(
                  "flex max-w-full items-center gap-1.5 rounded-full py-1 pl-2 pr-1.5 text-sm",
                  fileKind(f.name, f.type) === "photo" ? "border border-photo/30 bg-photo-soft" : "bg-secondary pl-3",
                )}
              >
                <FileKindIcon name={f.name} mimeType={f.type} size="sm" />
                <span className="truncate">{f.name}</span>
                {fileKind(f.name, f.type) === "photo" && <span className="shrink-0 text-xs font-medium text-photo">Photo</span>}
                {onRemoveFile && (
                  <button
                    type="button"
                    onClick={() => onRemoveFile(i)}
                    aria-label={`Remove ${f.name}`}
                    className="grid size-6 shrink-0 place-items-center rounded-full text-muted-foreground hover:bg-background hover:text-foreground"
                  >
                    <X aria-hidden className="size-3.5" />
                  </button>
                )}
              </li>
            ))}
          </ul>
        )}
        <label htmlFor={ids.file} className="sr-only">{label}</label>
        <textarea
          id={ids.file}
          ref={area}
          rows={1}
          value={value}
          disabled={disabled}
          autoFocus={autoFocus}
          placeholder={placeholder}
          aria-describedby={`${ids.hint}${errors.length ? ` ${ids.err}` : ""}`}
          onChange={(e) => onChange(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
              e.preventDefault();
              submit();
            }
          }}
          className="block max-h-52 min-h-12 w-full resize-none bg-transparent px-3 py-2.5 text-base leading-relaxed outline-none placeholder:text-muted-foreground disabled:opacity-60 sm:text-lg"
        />
        <p id={ids.hint} className="sr-only">Press Enter to send. Press Shift and Enter for a new line.</p>
        {onFiles && <FictionalAckCheckbox compact />}
        <div className="flex items-center justify-between gap-2 px-1 pt-1">
          {onFiles ? (
            <>
              <input
                ref={picker}
                type="file"
                multiple
                tabIndex={-1}
                aria-hidden
                accept={ACCEPT_ATTR}
                className="sr-only"
                onChange={(e) => {
                  const list = e.target.files;
                  if (fictional && list && list.length) {
                    const check = validateFiles(Array.from(list));
                    check.valid.forEach(rememberPreview);
                    onFiles(check);
                  }
                  e.target.value = "";
                }}
              />
              <button
                type="button"
                disabled={disabled || busy || !fictional}
                onClick={() => picker.current?.click()}
                aria-label={`Attach reports or medical photos. ${ACCEPT_HINT}, up to ${MAX_FILE_MB} MB each`}
                className="inline-flex h-10 items-center gap-2 rounded-full px-3 text-sm font-medium text-muted-foreground transition-colors hover:bg-secondary hover:text-foreground focus-visible:outline-2 focus-visible:outline-ring disabled:opacity-50"
              >
                <Paperclip aria-hidden className="size-5" />
                <span className="hidden sm:inline">Attach reports or photos</span>
              </button>
            </>
          ) : <span />}
          <button
            type="submit"
            disabled={!canSend}
            aria-label="Send"
            className={cn(
              "grid size-10 place-items-center rounded-full transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring",
              canSend ? "bg-primary text-primary-foreground hover:bg-primary/85" : "bg-secondary text-muted-foreground",
            )}
          >
            <ArrowUp aria-hidden className="size-5" />
          </button>
        </div>
      </form>
      <p className="px-3 text-center text-[0.7rem] leading-snug text-muted-foreground sm:hidden">{t("disclaimer.short")}</p>
    </div>
  );
}
