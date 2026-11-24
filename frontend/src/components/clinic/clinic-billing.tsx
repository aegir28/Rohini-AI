"use client";

import { useEffect, useState } from "react";
import { ExternalLink } from "lucide-react";
import { Button } from "@/components/ui/button";
import type { ClinicBilling } from "@/domain/clinic";
import { useClinicBilling } from "@/features/clinic/hooks";
import { playBilling } from "@/features/credits/google-play-bridge";
import { useUiLang } from "@/features/family/language";
import { api } from "@/lib/api";
import { invalidateQueries } from "@/lib/use-query";
import { tcl } from "@/i18n/clinic-text";

type Lang = ReturnType<typeof useUiLang>;
const LOCALES: Record<Lang, string> = { en: "en-IN", hi: "hi-IN", hinglish: "en-IN" };

const day = (iso: string, lang: Lang) =>
  new Date(iso).toLocaleDateString(LOCALES[lang], { day: "numeric", month: "long", year: "numeric" });
/** An invoice total, from whole paise. The amount comes from the server; no price is written in this file. */
const rupees = (paise: number, lang: Lang) =>
  new Intl.NumberFormat(LOCALES[lang], { style: "currency", currency: "INR" }).format(paise / 100);

type Notice = "working" | "done" | "pending" | "failed" | null;

/**
 * A clinic's plan: where it stands, and how to pay. The paying path is a Google Play subscription (Google takes the payment
 * and shows the price; nothing about a card is ever seen or stored here). A clinic that cannot use Google Play is told to ask
 * for an invoice. Every sentence comes from clinic-text.ts in English and Hindi.
 */
export function ClinicBillingCard({ partnerId }: { partnerId: string }) {
  const lang = useUiLang();
  const billing = useClinicBilling(partnerId);
  const [price, setPrice] = useState<string | null>(null);
  const [notice, setNotice] = useState<Notice>(null);
  const data = billing.data;
  const productId = data?.playProductId;

  // Google's own price text, only inside the Android app and only while a new subscription can be bought.
  useEffect(() => {
    if (!productId || !playBilling.available()) return;
    let live = true;
    void playBilling.subscriptionProduct(productId).then((p) => live && setPrice(p?.price ?? null));
    return () => {
      live = false;
    };
  }, [productId]);

  if (!data) return null;
  const canSubscribe = Boolean(productId && data.playAccountId && price && playBilling.available() && data.subscriptionStatus !== "active");

  const report = async (token: string) => {
    if (!productId) return;
    setNotice("working");
    try {
      const status = await api.confirmClinicPlaySubscription(partnerId, productId, token);
      invalidateQueries();
      setNotice(status === "active" ? "done" : "pending");
    } catch {
      setNotice("failed");
    }
  };

  const subscribe = async () => {
    if (!productId || !data.playAccountId) return;
    setNotice("working");
    const outcome = await playBilling.subscribe(productId, data.playAccountId);
    if (outcome.status === "purchased") await report(outcome.token);
    else if (outcome.status === "pending") setNotice("pending");
    else if (outcome.status === "cancelled") setNotice(null);
    else setNotice("failed");
  };

  return (
    <section className="surface space-y-3 p-5" data-testid="clinic-billing" aria-label={tcl("billing.title", {}, lang)}>
      <h2 className="font-heading text-lg text-ink">{tcl("billing.title", {}, lang)}</h2>
      <StatusDetail billing={data} lang={lang} />

      {price && <p className="text-sm text-muted-foreground" data-testid="billing-price">{tcl("billing.priceFromPlay", { price }, lang)}</p>}
      <div className="flex flex-wrap gap-2">
        {canSubscribe && (
          <Button onClick={() => void subscribe()} disabled={notice === "working"} data-testid="billing-subscribe">
            {tcl("billing.subscribe", {}, lang)}
          </Button>
        )}
        {data.manageUrl && data.subscriptionStatus !== "trial" && (
          <a
            href={data.manageUrl}
            target="_blank"
            rel="noreferrer"
            data-testid="billing-manage"
            className="inline-flex h-10 items-center gap-2 rounded-full border px-5 text-sm font-medium transition-colors hover:bg-foreground/5"
          >
            <ExternalLink aria-hidden className="size-4" /> {tcl("billing.manage", {}, lang)}
          </a>
        )}
      </div>
      {notice && (
        <p role="status" className="text-sm" data-testid="billing-notice">
          {tcl(`billing.${notice}`, {}, lang)}
        </p>
      )}

      <div className="space-y-1 border-t pt-3" data-testid="billing-how">
        <h3 className="text-sm font-bold text-ink">{tcl("billing.howTitle", {}, lang)}</h3>
        <p className="text-sm text-muted-foreground">{tcl("billing.howPlay", {}, lang)}</p>
        <p className="text-sm text-muted-foreground">{tcl("billing.howInvoice", {}, lang)}</p>
      </div>

      {data.invoices.length > 0 && (
        <div className="space-y-1 border-t pt-3">
          <h3 className="text-sm font-bold text-ink">{tcl("billing.invoices", {}, lang)}</h3>
          <ul className="space-y-1 text-sm" data-testid="billing-invoices">
            {data.invoices.map((i) => (
              <li key={i.id} className="flex flex-wrap justify-between gap-2">
                <span>
                  {i.invoiceNumber} · {rupees(i.totalPaise, lang)}
                </span>
                <span className="text-muted-foreground">
                  {i.status === "paid"
                    ? tcl("billing.invoicePaid", {}, lang)
                    : i.status === "issued"
                      ? tcl("billing.invoiceIssued", {}, lang)
                      : tcl("billing.invoiceRefunded", {}, lang)}
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}

function StatusDetail({ billing, lang }: { billing: ClinicBilling; lang: Lang }) {
  return (
    <div className="space-y-1 text-sm" data-testid="billing-status">
      {billing.subscriptionStatus === "trial" && billing.trialEndsAt && (
        <p>
          {tcl("billing.trialEnds", { date: day(billing.trialEndsAt, lang) }, lang)} {tcl("billing.trialOnce", {}, lang)}
        </p>
      )}
      {billing.subscriptionStatus === "active" && billing.paidThrough && (
        <p>{tcl("billing.paidThrough", { date: day(billing.paidThrough, lang) }, lang)}</p>
      )}
      {billing.subscriptionStatus === "past_due" && (
        <p>
          {billing.graceEndsAt
            ? tcl("clinic.pastDueUntil", { date: day(billing.graceEndsAt, lang) }, lang)
            : tcl("clinic.pastDue", {}, lang)}
        </p>
      )}
    </div>
  );
}
