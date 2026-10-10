import type { DocumentRow } from "@/lib/visuals/documents";
import { documentSummary } from "@/lib/visuals/documents";

const MARK: Record<DocumentRow["outcome"], string> = { read: "✔", reading: "…", partially_read: "◐", needs_attention: "!", failed: "✖", duplicate: "=" };

export function DocumentStatusPanel({ rows }: { rows: DocumentRow[] }) {
  if (!rows.length) return null;
  const s = documentSummary(rows);
  return (
    <div className="space-y-3" data-testid="document-status">
      <p className="text-sm">
        {s.read} of {rows.length} file{rows.length === 1 ? "" : "s"} read
        {s.partially_read ? `, ${s.partially_read} only partly read` : ""}
        {s.needs_attention + s.failed ? `, ${s.needs_attention + s.failed} could not be read` : ""}
        {s.reading ? `, ${s.reading} still being read` : ""}
        {s.duplicate ? `, ${s.duplicate} duplicate` : ""}.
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
