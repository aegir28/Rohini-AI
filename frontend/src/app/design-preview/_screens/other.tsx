"use client";
/* eslint-disable react/no-unescaped-entities */
import { BookHeart, CalendarPlus, Check, MapPin, Phone, Pill, Plus, Stethoscope } from "lucide-react";
import { useState } from "react";
import { useApp } from "../_lib/store";
import { Btn, Chip, Empty, Modal, SimTag, Spark } from "../_ui/kit";

export function HealthBook() {
  const { profileCases, active, go } = useApp();
  const rep = profileCases.find((c) => c.report)?.report;
  const docs = profileCases.flatMap((c) => c.report?.docs.map((d) => ({ ...d, case: c })) ?? []);
  return (
    <div className="scroll"><div className="page col" style={{ gap: 16 }}>
      <div className="callout teal sm"><BookHeart size={18} style={{ flex: "none" }} /><span>{active?.name.split(" ")[0]}'s Health Book keeps everything in one place: documents, results over time, medicines and your doctor questions.</span></div>
      {!rep ? <Empty icon={<BookHeart size={30} />} title="Your Health Book is empty" body="Start a case and Rohini will file your documents and results here." action={<Btn kind="gold" onClick={() => go("chat")}>Start a case</Btn>} /> : (<>
        <section className="card"><div className="row"><h3 className="h3 grow">Results over time</h3><Btn kind="quiet" small onClick={() => go("history")}>Full history</Btn></div><div className="grid2">{rep.labs.slice(0, 2).map((l) => <div key={l.name}><div className="xs muted">{l.name}</div><Spark values={l.history} dates={l.dates} flag={l.flag} /></div>)}</div></section>
        <section className="card"><h3 className="h3">Documents</h3>{docs.map((d, i) => <button key={i} className="li" onClick={() => go(`report/${d.case.id}`)}><Stethoscope className="teal" size={18} /><div className="grow"><div style={{ fontWeight: 600 }}>{d.name}</div><div className="xs muted">{d.type} · {d.pages} p.</div></div></button>)}</section>
        <button className="card flat click row" onClick={() => go("meds")}><Pill className="teal" /><div className="grow h3">Medication history</div></button>
      </>)}
    </div></div>
  );
}

export function Meds() {
  const { profileCases, active, toast } = useApp();
  const meds = profileCases.flatMap((c) => c.report?.meds ?? []);
  const [added, setAdded] = useState<string[]>([]);
  const [open, setOpen] = useState(false); const [n, setN] = useState("");
  return (
    <div className="scroll"><div className="page col" style={{ gap: 12 }}>
      <p className="muted sm">Medicines mentioned in {active?.name.split(" ")[0]}'s records, and ones you add yourself.</p>
      {[...meds.slice(0, 2).map((m) => ({ ...m, you: false })), ...added.map((a) => ({ name: a, note: "Added by you", you: true }))].map((m, i) => <div key={i} className="card flat row"><Pill className="teal" /><div className="grow"><div className="h3">{m.name}</div><div className="xs muted">{m.note}</div></div>{m.you && <Chip>You</Chip>}</div>)}
      {meds.length === 0 && added.length === 0 && <Empty icon={<Pill size={28} />} title="No medicines yet" body="Add one yourself, or attach a prescription to a case." />}
      <Btn kind="ghost" onClick={() => setOpen(true)}><Plus size={16} />Add a medicine</Btn>
      <div className="callout dashed xs">Rohini never tells you to start, stop or change a medicine. Always check with your doctor or pharmacist.</div>
      <Modal open={open} onClose={() => setOpen(false)} title="Add a medicine" actions={<><Btn kind="quiet" onClick={() => setOpen(false)}>Cancel</Btn><Btn kind="gold" disabled={n.trim().length < 2} onClick={() => { setAdded([...added, n.trim()]); setN(""); setOpen(false); toast("Medicine added (preview only)"); }}>Add</Btn></>}>
        <div className="field"><label htmlFor="mn">Name and strength</label><input id="mn" className="input" value={n} onChange={(e) => setN(e.target.value)} placeholder="e.g. Metformin 500 mg" /></div>
      </Modal>
    </div></div>
  );
}

const APPTS = [
  { id: "a1", with: "Dr. A. Rao (fictional)", what: "General physician", when: "Tue 8 Dec · 10:30", note: "Bring the original ECG and prescription" },
  { id: "a2", with: "Fictional Heart Clinic", what: "Cardiology consultation", when: "Fri 18 Dec · 16:00", note: "Ask about chest tightness on stairs" },
];
export function Appointments() {
  const { toast } = useApp();
  return (
    <div className="scroll"><div className="page col" style={{ gap: 12 }}>
      <div className="callout warn sm"><SimTag>Preview</SimTag><span>Rohini helps you prepare and remember appointments. It does <b>not</b> book them — booking with clinics is not connected.</span></div>
      {APPTS.map((a) => <div key={a.id} className="card col" style={{ gap: 4 }}><div className="row"><CalendarPlus className="teal" /><div className="grow"><div className="h3">{a.what}</div><div className="xs muted">{a.with}</div></div><Chip tone="teal">{a.when}</Chip></div><div className="sm muted">Prepare: {a.note}</div></div>)}
      <Btn kind="ghost" onClick={() => toast("Reminder saved on this device (simulated)")}><Plus size={16} />Add a reminder</Btn>
    </div></div>
  );
}

const CLINICS = [["Fictional City Hospital", "Cardiology · Medicine · 2.4 km", "24-hour emergency"], ["Sample Diagnostics Centre", "Laboratory · ECG · 1.1 km", "Opens 7:00"], ["Demo Family Clinic", "General practice · 0.8 km", "Opens 9:00"]];
export function Nearby() {
  const { toast } = useApp();
  return (
    <div className="scroll"><div className="page col" style={{ gap: 12 }}>
      <div className="callout warn sm"><SimTag>Fictional data</SimTag><span>Directory preview. Names, distances and hours are made up. Live location and listings are not connected.</span></div>
      <div className="card" style={{ height: 150, display: "grid", placeItems: "center", background: "repeating-linear-gradient(45deg, var(--surface2) 0 14px, var(--surface3) 14px 15px)" }}><MapPin className="gold" size={34} /></div>
      {CLINICS.map(([n, d, h]) => <div key={n} className="card flat row"><MapPin className="teal" /><div className="grow"><div className="h3">{n}</div><div className="xs muted">{d}</div></div><Chip>{h}</Chip><button className="ib" aria-label="Call (simulated)" onClick={() => toast("Would open the phone dialer")}><Phone size={18} /></button></div>)}
      <div className="callout danger sm">Emergency? Call <b>112</b> or <b>108</b> now. Don't search here.</div>
    </div></div>
  );
}

export function SecondOpinion() {
  const { profileCases, active, go } = useApp();
  const c = profileCases.find((x) => x.report);
  const [bring, setBring] = useState<Record<string, boolean>>({});
  const items = ["Original ECG printout", "Original prescriptions", "All lab reports in date order", "A list of every medicine and supplement", "Your Rohini report and questions"];
  return (
    <div className="scroll"><div className="page col" style={{ gap: 14 }}>
      <div><div className="eyebrow">Second-opinion preparation</div><h1 className="h1" style={{ fontSize: "2rem" }}>Walk in prepared</h1><p className="muted sm">For {active?.name}. A second opinion works best when the new doctor sees the whole picture.</p></div>
      <section className="card col"><h3 className="h3">Who to see</h3><p className="muted sm">A cardiologist (heart doctor) is usually the right next step for chest tightness on effort. Your family doctor can refer you.</p></section>
      <section className="card col"><h3 className="h3">What to bring</h3>{items.map((i) => <button key={i} className="row" role="checkbox" aria-checked={!!bring[i]} onClick={() => setBring({ ...bring, [i]: !bring[i] })}><span className="check" aria-checked={!!bring[i]}>{bring[i] && <Check size={15} />}</span><span style={{ textDecoration: bring[i] ? "line-through" : undefined, opacity: bring[i] ? 0.6 : 1 }}>{i}</span></button>)}</section>
      {c?.report && <section className="card col"><h3 className="h3">Your top questions</h3><ol className="muted sm" style={{ paddingLeft: 18, margin: 0 }}>{c.report.questions.slice(0, 3).map((q) => <li key={q}>{q}</li>)}</ol><Btn kind="ghost" onClick={() => go(`report/${c.id}`)}>Open the full report</Btn></section>}
    </div></div>
  );
}
