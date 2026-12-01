"use client";
/* eslint-disable react/no-unescaped-entities */
import { ArrowRight, Copy } from "lucide-react";
import { QUESTION_LIMIT } from "../_lib/data";
import { useApp } from "../_lib/store";
import { Btn, Header } from "../_ui/kit";

/** The whole report: a summary and two sets of questions. Everything else is deliberately out of scope for patients. */
export function ReportScreen({ id }: { id: string; tab0?: string }) {
  const { s, go, remaining, toast } = useApp();
  const c = s.cases.find((x) => x.id === id);
  if (!c || !c.report) return <div className="grow col" style={{ minHeight: 0 }}><Header title="Report" back="cases" /><div className="page center muted" style={{ padding: 40 }}>This report isn't available for the selected profile.</div></div>;
  const r = c.report;
  const left = remaining(c.id);
  const p = s.profiles.find((x) => x.id === c.profileId);
  const copy = (title: string, qs: string[]) => { try { navigator.clipboard?.writeText(`${title}\n` + qs.map((q, i) => `${i + 1}. ${q}`).join("\n")); } catch { /* ignore */ } toast("Questions copied"); };
  const List = ({ title, sub, qs }: { title: string; sub: string; qs: string[] }) => (
    <section className="card col">
      <div><h2 className="h2">{title}</h2><p className="muted sm">{sub}</p></div>
      <ol className="col" style={{ paddingLeft: 20, margin: 0, gap: 10, listStyle: "decimal" }}>{qs.map((q, i) => <li key={i}>{q}</li>)}</ol>
      <Btn kind="ghost" small onClick={() => copy(title, qs)} style={{ alignSelf: "flex-start" }}><Copy size={15} />Copy</Btn>
    </section>
  );
  return (
    <div className="grow col" style={{ minHeight: 0 }}>
      <Header title={r.title} sub={`${p?.name} · prepared ${new Date(r.generatedAt).toLocaleDateString("en-IN", { day: "numeric", month: "short" })}`} back="cases" />
      <div className="scroll"><div className="page col" style={{ gap: 16 }}>
        {r.partialNote && <div className="callout warn sm">{r.partialNote}</div>}
        <section className="card col"><div className="eyebrow">Summary</div>{r.summary.map((t, i) => <p key={i} style={{ fontSize: i === 0 ? "1.12rem" : "1rem" }} className={i === 0 ? "serif" : "muted"}>{t}</p>)}</section>
        <List title="Questions for your current doctor" sub="For the doctor who is treating you now." qs={r.questions} />
        <List title="Questions for a second-opinion doctor" sub="Take your records with you, so they can see the whole picture." qs={r.questionsSecond} />
        <div className="card row" style={{ background: "linear-gradient(135deg, var(--surface), var(--teal-soft))" }}>
          <div className="grow"><div className="h3">Questions about this report?</div><div className="xs muted">{left} of {QUESTION_LIMIT} questions left · no extra report used</div></div>
          <Btn kind="gold" onClick={() => go(`ask/${c.id}`)}>Ask Rohini <ArrowRight size={16} /></Btn>
        </div>
        <p className="xs faint center">Rohini provides AI-assisted information to help you prepare for a conversation with a qualified doctor. It is not a diagnosis and does not replace medical care. In an emergency call 112 or 108.</p>
      </div></div>
    </div>
  );
}
