"use client";

import { FileText } from "lucide-react";
import { LogoMark } from "@/components/layout/logo";
import { useUiLang } from "@/features/family/language";
import { ta } from "@/i18n/app-text";
import { cn } from "@/lib/utils";

/** The conversation itself. A list, so screen readers announce "list, n items" and move message by message. */
export function Thread({ children, label }: { children: React.ReactNode; label?: string }) {
  const lang = useUiLang();
  return <ol aria-label={label ?? ta("msg.thread", {}, lang)} className="space-y-6">{children}</ol>;
}

/** What the person said: a soft bubble on the right. */
export function UserMessage({ children, files }: { children?: React.ReactNode; files?: string[] }) {
  const lang = useUiLang();
  return (
    <li className="flex justify-end">
      <div className="max-w-[88%] space-y-2 rounded-[20px] rounded-br-md bg-card-raised px-4 py-3 text-base leading-relaxed">
        <p className="sr-only">{ta("msg.youSaid", {}, lang)}</p>
        {children}
        {files && files.length > 0 && (
          <ul aria-label={ta("composer.files", {}, lang)} className="flex flex-wrap gap-2 pt-1">
            {files.map((name, i) => (
              <li key={`${name}-${i}`} className="flex max-w-full items-center gap-1.5 rounded-full bg-background px-3 py-1 text-sm">
                <FileText aria-hidden className="size-4 shrink-0 text-muted-foreground" />
                <span className="truncate">{name}</span>
              </li>
            ))}
          </ul>
        )}
      </div>
    </li>
  );
}

/** What Rohini AI said: plain text on the page with a small mark, no bubble, cards sit underneath. */
export function AssistantMessage({ children, className }: { children: React.ReactNode; className?: string }) {
  const lang = useUiLang();
  return (
    <li className="flex gap-3">
      <LogoMark className="mt-1 size-7 shrink-0" />
      <div className={cn("min-w-0 flex-1 space-y-4 text-base leading-relaxed", className)}>
        <p className="sr-only">{ta("msg.said", {}, lang)}</p>
        {children}
      </div>
    </li>
  );
}
