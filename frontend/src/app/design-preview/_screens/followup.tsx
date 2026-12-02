"use client";
/* eslint-disable react/no-unescaped-entities */
import { AnimatePresence, motion } from "framer-motion";
import { AlertTriangle, ArrowUp, CirclePlus, Link2, ShieldAlert } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { QUESTION_LIMIT, SUGGESTED } from "../_lib/data";
import { useApp } from "../_lib/store";
import { Btn, Header, SimTag } from "../_ui/kit";

export function AskRohini({ id }: { id: string }) {
  const { s, askFollowUp, remaining, go } = useApp();
  const c = s.cases.find((x) => x.id === id);
  const fu = s.fu[id] ?? { asked: 0, msgs: [] };
  const left = remaining(id);
  const [text, setText] = useState("");
  const [hold, setHold] = useState<string | null>(null);
  const pending = useRef(false);
  const end = useRef<HTMLDivElement>(null);
  const last = fu.msgs[fu.msgs.length - 1];

  useEffect(() => {
    if (pending.current && last?.role === "rohini") {
      pending.current = false; setHold(last.id);
      const t = setTimeout(() => setHold(null), 1100);
      return () => clearTimeout(t);
    }
  }, [last?.id, last?.role]);
  useEffect(() => { end.current?.scrollIntoView({ behavior: "smooth", block: "end" }); }, [fu.msgs.length, hold]);

  if (!c) return <div className="grow col"><Header title="Ask Rohini" back="cases" /></div>;
  const send = (q: string) => { if (!q.trim() || left <= 0 || hold) return; pending.current = true; const r = askFollowUp(id, q); if (r.ok) setText(""); else pending.current = false; };
  const tone = left <= 0 ? "danger" : left <= 1 ? "danger" : left <= 5 ? "gold" : "teal";
  const msgs = fu.msgs.filter((m) => m.id !== hold);
  return (
    <div className="grow col" style={{ minHeight: 0 }}>
      <Header title="Ask Rohini" sub={c.title} back={`report/${id}`} right={<SimTag>Simulated answers</SimTag>} />
      <div className="row" style={{ padding: "0 16px 8px", gap: 10 }} aria-live="polite">
        <div className="row grow" style={{ gap: 2 }} aria-hidden>{Array.from({ length: QUESTION_LIMIT }).map((_, i) => <i key={i} style={{ flex: 1, height: 6, borderRadius: 4, background: i < fu.asked ? "var(--faint)" : tone === "danger" ? "var(--danger)" : tone === "gold" ? "var(--gold)" : "var(--teal)", opacity: i < fu.asked ? 0.35 : 1, transition: "all .3s" }} />)}</div>
        <span className={`chip ${tone}`} data-testid="counter">{left === 0 ? "No questions left" : left === 1 ? "1 question left" : `${left} questions left`}</span>
      </div>
      <div className="scroll"><div className="page col" style={{ gap: 10 }}>
        {fu.asked === 0 && fu.msgs.length === 0 && (
          <div className="card flat col" style={{ gap: 8 }}><h2 className="h2">You have {QUESTION_LIMIT} questions for this report</h2><p className="muted sm">Ask about any value, document or finding. Rohini remembers what you asked earlier, so “explain that more simply” or “what about the second report?” works. Questions don't use another report credit. A new analysis gets its own {QUESTION_LIMIT}.</p></div>
        )}
        <div className="msgs">
          <AnimatePresence initial={false}>
            {msgs.map((m) => (
              <motion.div key={m.id} layout initial={{ opacity: 0, y: 10, scale: 0.98 }} animate={{ opacity: 1, y: 0, scale: 1 }} className={`bubble ${m.role} ${m.urgent ? "urgent" : ""}`}>
                {m.urgent && <div className="row" style={{ color: "var(--danger)", fontWeight: 700, marginBottom: 4 }}><ShieldAlert size={18} />Urgent</div>}
                {m.ref && <div className="chip teal xs" style={{ marginBottom: 6 }}><Link2 size={11} />Refers to: {m.ref}</div>}
                <div>{m.text}</div>
              </motion.div>
            ))}
            {hold && <motion.div key="typing" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} className="bubble rohini" aria-label="Rohini is typing"><span className="typing"><i /><i /><i /></span></motion.div>}
          </AnimatePresence>
          <div ref={end} />
        </div>
        {left > 0 && !hold && (
          <div className="col" style={{ gap: 6 }}><span className="xs faint">Suggested</span><div className="row wrap">{(fu.asked ? SUGGESTED.slice(2) : SUGGESTED).map((q) => <button key={q} className="qchip" onClick={() => send(q)}>{q}</button>)}</div></div>
        )}
        {left <= 0 && (
          <div className="card col" style={{ borderColor: "var(--danger)" }}>
            <div className="row"><AlertTriangle className="gold" /><h2 className="h2">You've used all {QUESTION_LIMIT} questions</h2></div>
            <p className="muted sm">This report's allowance is used up. You can still read the whole conversation and the report, and take both to your doctor. The count is saved with the report on our servers — reopening it won't reset it. A new analysis comes with its own {QUESTION_LIMIT} questions.</p>
            <div className="row wrap"><Btn kind="gold" onClick={() => go("chat")}><CirclePlus size={16} />Start a new analysis</Btn><Btn kind="ghost" onClick={() => go(`report/${id}`)}>Back to report</Btn></div>
          </div>
        )}
      </div></div>
      <div className="composer">
        {left > 0 && left <= 5 && <div className="xs center" style={{ marginBottom: 6, color: left === 1 ? "var(--danger)" : "var(--gold-ink)" }}>{left === 1 ? "This is your last question for this report." : `Only ${left} questions left for this report.`}</div>}
        <div className="composer-in" style={{ opacity: left <= 0 ? 0.5 : 1 }}>
          <textarea rows={1} disabled={left <= 0} aria-label="Ask a question" placeholder={left <= 0 ? "No questions left for this report" : "Ask about your report…"} value={text} onChange={(e) => setText(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(text); } }} />
          <button className="send" aria-label="Send question" disabled={left <= 0 || !text.trim() || !!hold} onClick={() => send(text)}><ArrowUp size={22} /></button>
        </div>
        <div className="xs faint center" style={{ marginTop: 6 }}>Counted on the server when you send, so it cannot be changed from this screen. Urgent symptoms? Call 112 or 108.</div>
      </div>
    </div>
  );
}
