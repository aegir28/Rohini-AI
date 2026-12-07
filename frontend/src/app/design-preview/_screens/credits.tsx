"use client";
/* eslint-disable react/no-unescaped-entities */
import { motion } from "framer-motion";
import { Check, Clock, History, RefreshCw, XCircle } from "lucide-react";
import { useEffect, useState } from "react";
import { PACKS } from "../_lib/data";
import { useApp } from "../_lib/store";
import type { BuyOutcome, Txn } from "../_lib/types";
import { Btn, Chip, Header, Modal, Sheet, SimTag, fmtDate } from "../_ui/kit";

export function Credits({ buy, auto }: { buy?: string; auto?: boolean }) {
  const { s, go } = useApp();
  const [sel, setSel] = useState<string | null>(buy ?? null);
  return (
    <div className="scroll"><div className="page wide col" style={{ gap: 16 }}>
      <div className="card row" style={{ background: "linear-gradient(135deg, var(--surface), var(--gold-soft))" }}>
        <div className="grow"><div className="xs muted">Reports available</div><div className="serif" style={{ fontSize: "3rem", lineHeight: 1 }}>{s.credits}</div></div>
        <div className="col" style={{ alignItems: "flex-end" }}><Btn kind="ghost" small onClick={() => go("txns")}><History size={15} />History</Btn><Btn kind="quiet" small onClick={() => go("restore")}><RefreshCw size={15} />Restore</Btn></div>
      </div>
      <div className="callout teal sm">One report = one new analysis. Opening a report you already have is free, and your {20} follow-up questions per report never use another one. No subscriptions, ever.</div>
      <div className="grid2" style={{ gap: 14 }}>
        {PACKS.filter((p) => p.id !== "free").map((p) => (
          <motion.button key={p.id} whileTap={{ scale: 0.98 }} className={`card click pack col ${p.id === "family" ? "pop" : ""}`} onClick={() => setSel(p.id)}>
            {p.id === "family" && <Chip tone="gold">Most popular</Chip>}
            <div className="row"><div className="h2 grow">{p.name}</div><div className="serif" style={{ fontSize: "1.8rem" }}>{p.label}</div></div>
            <div className="sm">{p.reports} report{p.reports > 1 ? "s" : ""}</div><div className="xs muted">{p.note}</div>
          </motion.button>
        ))}
        <div className="card flat col"><div className="h2">Free</div><div className="sm">1 report</div><div className="xs muted">Included when you join{s.txns.some((t) => t.label.startsWith("Free")) ? " — already granted" : ""}</div></div>
      </div>
      <p className="xs faint">Prices in ₹ include GST. Prototype only: no payment is taken and no real purchase can happen here.</p>
      <PurchaseSheet id={sel} auto={auto} onClose={() => setSel(null)} />
    </div></div>
  );
}

export function PurchaseSheet({ id, onClose, auto }: { id: string | null; onClose: () => void; auto?: boolean }) {
  const { buy, s, set, go } = useApp();
  const pack = PACKS.find((p) => p.id === id);
  const [stage, setStage] = useState<"preview" | BuyOutcome>("preview");
  const [paying, setPaying] = useState(false);
  const close = () => { onClose(); setTimeout(() => setStage("preview"), 250); };
  const pay = () => { setPaying(true); setTimeout(() => { setStage(buy(id!)); setPaying(false); }, 1300); };
  useEffect(() => { if (auto && id) { const t = setTimeout(pay, 400); return () => clearTimeout(t); } /* eslint-disable-next-line */ }, [auto, id]);
  return (
    <Sheet open={!!pack} onClose={close} label="Purchase">
      {pack && stage === "preview" && (<>
        <div className="row"><h2 className="h2 grow">{pack.name} pack</h2><SimTag>No real payment</SimTag></div>
        <div className="card flat col" style={{ margin: "12px 0" }}><div className="row"><span className="grow">{pack.reports} report{pack.reports > 1 ? "s" : ""}</span><b>{pack.label}</b></div><div className="row xs muted"><span className="grow">Product id</span><code>{pack.sku}</code></div><div className="row xs muted"><span className="grow">After purchase you'll have</span><span>{s.credits + pack.reports} reports</span></div></div>
        <div className="col" style={{ gap: 6, marginBottom: 12 }}><span className="xs muted">Simulate this outcome:</span><div className="seg" role="group" aria-label="Purchase outcome">{(["success", "pending", "failure"] as BuyOutcome[]).map((o) => <button key={o} aria-pressed={s.buyOutcome === o} onClick={() => set({ buyOutcome: o })}>{o === "success" ? "Succeeds" : o === "pending" ? "Pending" : "Fails"}</button>)}</div></div>
        <Btn kind="gold" block disabled={paying} onClick={pay}>{paying ? "Processing…" : `Pay ${pack.label} (simulated)`}</Btn>
        <p className="xs faint" style={{ marginTop: 8 }}>Real purchases are confirmed on our server before any report is added — never from the app's say-so alone.</p>
      </>)}
      {pack && stage === "success" && <Outcome icon={<Check size={34} />} tone="teal" t="Purchase complete" b={`${pack.reports} report${pack.reports > 1 ? "s" : ""} added. You now have ${s.credits}.`}><Btn kind="gold" onClick={() => { close(); go("chat"); }}>Start a case</Btn><Btn kind="quiet" onClick={close}>Done</Btn></Outcome>}
      {pack && stage === "pending" && <Outcome icon={<Clock size={34} />} tone="gold" t="Payment pending" b="Your bank hasn't confirmed yet. Your reports will be added automatically once it does — usually within minutes. You don't need to pay again."><Btn kind="gold" onClick={() => { close(); go("txns"); }}>View status</Btn><Btn kind="quiet" onClick={close}>Close</Btn></Outcome>}
      {pack && stage === "failure" && <Outcome icon={<XCircle size={34} />} tone="danger" t="Payment didn't go through" b="You haven't been charged. Try again or use a different method."><Btn kind="gold" onClick={() => setStage("preview")}>Try again</Btn><Btn kind="quiet" onClick={close}>Close</Btn></Outcome>}
    </Sheet>
  );
}
function Outcome({ icon, tone, t, b, children }: { icon: React.ReactNode; tone: string; t: string; b: string; children: React.ReactNode }) {
  return <motion.div initial={{ scale: 0.95, opacity: 0 }} animate={{ scale: 1, opacity: 1 }} className="col center" style={{ alignItems: "center" }}><span className={tone} style={{ padding: 14, borderRadius: "50%", background: "var(--surface2)" }}>{icon}</span><h2 className="h2">{t}</h2><p className="muted">{b}</p><div className="row wrap">{children}</div></motion.div>;
}

const TONE: Record<Txn["status"], "teal" | "gold" | "danger" | undefined> = { completed: "teal", pending: "gold", failed: "danger", refunded: undefined };
export function Transactions() {
  const { s, resolvePending } = useApp();
  return (
    <div className="grow col" style={{ minHeight: 0 }}>
      <Header title="Transaction history" back="credits" right={<SimTag>Fictional</SimTag>} />
      <div className="scroll"><div className="page col" style={{ gap: 8 }}>
        {s.txns.map((t) => (
          <div key={t.id} className="card flat col" style={{ gap: 6 }}>
            <div className="row"><div className="grow"><div className="h3">{t.label}</div><div className="xs muted">{fmtDate(t.ts)}</div></div><div style={{ textAlign: "right" }}><div style={{ fontWeight: 650, color: t.credits > 0 ? "var(--teal-ink)" : "var(--text)" }}>{t.credits > 0 ? "+" : ""}{t.credits} report{Math.abs(t.credits) === 1 ? "" : "s"}</div><div className="xs muted">{t.amount}</div></div></div>
            <div className="row"><Chip tone={TONE[t.status]}>{t.status[0].toUpperCase() + t.status.slice(1)}</Chip>{t.status === "pending" && <><span className="grow" /><Btn small kind="ghost" onClick={() => resolvePending(t.id, "completed")}>Simulate: confirmed</Btn><Btn small kind="quiet" onClick={() => resolvePending(t.id, "failed")}>Simulate: failed</Btn></>}</div>
          </div>
        ))}
      </div></div>
    </div>
  );
}

export function Restore() {
  const { toast, s } = useApp();
  const [busy, setBusy] = useState(false); const [done, setDone] = useState(false);
  const pend = s.txns.filter((t) => t.status === "pending").length;
  return (
    <div className="grow col" style={{ minHeight: 0 }}>
      <Header title="Restore purchases" back="credits" right={<SimTag>Simulated</SimTag>} />
      <div className="scroll"><div className="page col" style={{ gap: 14, maxWidth: 520 }}>
        <p className="muted">If you bought reports but they didn't appear — for example after reinstalling the app or a dropped connection — we can check your purchases with the store and add anything missing. Nothing is ever added twice.</p>
        <div className="card flat col"><div className="row"><span className="grow">Pending purchases found</span><b>{pend}</b></div><div className="row"><span className="grow">Refunds to reconcile</span><b>0</b></div></div>
        <Btn kind="gold" disabled={busy} onClick={() => { setBusy(true); setTimeout(() => { setBusy(false); setDone(true); toast("Checked: nothing missing (simulated)"); }, 1400); }}>{busy ? "Checking…" : "Check my purchases"}</Btn>
        {done && <div className="callout teal"><Check size={18} />Everything is up to date.</div>}
      </div></div>
    </div>
  );
}
export { Modal };
