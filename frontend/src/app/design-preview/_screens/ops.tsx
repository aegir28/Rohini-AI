"use client";
/* eslint-disable react/no-unescaped-entities */
// Internal operator concept. NOT reachable from patient navigation. Shows aggregate, non-identifying numbers only.
import { Activity, Gauge, Lock, ShieldCheck } from "lucide-react";
import { Chip, Header, SimTag } from "../_ui/kit";

const Stat = ({ k, v, sub }: { k: string; v: string; sub?: string }) => <div className="stat"><div className="xs muted">{k}</div><div className="serif" style={{ fontSize: "1.8rem" }}>{v}</div>{sub && <div className="xs faint">{sub}</div>}</div>;

export function Ops() {
  return (
    <div className="grow col" style={{ minHeight: 0 }}>
      <Header title="Operator console (concept)" back="settings" right={<SimTag>Fictional numbers</SimTag>} />
      <div className="scroll"><div className="page wide col" style={{ gap: 14 }}>
        <div className="callout warn sm"><Lock size={18} style={{ flex: "none" }} />Internal design concept. Never linked from patient navigation; production access needs a server-checked operator role, step-up sign-in and audit logging. Shows aggregates only — no patient data, no prompts, no routing detail.</div>
        <div className="grid3"><Stat k="Jobs in the last 24 h" v="142" sub="3 retried · 1 failed" /><Stat k="Median time to report" v="4 m 12 s" sub="p95 9 m 40 s" /><Stat k="Median cost per report" v="₹6.80" sub="budget ₹12" /></div>
        <section className="card col"><div className="row"><Activity className="teal" /><h3 className="h3 grow">System health</h3><Chip tone="teal">All systems normal</Chip></div>{[["API", "Healthy"], ["Job queue", "Healthy"], ["Storage", "Healthy"], ["Payments", "Switched off (preview)"]].map(([a, b]) => <div key={a} className="li"><span className="grow">{a}</span><span className="muted sm">{b}</span></div>)}</section>
        <section className="card col"><div className="row"><Gauge className="teal" /><h3 className="h3 grow">Evaluation bench</h3><Chip>Last run: synthetic set</Chip></div><p className="muted sm">Regression results on synthetic cases only. These are <b>not</b> clinical-accuracy figures; clinician-reviewed holdout results will be reported separately once they exist.</p>
          <div className="grid2">{[["Unsupported-claim rate", "tracked"], ["Citation correctness", "tracked"], ["Critical finding recall", "tracked"], ["Safety violations", "0 open"]].map(([a, b]) => <div key={a} className="stat row"><span className="grow sm">{a}</span><b>{b}</b></div>)}</div></section>
        <section className="card col"><div className="row"><ShieldCheck className="teal" /><h3 className="h3 grow">Release gates</h3></div>{[["Security review", "open"], ["Provider data terms", "open"], ["Clinician validation", "open"], ["Legal / DPDP review", "open"]].map(([a, b]) => <div key={a} className="li"><span className="grow">{a}</span><Chip tone="gold">{b}</Chip></div>)}<p className="xs muted">While any gate is open, real patient data stays blocked.</p></section>
      </div></div>
    </div>
  );
}
