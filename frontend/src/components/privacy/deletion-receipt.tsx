"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import type { Lang } from "@/domain/case-report";
import type { DeletionReceipt } from "@/lib/api/http/data-rights";
import { tdr } from "@/i18n/data-rights-text";

const ORDER = [
  "people",
  "cases",
  "documents",
  "reports",
  "chat_messages",
  "share_links",
  "appointments",
  "notice_devices",
  "tickets",
  "credit_orders",
] as const;

/** Plain-text receipt, for copying: counts and reasons only, never a name or any health detail. */
export function receiptText(r: DeletionReceipt, lang: Lang): string {
  const lines = [tdr("dr.receipt.title", {}, lang), tdr("dr.receipt.when", { when: r.deletedAt }, lang), "", tdr("dr.receipt.removed", {}, lang)];
  if (r.removed) for (const k of ORDER) if ((r.removed[k] ?? 0) > 0) lines.push(`- ${tdr(`dr.removed.${k}`, { n: r.removed[k] }, lang)}`);
  lines.push(`- ${tdr("dr.receipt.files", { n: r.filesRemoved }, lang)}`, tdr("dr.receipt.also", {}, lang), "", tdr("dr.receipt.kept", {}, lang));
  for (const k of r.retained) lines.push(`- ${tdr(`dr.receipt.${k.item}`, {}, lang) === `dr.receipt.${k.item}` ? k.reason : tdr(`dr.receipt.${k.item}`, {}, lang)}`);
  return lines.join("\n");
}

/** What was deleted and what is kept and why, shown once after the account is deleted. */
export function DeletionReceiptView({ receipt, lang, onDone }: { receipt: DeletionReceipt; lang: Lang; onDone: () => void }) {
  const [copied, setCopied] = useState(false);
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(receiptText(receipt, lang));
      setCopied(true);
    } catch {
      /* nothing to do: the receipt is on the screen */
    }
  };
  const removed = receipt.removed;
  return (
    <div className="mx-auto max-w-lg space-y-6" data-testid="deletion-receipt">
      <h1 className="text-3xl leading-tight">{tdr("dr.receipt.title", {}, lang)}</h1>
      <p className="text-sm text-muted-foreground">{tdr("dr.receipt.when", { when: new Date(receipt.deletedAt).toLocaleString(lang === "hi" ? "hi-IN" : "en-IN") }, lang)}</p>
      <section className="space-y-2">
        <h2 className="text-base font-medium">{tdr("dr.receipt.removed", {}, lang)}</h2>
        {removed ? (
          <ul className="list-disc space-y-1 pl-5" data-testid="receipt-removed">
            {ORDER.filter((k) => (removed[k] ?? 0) > 0).map((k) => (
              <li key={k}>{tdr(`dr.removed.${k}`, { n: removed[k] }, lang)}</li>
            ))}
            <li>{tdr("dr.receipt.files", { n: receipt.filesRemoved }, lang)}</li>
          </ul>
        ) : (
          <p className="text-sm">{tdr("dr.receipt.unknown", {}, lang)}</p>
        )}
        <p className="text-sm">{tdr("dr.receipt.also", {}, lang)}</p>
      </section>
      <section className="space-y-2">
        <h2 className="text-base font-medium">{tdr("dr.receipt.kept", {}, lang)}</h2>
        <ul className="list-disc space-y-2 pl-5 text-sm" data-testid="receipt-kept">
          {receipt.retained.map((k) => {
            const known = tdr(`dr.receipt.${k.item}`, {}, lang);
            return <li key={k.item}>{known === `dr.receipt.${k.item}` ? k.reason : known}</li>;
          })}
        </ul>
      </section>
      {copied && <p role="status" className="text-sm">{tdr("dr.export.copied", {}, lang)}</p>}
      <div className="flex flex-col gap-3">
        <Button type="button" variant="outline" className="min-h-12" onClick={copy}>{tdr("dr.receipt.copy", {}, lang)}</Button>
        <Button type="button" className="min-h-12" onClick={onDone} data-testid="receipt-done">{tdr("dr.receipt.done", {}, lang)}</Button>
      </div>
    </div>
  );
}
