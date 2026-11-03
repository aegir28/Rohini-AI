"use client";

import { useEffect, useRef, useState } from "react";
import { Download, MoreHorizontal } from "lucide-react";
import { useIsAdmin } from "@/features/case/hooks";
import { caseHref } from "@/lib/case-routes";
import { t } from "@/i18n";

/** A small "⋯" menu on the report page: Download report (PDF), and for an administrator the full analysis. */
export function ReportMenu({ caseId, runId }: { caseId: string; runId?: string | null }) {
  const admin = useIsAdmin().data === true;
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const close = (e: MouseEvent | KeyboardEvent) => {
      if (e instanceof KeyboardEvent ? e.key === "Escape" : !box.current?.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", close);
    document.addEventListener("keydown", close);
    return () => {
      document.removeEventListener("mousedown", close);
      document.removeEventListener("keydown", close);
    };
  }, [open]);
  const base = caseHref(caseId, `/print${runId ? `?run=${encodeURIComponent(runId)}` : ""}`);
  const full = `${base}${base.includes("?") ? "&" : "?"}full=1`;
  const item = "flex min-h-11 items-center gap-2 rounded-lg px-3 text-sm hover:bg-card-raised";
  return (
    <div ref={box} className="no-print relative" data-testid="report-menu">
      <button
        type="button"
        aria-label={t("menu.more")}
        aria-haspopup="menu"
        aria-expanded={open}
        onClick={() => setOpen((o) => !o)}
        className="grid size-11 place-items-center rounded-full border border-foreground/30 hover:bg-foreground/5"
      >
        <MoreHorizontal aria-hidden className="size-5" />
      </button>
      {open && (
        <div role="menu" className="surface absolute right-0 z-30 mt-2 w-64 p-1 shadow-[var(--popover-shadow)]">
          <a role="menuitem" href={base} target="_blank" rel="noopener" className={item} onClick={() => setOpen(false)} data-testid="download-report">
            <Download aria-hidden className="size-4" /> {t("menu.download")}
          </a>
          {admin && (
            <a role="menuitem" href={full} target="_blank" rel="noopener" className={item} onClick={() => setOpen(false)} data-testid="download-full">
              <Download aria-hidden className="size-4" /> {t("menu.downloadAdmin")}
            </a>
          )}
        </div>
      )}
    </div>
  );
}
