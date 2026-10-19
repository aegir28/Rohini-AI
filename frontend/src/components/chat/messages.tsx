import { FileText } from "lucide-react";
import { LogoMark } from "@/components/layout/logo";
import { cn } from "@/lib/utils";

/** The conversation itself. A list, so screen readers announce "list, n items" and move message by message. */
export function Thread({ children, label = "Conversation" }: { children: React.ReactNode; label?: string }) {
  return <ol aria-label={label} className="space-y-8">{children}</ol>;
}

/** What the person said: a soft bubble on the right. */
export function UserMessage({ children, files }: { children?: React.ReactNode; files?: string[] }) {
  return (
    <li className="flex justify-end">
      <div className="max-w-[88%] space-y-2 rounded-3xl rounded-br-lg bg-card-raised px-5 py-3.5 text-base leading-relaxed sm:text-lg">
        <p className="sr-only">You said:</p>
        {children}
        {files && files.length > 0 && (
          <ul aria-label="Attached reports" className="flex flex-wrap gap-2 pt-1">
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

/** What Agent Jenny said: plain text on the page with a small mark, no bubble, cards sit underneath. */
export function AssistantMessage({ children, className }: { children: React.ReactNode; className?: string }) {
  return (
    <li className="flex gap-3 sm:gap-4">
      <LogoMark className="mt-1 size-7 shrink-0" />
      <div className={cn("min-w-0 flex-1 space-y-4 text-base leading-relaxed sm:text-lg", className)}>
        <p className="sr-only">Agent Jenny said:</p>
        {children}
      </div>
    </li>
  );
}
