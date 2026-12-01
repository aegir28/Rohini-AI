"use client";
/* eslint-disable react/no-unescaped-entities */
import { AnimatePresence, motion } from "framer-motion";
import { AlertTriangle, ArrowRight, ChevronDown, Copy, Download, FileText, HelpCircle, Link2, Mail, MessageCircle, Printer, Stethoscope, X } from "lucide-react";
import { useState } from "react";
import { QUESTION_LIMIT } from "../_lib/data";
import { useApp } from "../_lib/store";
import type { Case, Finding, FindingKind } from "../_lib/types";
import { Btn, Chip, Header, Sheet, SimTag, Spark } from "../_ui/kit";

const KIND: Record<FindingKind, string> = { document: "From your documents", patient: "You told us", calculated: "Calculated", interpretation: "Interpretation" };
const KindTag = ({ k }: { k: FindingKind }) => <span className={`kind ${k}`}>{KIND[k]}</span>;
const LEVEL = { important: ["Worth discussing soon", "gold"], notable: ["Worth a mention", "teal"], normal: ["In the usual range", ""] } as const;

const TABS = [["summary", "Summary"], ["findings", "Findings"], ["timeline", "Timeline"], ["labs", "Results"], ["evidence", "Evidence"], ["gaps", "Uncertainty & gaps"], ["doctor", "For your doctor"]] as const;

export function ReportScreen({ id, tab0 }: { id: string; tab0?: string }) {
  const { s, go, remaining } = useApp();
  const c = s.cases.find((x) => x.id === id);
  const [tab, setTab] = useState<(typeof TABS)[number][0]>((TABS.find(([k]) => k === tab0)?.[0]) ?? "summary");
  const [share, setShare] = useState(false);
  const [open, setOpen] = useState<Finding | null>(null);
  if (!c || !c.report) return <div className="grow col" style={{ minHeight: 0 }}><Header title="Report" back="cases" /><div className="page center muted" style={{ padding: 40 }}>This report isn't available for the selected profile.</div></div>;
  const r = c.report;
  const left = remaining(c.id);
  return (
    <div className="grow col" style={{ minHeight: 0 }}>
      <Header title={r.title} sub={`${s.profiles.find((p) => p.id === c.profileId)?.name} · prepared ${new Date(r.generatedAt).toLocaleDateString("en-IN", { day: "numeric", month: "short" })}`} back="cases" right={<><button className="ib" aria-label="Share or export" onClick={() => setShare(true)}><Link2 size={20} /></button></>} />
      <div className="scroll" style={{ paddingTop: 0 }}><div className="page wide">
        {r.partialNote && <div className="callout warn" style={{ marginBottom: 12 }}><AlertTriangle size={18} style={{ flex: "none" }} /><span>{r.partialNote}</span></div>}
        <div className="tabs" role="tablist">{TABS.map(([k, l]) => <button key={k} role="tab" aria-selected={tab === k} onClick={() => setTab(k)}>{l}</button>)}</div>
        <AnimatePresence mode="wait">
          <motion.div key={tab} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }} transition={{ duration: 0.18 }}>
            {tab === "summary" && <Summary c={c} onFind={() => setTab("findings")} />}
            {tab === "findings" && <Findings r={r} onOpen={setOpen} />}
            {tab === "timeline" && <Timeline c={c} />}
            {tab === "labs" && <Labs c={c} />}
            {tab === "evidence" && <Evidence c={c} />}
            {tab === "gaps" && <Gaps c={c} />}
            {tab === "doctor" && <Doctor c={c} />}
          </motion.div>
        </AnimatePresence>

        <div className="card row" style={{ marginTop: 22, background: "linear-gradient(135deg, var(--surface), var(--teal-soft))" }}>
          <div className="grow"><div className="h3">Questions about this report?</div><div className="xs muted">Ask Rohini · {left} of {QUESTION_LIMIT} questions left · no extra report used</div></div>
          <Btn kind="gold" onClick={() => go(`ask/${c.id}`)}>Ask Rohini <ArrowRight size={16} /></Btn>
        </div>
        <p className="xs faint center" style={{ marginTop: 14 }}>Rohini provides AI-assisted information to help you prepare for a conversation with a qualified doctor. It is not a diagnosis and does not replace medical care. In an emergency call 112 or 108.</p>
      </div></div>
      <FindingSheet f={open} onClose={() => setOpen(null)} c={c} />
      <ShareSheet open={share} onClose={() => setShare(false)} c={c} />
    </div>
  );
}

function Summary({ c, onFind }: { c: Case; onFind: () => void }) {
  const r = c.report!;
  const imp = r.findings.filter((f) => f.level === "important");
  return (
    <div className="col" style={{ gap: 16 }}>
      <section className="card col"><div className="eyebrow">In plain words</div>{r.summary.map((p, i) => <p key={i} style={{ fontSize: i === 0 ? "1.12rem" : "1rem" }} className={i === 0 ? "serif" : "muted"}>{p}</p>)}</section>
      <section className="col"><div className="row"><h2 className="h2 grow">Important findings</h2><Btn kind="quiet" small onClick={onFind}>All findings</Btn></div>
        {imp.map((f, i) => <motion.div key={f.id} initial={{ opacity: 0, x: -10 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: i * 0.1 }} className="finding important"><div className="row wrap"><KindTag k={f.kind} /><Chip tone="gold">{LEVEL[f.level][0]}</Chip></div><div className="h3" style={{ marginTop: 6 }}>{f.title}</div><p className="muted sm">{f.plain}</p></motion.div>)}</section>
      <section className="card col"><h2 className="h2">What this may mean</h2>{r.meaning.map((m, i) => <p key={i} className="muted">{m}</p>)}</section>
      <section className="card col"><h2 className="h2">Changes across your records</h2>{r.changes.map((x) => <div key={x.label} className="row wrap" style={{ borderTop: "1px solid var(--line)", paddingTop: 8 }}><div className="h3" style={{ minWidth: 130 }}>{x.label}</div><div className="grow sm muted">{x.before} → <b style={{ color: "var(--text)" }}>{x.after}</b></div><Chip tone="gold">{x.note}</Chip></div>)}</section>
      <section className="card col"><h2 className="h2">Preparing for your visit</h2><ol className="col muted" style={{ paddingLeft: 20, margin: 0 }}>{r.nextSteps.map((n, i) => <li key={i} style={{ color: n.startsWith("If the tightness") ? "var(--danger)" : undefined }}>{n}</li>)}</ol></section>
    </div>
  );
}

function Findings({ r, onOpen }: { r: NonNullable<Case["report"]>; onOpen: (f: Finding) => void }) {
  return (
    <div className="col">
      <div className="row wrap xs muted" style={{ gap: 8 }}>Source labels: {(Object.keys(KIND) as FindingKind[]).map((k) => <KindTag key={k} k={k} />)}</div>
      {r.findings.map((f) => (
        <button key={f.id} className={`finding ${f.level}`} onClick={() => onOpen(f)}>
          <div className="row wrap"><KindTag k={f.kind} /><Chip tone={LEVEL[f.level][1] as "gold" | "teal" | undefined}>{LEVEL[f.level][0]}</Chip></div>
          <div className="h3" style={{ marginTop: 6 }}>{f.title}</div><p className="muted sm">{f.plain}</p><div className="xs teal row" style={{ gap: 4, marginTop: 6 }}><FileText size={12} />{f.source.doc} · p.{f.source.page}<ArrowRight size={12} /></div>
        </button>
      ))}
    </div>
  );
}

function FindingSheet({ f, onClose, c }: { f: Finding | null; onClose: () => void; c: Case }) {
  const { go } = useApp();
  return (
    <Sheet open={!!f} onClose={onClose} label="Evidence">
      {f && (<>
        <div className="row"><KindTag k={f.kind} /><span className="grow" /><button className="ib" aria-label="Close" onClick={onClose}><X /></button></div>
        <h2 className="h2" style={{ margin: "6px 0 10px" }}>{f.title}</h2>
        <p>{f.plain}</p>
        <h3 className="h3" style={{ marginTop: 16 }}>Detail</h3><p className="muted sm">{f.detail}</p>
        <h3 className="h3" style={{ marginTop: 16 }}>Where this comes from</h3>
        <div className="card flat" style={{ marginTop: 6 }}><div className="row"><FileText className="teal" /><div className="grow"><div style={{ fontWeight: 600 }}>{f.source.doc}</div><div className="xs muted">Page {f.source.page}</div></div></div>{f.source.quote && <blockquote className="serif" style={{ margin: "10px 0 0", paddingLeft: 12, borderLeft: "3px solid var(--gold)" }}>“{f.source.quote}”</blockquote>}</div>
        {f.kind === "interpretation" && <div className="callout dashed sm" style={{ marginTop: 12 }}>This is an interpretation, not something a document states. Confirm it with your doctor.</div>}
        <div className="row wrap" style={{ marginTop: 16 }}><Btn kind="gold" onClick={() => { onClose(); go(`ask/${c.id}`); }}><HelpCircle size={16} />Ask about this</Btn><Btn kind="quiet" onClick={onClose}>Close</Btn></div>
      </>)}
    </Sheet>
  );
}

function Timeline({ c }: { c: Case }) {
  const r = c.report!;
  return <section className="card"><h2 className="h2" style={{ marginBottom: 14 }}>Your medical timeline</h2><div className="tl">{r.timeline.map((e, i) => <motion.div key={i} className={`ev ${e.kind}`} initial={{ opacity: 0, x: -8 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: i * 0.08 }}><div className="row"><span className="xs muted">{e.date}</span><KindTag k={e.kind} /></div><div>{e.label}</div></motion.div>)}</div></section>;
}

function Labs({ c }: { c: Case }) {
  const r = c.report!;
  return (
    <div className="col"><div className="grid2">{r.labs.map((l) => <div key={l.name} className="card flat"><div className="row"><div className="h3 grow">{l.name}</div><Chip tone={l.flag === "ok" ? "teal" : "gold"}>{l.flag === "ok" ? "In range" : l.flag === "high" ? "Above range" : "Below range"}</Chip></div><div className="serif" style={{ fontSize: "1.8rem" }}>{l.value} <span className="sm muted">{l.unit}</span></div><div className="xs muted">Reference {l.ref} (as printed on your report)</div><Spark values={l.history} dates={l.dates} flag={l.flag} /></div>)}</div>
      <section className="card"><h3 className="h3">Medicines mentioned</h3>{r.meds.map((m) => <div key={m.name} className="li"><Stethoscope className="teal" size={18} /><div><div style={{ fontWeight: 600 }}>{m.name}</div><div className="xs muted">{m.note}</div></div></div>)}</section></div>
  );
}

function Evidence({ c }: { c: Case }) {
  const r = c.report!;
  const [o, setO] = useState<string | null>(null);
  return (
    <div className="col"><section className="card"><h2 className="h2" style={{ marginBottom: 6 }}>Your documents</h2>{r.docs.map((d) => <div key={d.id}><button className="li" onClick={() => setO(o === d.id ? null : d.id)}><FileText className="teal" /><div className="grow"><div style={{ fontWeight: 600 }}>{d.name}</div><div className="xs muted">{d.type} · {d.pages} page{d.pages > 1 ? "s" : ""}</div></div>{d.quality === "partly-unclear" && <Chip tone="gold">Partly unclear</Chip>}<ChevronDown size={16} className="faint" style={{ transform: o === d.id ? "rotate(180deg)" : undefined }} /></button>{o === d.id && <div className="callout dashed sm" style={{ margin: "0 0 10px" }}><div>Findings drawn from this document: {r.findings.filter((f) => f.source.doc.startsWith(d.name.split(" (")[0])).map((f) => f.title).join(" · ") || "none"}</div></div>}</div>)}</section>
      <section className="card col"><h2 className="h2">How to read the labels</h2>{(Object.keys(KIND) as FindingKind[]).map((k) => <div key={k} className="row"><KindTag k={k} /><span className="sm muted">{{ document: "Stated in one of your documents, with page.", patient: "Something you told us. No document confirmed it.", calculated: "Worked out from your values, such as a trend.", interpretation: "Rohini's reading. Treat as a question, not a fact." }[k]}</span></div>)}</section>
      <section className="card col"><h3 className="h3">Areas of medicine involved</h3><div className="row wrap">{r.areas.map((a) => <Chip key={a} tone="teal">{a}</Chip>)}</div><p className="xs muted">Broad areas your doctor may consider. This is not a list of opinions from different doctors.</p></section></div>
  );
}

function Gaps({ c }: { c: Case }) {
  const r = c.report!;
  const Block = ({ t, items, cls }: { t: string; items: string[]; cls: string }) => <section className={`callout ${cls} col`} style={{ gap: 6 }}><h3 className="h3">{t}</h3><ul className="col muted sm" style={{ paddingLeft: 18, margin: 0, gap: 4 }}>{items.map((i) => <li key={i}>{i}</li>)}</ul></section>;
  return <div className="col"><Block t="What remains uncertain" items={r.uncertain} cls="warn" /><Block t="Where your records disagree" items={r.contradictions} cls="" /><Block t="Missing information that would help" items={r.missing} cls="dashed" /><div className="callout teal sm">Rohini never fills a gap with a guess. If something could not be read or was not provided, it is listed here instead.</div></div>;
}

function Doctor({ c }: { c: Case }) {
  const r = c.report!;
  const [brief, setBrief] = useState(false);
  return (
    <div className="col">
      <section className="card col"><h2 className="h2">Questions to discuss with your doctor</h2><ol className="col" style={{ paddingLeft: 20, margin: 0, gap: 8 }}>{r.questions.map((q, i) => <li key={i}>{q}</li>)}</ol></section>
      <div className="card row" style={{ background: "linear-gradient(135deg, var(--surface), var(--gold-soft))" }}><Stethoscope className="gold" /><div className="grow"><div className="h3">Doctor conversation brief</div><div className="xs muted">One page your doctor can read in two minutes.</div></div><Btn kind="gold" small onClick={() => setBrief(true)}>Open</Btn></div>
      <Sheet open={brief} onClose={() => setBrief(false)} label="Doctor conversation brief">
        <div className="row"><h2 className="h2 grow">Conversation brief</h2><SimTag>Sample layout</SimTag><button className="ib" aria-label="Close" onClick={() => setBrief(false)}><X /></button></div>
        <div className="paper" style={{ margin: "12px 0", fontSize: ".92rem" }}>
          <div style={{ fontSize: ".7rem", letterSpacing: ".14em", textTransform: "uppercase", opacity: 0.6 }}>Prepared with Rohini AI · patient-prepared summary, not a diagnosis</div>
          <h3 style={{ fontSize: "1.2rem", margin: "6px 0" }}>{r.title}</h3>
          <p><b>Patient says:</b> chest tightness on stairs for ~6 weeks, relieved by rest.</p>
          <p><b>Records show:</b> {r.changes.map((x) => `${x.label} ${x.after}`).join("; ")}.</p>
          <p><b>Not available:</b> {r.missing.slice(0, 3).join("; ")}.</p>
          <p><b>Top questions:</b></p><ol style={{ margin: 0, paddingLeft: 20 }}>{r.questions.slice(0, 3).map((q) => <li key={q}>{q}</li>)}</ol>
        </div>
        <Btn kind="ghost" block onClick={() => setBrief(false)}>Close</Btn>
      </Sheet>
    </div>
  );
}

/* ---- export & sharing: PREVIEWS ONLY. A policy decision on PDF export is pending (see decisions doc). ---- */
function ShareSheet({ open, onClose, c }: { open: boolean; onClose: () => void; c: Case }) {
  const { go, toast } = useApp();
  const [link, setLink] = useState(false);
  return (
    <Sheet open={open} onClose={onClose} label="Share or export">
      <div className="row"><h2 className="h2 grow">Share your report</h2><SimTag>Preview only</SimTag></div>
      <p className="muted sm" style={{ margin: "6px 0 10px" }}>Share with your doctor or a family member. You stay in control: links can be switched off at any time.</p>
      <button className="li" onClick={() => { onClose(); go(`pdf/${c.id}`); }}><Download className="teal" /><div className="grow"><div style={{ fontWeight: 600 }}>PDF preview</div><div className="xs muted">See how a printable copy would look</div></div></button>
      <button className="li" onClick={() => setLink(!link)}><Link2 className="teal" /><div className="grow"><div style={{ fontWeight: 600 }}>Private link for a doctor</div><div className="xs muted">Expires in 7 days · can be revoked</div></div></button>
      {link && <div className="callout teal sm row"><code className="grow" style={{ overflow: "hidden", textOverflow: "ellipsis" }}>https://preview.invalid/shared/demo-7days</code><Btn kind="ghost" small onClick={() => toast("Link copied (simulated)")}><Copy size={14} />Copy</Btn></div>}
      <button className="li" onClick={() => toast("Would open WhatsApp (not connected in preview)")}><MessageCircle className="teal" /><div className="grow">WhatsApp</div></button>
      <button className="li" onClick={() => toast("Would open email (not connected in preview)")}><Mail className="teal" /><div className="grow">Email</div></button>
      <button className="li" onClick={() => toast("Would open print dialog")}><Printer className="teal" /><div className="grow">Print</div></button>
      <Btn kind="quiet" block onClick={onClose}>Close</Btn>
    </Sheet>
  );
}

export function PdfPreview({ id }: { id: string }) {
  const { s } = useApp();
  const c = s.cases.find((x) => x.id === id);
  const p = s.profiles.find((x) => x.id === c?.profileId);
  if (!c?.report) return <div className="grow col"><Header title="PDF preview" back="cases" /></div>;
  const r = c.report;
  return (
    <div className="grow col" style={{ minHeight: 0 }}>
      <Header title="PDF preview" sub="How a printable copy would look" right={<SimTag>Not a real PDF</SimTag>} />
      <div className="scroll"><div className="page col" style={{ maxWidth: 640, gap: 14 }}>
        <div className="callout warn sm">Decision pending: earlier product rules removed report file export. This preview shows what it would look like if approved.</div>
        <div className="paper col" style={{ gap: 10 }}>
          <div className="row"><b style={{ fontFamily: "var(--sans)" }}>Rohini AI</b><span className="grow" /><span style={{ fontSize: ".75rem", opacity: 0.6 }}>Page 1 of 3</span></div>
          <h2 style={{ fontSize: "1.5rem", margin: 0 }}>{r.title}</h2>
          <div style={{ fontSize: ".85rem", opacity: 0.7 }}>{p?.name} · {p?.age} · {p?.sex} · Prepared {new Date(r.generatedAt).toLocaleDateString("en-IN")}</div>
          <hr style={{ border: 0, borderTop: "1px solid #ddd" }} />
          {r.summary.map((t, i) => <p key={i} style={{ margin: 0 }}>{t}</p>)}
          <h3 style={{ margin: "8px 0 0" }}>Important findings</h3>
          <ul style={{ margin: 0, paddingLeft: 18 }}>{r.findings.filter((f) => f.level === "important").map((f) => <li key={f.id}>{f.title} <span style={{ opacity: 0.55 }}>[{f.source.doc}, p.{f.source.page}]</span></li>)}</ul>
          <div style={{ fontSize: ".72rem", opacity: 0.6, borderTop: "1px solid #ddd", paddingTop: 8 }}>AI-assisted information to prepare for a conversation with a qualified doctor. Not a diagnosis. Synthetic demonstration data.</div>
        </div>
      </div></div>
    </div>
  );
}
