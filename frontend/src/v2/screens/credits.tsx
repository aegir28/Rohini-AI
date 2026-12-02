"use client";

import { Check, History, Info } from "lucide-react";
import { m as motion } from "framer-motion";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { PACK_COPY, QUESTION_LIMIT } from "../lib/constants";
import { useAccount } from "../state/account";
import { Btn, Chip, Header, Modal, fmtDate } from "../ui/kit";

const rupees = (n: number) => `₹${n.toLocaleString("en-IN")}`;
const packKey = (id: string, label: string): string => (PACK_COPY[id] ? id : label.toLowerCase());

/** Reports & credits. Packs are Single / Family / Care. Buying stays off until the server turns payments on (`canBuy`). */
export function Credits() {
  const { credits, reloadCredits } = useAccount();
  const router = useRouter();
  const [sel, setSel] = useState<string | null>(null);
  useEffect(() => { void reloadCredits(); }, [reloadCredits]);
  const packs = credits?.packs ?? [];
  const chosen = packs.find((p) => p.id === sel);
  return (
    <div className="scroll"><div className="page wide col" style={{ gap: 16 }}>
      <div className="card row" style={{ background: "linear-gradient(135deg, var(--surface), var(--gold-soft))" }}>
        <div className="grow"><div className="xs muted">Reports available</div><div className="serif" style={{ fontSize: "3rem", lineHeight: 1 }} data-testid="balance">{credits?.balance ?? "·"}</div></div>
        <Btn kind="ghost" small onClick={() => router.push("/credits/history")}><History size={15} />History</Btn>
      </div>
      <div className="callout teal sm">One report = one new analysis. Opening a report you already have is free, and your {QUESTION_LIMIT} follow-up questions per report never use another one. No subscriptions, ever.</div>
      {!credits?.canBuy && <div className="callout dashed sm" role="note"><Info size={16} className="gold" style={{ flex: "none" }} /><span>Buying more reports isn&apos;t switched on yet. You can see the packs below. We&apos;ll tell you here when it is.</span></div>}
      <div className="grid3" style={{ gap: 14 }}>
        {packs.map((p) => {
          const k = packKey(p.id, p.label);
          const copy = PACK_COPY[k];
          return (
            <motion.button type="button" key={p.id} whileTap={{ scale: 0.98 }} className={`card click pack col ${copy?.popular ? "pop" : ""}`} onClick={() => setSel(p.id)} aria-label={`${copy?.name ?? p.label}, ${p.credits} report${p.credits > 1 ? "s" : ""}, ${rupees(p.priceRupees)}`}>
              {copy?.popular && <Chip tone="gold">Most popular</Chip>}
              <div className="row"><div className="h2 grow">{copy?.name ?? p.label}</div><div className="serif" style={{ fontSize: "1.8rem" }}>{rupees(p.priceRupees)}</div></div>
              <div className="sm">{p.credits} report{p.credits > 1 ? "s" : ""}</div><div className="xs muted">{copy?.note} · {rupees(Math.round(p.priceRupees / p.credits))} per report</div>
            </motion.button>
          );
        })}
      </div>
      <p className="xs faint">Prices in ₹ include GST. Every new account starts with one free report.</p>
      <Modal open={!!chosen} onClose={() => setSel(null)} title={`${chosen ? (PACK_COPY[packKey(chosen.id, chosen.label)]?.name ?? chosen.label) : ""} pack`}
        actions={<><Btn kind="quiet" onClick={() => setSel(null)}>Close</Btn><Btn kind="gold" disabled={!credits?.canBuy}>{credits?.canBuy ? "Continue to payment" : "Payments not available yet"}</Btn></>}>
        {chosen && <><div className="row"><span className="grow">{chosen.credits} report{chosen.credits > 1 ? "s" : ""}</span><b>{rupees(chosen.priceRupees)}</b></div>
          <p className="xs muted">{credits?.canBuy ? "You'll confirm the payment with your bank. Reports are added only after our server has confirmed it." : "Payments are switched off for now, so nothing can be bought yet."}</p></>}
      </Modal>
    </div></div>
  );
}

const REASON: Record<string, string> = { signup: "Free report on joining", purchase: "Reports purchased", analysis: "Report used", refund: "Report returned (analysis did not complete)", admin_grant: "Reports added by Rohini", admin_adjust: "Adjustment" };

export function CreditHistory() {
  const { credits } = useAccount();
  return (
    <div className="grow col" style={{ minHeight: 0 }}>
      <Header title="Credit history" back="/credits" />
      <div className="scroll"><div className="page col" style={{ gap: 8 }}>
        {!credits || credits.recent.length === 0 ? <p className="muted">Nothing yet.</p> : credits.recent.map((t, i) => (
          <div key={i} className="card flat row">
            <div className="grow"><div className="h3">{REASON[t.reason] ?? "Update"}</div><div className="xs muted">{fmtDate(t.createdAt)}</div></div>
            <div style={{ textAlign: "right", fontWeight: 650, color: t.delta > 0 ? "var(--teal-ink)" : "var(--text)" }}>{t.delta > 0 ? "+" : ""}{t.delta} report{Math.abs(t.delta) === 1 ? "" : "s"}{t.delta > 0 && <Check size={14} style={{ marginLeft: 6, verticalAlign: "-2px" }} aria-hidden />}</div>
          </div>
        ))}
      </div></div>
    </div>
  );
}
