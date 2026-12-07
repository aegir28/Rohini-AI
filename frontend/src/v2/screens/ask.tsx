"use client";

import { AnimatePresence, LazyMotion, m as motion } from "framer-motion";
import { AlertTriangle, ArrowUp, CirclePlus, Link2, ShieldAlert } from "lucide-react";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { patientApi, PatientApiError } from "../lib/api";
import { QUESTION_LIMIT, SUGGESTED_QUESTIONS } from "../lib/constants";
import { caseHref } from "../lib/routes";
import type { FollowUpMessage } from "../lib/schemas";
import { useAccount } from "../state/account";
import { Btn, Header, loadMotionMax } from "../ui/kit";
import { DemoBanner, SyntheticNote } from "../ui/notices";
import { isUrgent } from "../lib/urgent";

export type CounterTone = "teal" | "gold" | "danger";
/** 20 and 19 are calm, 5 and below turn gold, 1 and 0 turn red. */
export const counterTone = (left: number): CounterTone => (left <= 1 ? "danger" : left <= 5 ? "gold" : "teal");
export const counterLabel = (left: number): string => (left <= 0 ? "No questions left" : left === 1 ? "1 question left" : `${left} questions left`);

/** The 20-question follow-up chat. The counter is whatever the server last said; the screen never counts by itself. */
export function AskRohini() {
  const id = useSearchParams().get("id") ?? "";
  const { active } = useAccount();
  const router = useRouter();
  const profileId = active!.id;
  const [msgs, setMsgs] = useState<FollowUpMessage[]>([]);
  const [left, setLeft] = useState<number | null>(null);
  const [limit, setLimit] = useState(QUESTION_LIMIT);
  const [state, setState] = useState<"loading" | "ready" | "missing">("loading");
  const [text, setText] = useState("");
  const [busy, setBusy] = useState<string | null>(null);
  const [err, setErr] = useState("");
  const end = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let live = true;
    setState("loading");
    patientApi.getFollowUp(profileId, id).then((f) => { if (!live) return; setMsgs(f.messages); setLeft(f.remaining); setLimit(f.limit); setState("ready"); }, () => live && setState("missing"));
    return () => { live = false; };
  }, [profileId, id]);
  useEffect(() => { end.current?.scrollIntoView?.({ behavior: "smooth", block: "end" }); }, [msgs.length, busy]);

  if (state === "loading") return <div className="grow col"><Header title="Ask Rohini" back={caseHref("report", id)} /><div className="page center muted" style={{ padding: 40 }}>Loading…</div></div>;
  if (state === "missing" || left === null) return <div className="grow col"><Header title="Ask Rohini" back="/reports" /><div className="page center muted" style={{ padding: 40 }}>This report isn&apos;t available for the selected profile.</div></div>;

  const exhausted = left <= 0;
  const tone = counterTone(left);
  const send = async (q: string) => {
    const t = q.trim();
    // With no questions left only an emergency message can still be sent: it is answered first and never counted (as on the server).
    if (!t || (exhausted && !isUrgent(t)) || busy) return;
    setErr(""); setBusy(t);
    setMsgs((m) => [...m, { id: `pending-${Date.now()}`, role: "user", text: t, urgent: false, createdAt: new Date().toISOString(), ref: null }]);
    setText("");
    try {
      const r = await patientApi.askFollowUp(profileId, id, t);
      setMsgs((m) => [...m.filter((x) => !x.id.startsWith("pending-")), ...r.added]);
      setLeft(r.remaining); setLimit(r.limit);
    } catch (e) {
      // The server may or may not have counted it: take its word for the conversation and the counter.
      setErr(e instanceof PatientApiError && e.code === "NETWORK_ERROR" ? "We couldn't reach Rohini. Please try again." : "That question didn't go through. Please try again.");
      try { const f = await patientApi.getFollowUp(profileId, id); setMsgs(f.messages); setLeft(f.remaining); setLimit(f.limit); setText(t); } catch { setMsgs((m) => m.filter((x) => !x.id.startsWith("pending-"))); }
    } finally { setBusy(null); }
  };

  return (
    <div className="grow col" style={{ minHeight: 0 }}>
      <Header title="Ask Rohini" sub="About your report" back={caseHref("report", id)} />
      <div className="row" style={{ padding: "0 16px 8px", gap: 10 }}>
        <div className="row grow" style={{ gap: 2 }} aria-hidden>{Array.from({ length: limit }).map((_, i) => <i key={i} style={{ flex: 1, height: 6, borderRadius: 4, background: i < limit - left ? "var(--faint)" : tone === "danger" ? "var(--danger)" : tone === "gold" ? "var(--gold)" : "var(--teal)", opacity: i < limit - left ? 0.35 : 1, transition: "all .3s" }} />)}</div>
        <span className={`chip ${tone}`} data-testid="counter" role="status" aria-live="polite">{counterLabel(left)}</span>
      </div>
      <div className="scroll"><div className="page col" style={{ gap: 10 }}>
        <DemoBanner />
        {msgs.length === 0 && (
          <div className="card flat col" style={{ gap: 8 }}><h2 className="h2">You have {limit} questions for this report</h2><p className="muted sm">Ask about any value, document or finding. Rohini remembers what you asked earlier, so “explain that more simply” works. Questions don&apos;t use another report credit. A new analysis gets its own {limit}.</p></div>
        )}
        <div className="msgs">
          <LazyMotion features={loadMotionMax}>
          <AnimatePresence initial={false}>
            {msgs.map((m) => (
              <motion.div key={m.id} layout initial={{ opacity: 0, y: 10, scale: 0.98 }} animate={{ opacity: 1, y: 0, scale: 1 }} className={`bubble ${m.role === "user" ? "user" : "rohini"} ${m.urgent ? "urgent" : ""}`}>
                {m.urgent && <div className="row" style={{ color: "var(--danger)", fontWeight: 700, marginBottom: 4 }}><ShieldAlert size={18} />Urgent</div>}
                {m.ref && <div className="chip teal xs" style={{ marginBottom: 6 }}><Link2 size={11} />Refers to: {m.ref}</div>}
                <div>{m.text}</div>
              </motion.div>
            ))}
            {busy && <motion.div key="typing" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} className="bubble rohini" aria-label="Rohini is typing"><span className="typing"><i /><i /><i /></span></motion.div>}
          </AnimatePresence>
          </LazyMotion>
          <div ref={end} />
        </div>
        {err && <div className="callout danger sm" role="alert">{err}</div>}
        {!exhausted && !busy && (
          <div className="col" style={{ gap: 6 }}><span className="xs faint">Examples</span><div className="row wrap">{(msgs.length ? SUGGESTED_QUESTIONS.slice(2) : SUGGESTED_QUESTIONS).map((q) => <button type="button" key={q} className="qchip" onClick={() => void send(q)}>{q}</button>)}</div></div>
        )}
        {exhausted && (
          <div className="card col" style={{ borderColor: "var(--danger)" }} role="status">
            <div className="row"><AlertTriangle className="gold" /><h2 className="h2">You&apos;ve used all {limit} questions</h2></div>
            <p className="sm" style={{ fontWeight: 700, color: "var(--danger)" }} data-testid="exhausted-urgent">If this is an emergency, call 112 or 108 now. Do not wait for Rohini.</p>
            <p className="muted sm">This report&apos;s allowance is used up. You can still read the whole conversation and the report, and take both to your doctor. The count is kept with the report on our servers, so reopening it won&apos;t reset it. A new analysis comes with its own {limit} questions.</p>
            <div className="row wrap"><Btn kind="gold" onClick={() => router.push("/new")}><CirclePlus size={16} />Start a new analysis</Btn><Btn kind="ghost" onClick={() => router.push(caseHref("report", id))}>Back to report</Btn></div>
          </div>
        )}
      </div></div>
      <div className="composer">
        {left > 0 && left <= 5 && <div className="xs center" style={{ marginBottom: 6, color: left === 1 ? "var(--danger)" : "var(--gold-ink)" }}>{left === 1 ? "This is your last question for this report." : `Only ${left} questions left for this report.`}</div>}
        <div className="composer-in" style={{ opacity: exhausted ? 0.7 : 1 }}>
          <textarea rows={1} maxLength={500} aria-label="Ask a question" placeholder={exhausted ? "No questions left. Emergency? Call 112 or 108." : "Ask about your report…"} value={text} onChange={(e) => setText(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); void send(text); } }} />
          <button type="button" className="send" aria-label="Send question" disabled={!text.trim() || !!busy || (exhausted && !isUrgent(text))} onClick={() => void send(text)}><ArrowUp size={22} /></button>
        </div>
        <div className="xs faint center" style={{ marginTop: 6 }}>Counted on the server when you send, so it cannot be changed from this screen. Urgent symptoms? Call 112 or 108.</div>
        <SyntheticNote />
      </div>
    </div>
  );
}
