"use client";
/* eslint-disable react/no-unescaped-entities */
import { AnimatePresence, motion } from "framer-motion";
import { AlertCircle, ArrowUp, Camera, File, FileText, FolderOpen, Image as Img, Paperclip, RotateCw, Wallet, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { SAMPLE_FILES } from "../_lib/data";
import { uid, useApp } from "../_lib/store";
import type { Attachment, SimMode } from "../_lib/types";
import { Btn, Header, Sheet, SimTag } from "../_ui/kit";
import { ProfileSwitcher } from "../_ui/shell";

const STARTERS = ["I get chest tightness when I climb stairs", "Help me understand my blood test report", "Prepare me for a second opinion"];
const FAIL_FILE = { name: "scan-blurry-page.jpg", size: "3.1 MB", kind: "image" as const };
const MODES: [SimMode, string][] = [["normal", "Normal"], ["slow", "Slow"], ["network", "Network drop"], ["partial", "Partial failure"], ["fail", "Fails"]];

export function NewCaseChat() {
  const { s, set, sendCase, go, active, toast } = useApp();
  const { text, files } = s.draft;
  const [picker, setPicker] = useState(false);
  const [preview, setPreview] = useState<Attachment | null>(null);
  const [noCredit, setNoCredit] = useState(false);
  const [err, setErr] = useState("");
  const ta = useRef<HTMLTextAreaElement>(null);
  const setDraft = (d: Partial<typeof s.draft>) => set((c) => ({ draft: { ...c.draft, ...d } }));

  // resume anything left "uploading" if the page was reloaded mid-upload
  useEffect(() => { if (files.some((f) => f.state === "uploading")) set((c) => ({ draft: { ...c.draft, files: c.draft.files.map((f) => (f.state === "uploading" ? { ...f, progress: 40 } : f)) } })); /* eslint-disable-next-line */ }, []);
  // simulated upload progress (this is a local timer, not a network upload)
  useEffect(() => {
    if (!files.some((f) => f.state === "uploading")) return;
    const t = setInterval(() => set((c) => ({ draft: { ...c.draft, files: c.draft.files.map((f) => {
      if (f.state !== "uploading") return f;
      const p = Math.min(100, f.progress + 14 + Math.random() * 10);
      if (f.name === FAIL_FILE.name && !f.failedOnce && p > 55) return { ...f, state: "error" as const, progress: 55, failedOnce: true };
      return p >= 100 ? { ...f, progress: 100, state: "done" as const } : { ...f, progress: p };
    }) } })), 380);
    return () => clearInterval(t);
  }, [files, set]);

  useEffect(() => { const el = ta.current; if (el) { el.style.height = "auto"; el.style.height = Math.min(160, el.scrollHeight) + "px"; } }, [text]);

  const add = (f: { name: string; size: string; kind: "pdf" | "image" }) => {
    if (files.some((x) => x.name === f.name)) { toast("That file is already attached"); return; }
    if (files.length >= 10) { toast("You can attach up to 10 files per case"); return; }
    setDraft({ files: [...files, { id: uid("f"), ...f, state: "uploading", progress: 6 }] }); setErr("");
  };
  const remove = (id: string) => setDraft({ files: files.filter((f) => f.id !== id) });
  const retry = (id: string) => setDraft({ files: files.map((f) => (f.id === id ? { ...f, state: "uploading", progress: 8 } : f)) });
  const uploading = files.some((f) => f.state === "uploading");
  const can = (text.trim().length > 0 || files.length > 0) && !uploading;

  const send = () => {
    const r = sendCase(text, files);
    if (r.ok && r.caseId) go(`analysis/${r.caseId}`, { replace: true });
    else if (r.reason === "no-credits") setNoCredit(true);
    else setErr(r.reason ?? "Something needs attention.");
  };

  return (
    <div className="grow col" style={{ minHeight: 0 }}>
      <Header title="New case" back="home" right={<ProfileSwitcher />} />
      <div className="scroll" style={{ display: "flex", flexDirection: "column" }}>
        <div className="page grow col" style={{ gap: 14 }}>
          <div className="msgs">
            <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} className="bubble rohini">
              Hello{active ? `, I'm here for ${active.owner ? "you" : active.name.split(" ")[0]}` : ""}. Tell me what's been happening — symptoms, worries, anything you've been told. You can also attach reports and photos below. There's no form to fill in.
            </motion.div>
            {!text && files.length === 0 && (
              <div className="row wrap" style={{ alignSelf: "flex-start", gap: 8 }}>
                {STARTERS.map((q) => <button key={q} className="qchip" onClick={() => { setDraft({ text: q + ". " }); ta.current?.focus(); }}>{q}</button>)}
              </div>
            )}
          </div>
          <div className="grow" />
          <div className="callout dashed xs row wrap" style={{ gap: 10 }}>
            <SimTag>Prototype control</SimTag><span className="muted">How should the analysis behave after Send?</span>
            <select aria-label="Simulation mode" className="input" style={{ width: "auto", minHeight: 36, padding: "4px 10px" }} value={s.sim} onChange={(e) => set({ sim: e.target.value as SimMode })}>{MODES.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select>
          </div>
        </div>
      </div>

      <div className="composer">
        <AnimatePresence initial={false}>
          {files.length > 0 && (
            <motion.div className="att" initial={{ height: 0, opacity: 0 }} animate={{ height: "auto", opacity: 1 }} exit={{ height: 0, opacity: 0 }}>
              {files.map((f) => (
                <motion.div layout key={f.id} className={`attc ${f.state === "error" ? "err" : ""}`} initial={{ scale: 0.8, opacity: 0 }} animate={{ scale: 1, opacity: 1 }} exit={{ scale: 0.8, opacity: 0 }}>
                  <button className="thumb" style={{ width: "100%" }} onClick={() => setPreview(f)} aria-label={`Preview ${f.name}`}>{f.kind === "pdf" ? <FileText size={26} /> : <Img size={26} />}</button>
                  <div style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap", fontWeight: 600 }}>{f.name}</div>
                  <div className="faint">{f.state === "done" ? `${f.size} · uploaded` : f.state === "error" ? "Upload failed" : `Uploading ${Math.round(f.progress)}%`}</div>
                  {f.state === "uploading" && <div className="bar" style={{ height: 4, marginTop: 6 }}><i style={{ width: `${f.progress}%` }} /></div>}
                  {f.state === "error" && <button className="chip danger" style={{ marginTop: 6 }} onClick={() => retry(f.id)}><RotateCw size={11} />Retry</button>}
                  <button aria-label={`Remove ${f.name}`} onClick={() => remove(f.id)} style={{ position: "absolute", top: -8, right: -8, width: 26, height: 26, borderRadius: "50%", background: "var(--surface3)", border: "1px solid var(--line2)", display: "grid", placeItems: "center" }}><X size={14} /></button>
                </motion.div>
              ))}
            </motion.div>
          )}
        </AnimatePresence>
        {err && <div className="callout danger sm" role="alert" style={{ maxWidth: 760, margin: "0 auto 8px" }}><AlertCircle size={16} style={{ flex: "none" }} />{err}</div>}
        <div className="composer-in">
          <button className="ib" aria-label="Attach documents or photos" onClick={() => setPicker(true)}><Paperclip size={22} /></button>
          <textarea ref={ta} rows={1} aria-label="Describe what's happening" placeholder="Describe what's happening, or attach your reports…" value={text} onChange={(e) => { setDraft({ text: e.target.value }); setErr(""); }} onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey && can) { e.preventDefault(); send(); } }} />
          <button className="send" aria-label="Send" disabled={!can} onClick={send}><ArrowUp size={22} /></button>
        </div>
        <div className="xs faint center" style={{ marginTop: 6 }}>{uploading ? "Waiting for uploads to finish…" : "Pressing Send starts your report straight away. PDF, JPG, PNG · up to 10 files."}</div>
      </div>

      <Sheet open={picker} onClose={() => setPicker(false)} label="Attach files">
        <h2 className="h2">Attach to your case</h2>
        <div className="grid2" style={{ margin: "12px 0" }}>
          <button className="card flat click row" onClick={() => { add(SAMPLE_FILES[0]); setPicker(false); }}><FolderOpen className="teal" /><div><div className="h3">Files</div><div className="xs muted">PDF, JPG, PNG</div></div></button>
          <button className="card flat click row" onClick={() => { add({ name: "camera-photo-" + (files.length + 1) + ".jpg", size: "2.2 MB", kind: "image" }); setPicker(false); }}><Camera className="teal" /><div><div className="h3">Camera</div><div className="xs muted">Photograph a page</div></div></button>
        </div>
        <div className="xs muted" style={{ marginBottom: 6 }}><SimTag>Sample files</SimTag> pick several — fictional documents only</div>
        {[...SAMPLE_FILES, FAIL_FILE].map((f) => {
          const on = files.some((x) => x.name === f.name);
          return <button key={f.name} className="li" onClick={() => add(f)} disabled={on}>{f.kind === "pdf" ? <FileText className="teal" /> : <Img className="teal" />}<div className="grow"><div style={{ fontWeight: 600 }}>{f.name}</div><div className="xs muted">{f.size}{f.name === FAIL_FILE.name ? " · fails once, then retry works" : ""}</div></div>{on ? <span className="chip teal">Attached</span> : <span className="chip">Add</span>}</button>;
        })}
        <Btn kind="gold" block onClick={() => setPicker(false)} style={{ marginTop: 12 }}>Done</Btn>
      </Sheet>

      <Sheet open={!!preview} onClose={() => setPreview(null)} label="Attachment preview">
        {preview && (<>
          <div className="row"><h2 className="h2 grow" style={{ fontSize: "1.2rem" }}>{preview.name}</h2><button className="ib" onClick={() => setPreview(null)} aria-label="Close"><X /></button></div>
          <div className="paper" style={{ margin: "12px 0", minHeight: 220, display: "grid", placeItems: "center", textAlign: "center" }}>
            <div><File size={40} style={{ opacity: 0.5 }} /><div style={{ marginTop: 8 }}>{preview.kind === "pdf" ? "PDF document preview" : "Photograph preview"}</div><div style={{ fontSize: ".8rem", opacity: 0.6 }}>Placeholder — no real file is read in this prototype</div></div>
          </div>
          <div className="row wrap"><Btn kind="danger" onClick={() => { remove(preview.id); setPreview(null); }}>Remove</Btn><Btn kind="quiet" onClick={() => setPreview(null)}>Close</Btn></div>
        </>)}
      </Sheet>

      <Sheet open={noCredit} onClose={() => setNoCredit(false)} label="No reports left" mid>
        <Wallet className="gold" size={30} />
        <h2 className="h2" style={{ margin: "8px 0" }}>You're out of reports</h2>
        <p className="muted" style={{ marginBottom: 16 }}>Each new analysis uses one report. Your message and files are saved — nothing is lost. Get more, then press Send again. Reports you've already received stay free to open, and follow-up questions don't use a report.</p>
        <div className="row wrap"><Btn kind="gold" onClick={() => { setNoCredit(false); go("credits"); }}>See packages</Btn><Btn kind="quiet" onClick={() => setNoCredit(false)}>Not now</Btn></div>
      </Sheet>
    </div>
  );
}
