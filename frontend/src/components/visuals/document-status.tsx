import type { DocumentRow } from "@/lib/visuals/documents";
import { documentSummary } from "@/lib/visuals/documents";
import { t } from "@/i18n";

const MARK: Record<DocumentRow["outcome"], string> = { read: "✔", reading: "…", partially_read: "◐", needs_attention: "!", failed: "✖", duplicate: "=" };

export function DocumentStatusPanel({ rows }: { rows: DocumentRow[] }) {
  if (!rows.length) return null;
  const s = documentSummary(rows);
  return (
    <div className="space-y-3" data-testid="document-status">
      <p className="text-sm">
        {rows.length === 1 ? t("dstat.readOne", { read: s.read }) : t("dstat.readMany", { read: s.read, n: rows.length })}
        {s.partially_read ? t("dstat.partly", { n: s.partially_read }) : ""}
        {s.needs_attention + s.failed ? t("dstat.unreadable", { n: s.needs_attention + s.failed }) : ""}
        {s.reading ? t("dstat.reading", { n: s.reading }) : ""}
        {s.duplicate ? t("dstat.dup", { n: s.duplicate }) : ""}{t("common.stop")}
      </p>
      <ul className="space-y-2">
        {rows.map((r) => (
          <li key={r.id} className="flex gap-3 text-sm">
            <span aria-hidden className="mt-0.5 w-5 shrink-0 text-center font-mono">{MARK[r.outcome]}</span>
            <span>
              <span className="font-medium">{r.name}</span> · {r.label}
              {r.pages ? ` · ${r.pages} page${r.pages === 1 ? "" : "s"}` : ""}
              <span className="block text-muted-foreground">{r.explanation}</span>
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}
