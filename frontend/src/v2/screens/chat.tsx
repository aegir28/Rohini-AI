"use client";
/* eslint-disable @next/next/no-img-element -- previews of files the person just picked are local blob URLs, not optimisable images */

import { AnimatePresence, LazyMotion, m as motion } from "framer-motion";
import { AlertCircle, ArrowUp, Camera, File as FileIcon, FileText, FolderOpen, FlaskConical, Image as Img, Paperclip, RotateCw, Wallet, X } from "lucide-react";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import { effectiveApiMode } from "@/lib/environment";
import { isConsentRequired, isNoCredits, isPaused, isUrgentHelp, patientApi, type PickedFile } from "../lib/api";
import { ACCEPTED_FILE_TYPES, MAX_FILES, MAX_FILE_BYTES, STARTERS } from "../lib/constants";
import { caseHref } from "../lib/routes";
import { KEYS, local } from "../lib/storage";
import { screenUrgent, urgentReply } from "../lib/urgent";
import { useAccount } from "../state/account";
import { Btn, Sheet, firstName, loadMotionMax, useToast } from "../ui/kit";
import { DemoBanner, SyntheticNote, UrgentCard } from "../ui/notices";

export interface Att {
  key: string;
  file: PickedFile;
  state: "uploading" | "done" | "error";
  progress: number;
  uploadId?: string;
  previewUrl?: string;
}

const SAMPLE_FILES: PickedFile[] = [
  { name: "lipid-profile-nov-2026.pdf", size: 412_000, type: "application/pdf" },
  { name: "ecg-photo.jpg", size: 1_800_000, type: "image/jpeg" },
  { name: "prescription-oct.jpg", size: 2_400_000, type: "image/jpeg" },
  { name: "thyroid-panel.pdf", size: 286_000, type: "application/pdf" },
  { name: "scan-blurry-page.jpg", size: 3_100_000, type: "image/jpeg", failsOnce: true },
];

const extType = (name: string): string => (/\.pdf$/i.test(name) ? "application/pdf" : /\.png$/i.test(name) ? "image/png" : /\.jpe?g$/i.test(name) ? "image/jpeg" : "");
export function fileProblem(f: { name: string; size: number; type: string }): string | null {
  const t = f.type || extType(f.name);
  if (!(ACCEPTED_FILE_TYPES as readonly string[]).includes(t)) return `${f.name}: only PDF, JPG or PNG files can be attached.`;
  if (f.size <= 0) return `${f.name}: that file is empty.`;
  if (f.size > MAX_FILE_BYTES) return `${f.name}: files can be up to 20 MB.`;
  return null;
}
const sizeLabel = (n: number) => (n >= 1_000_000 ? `${(n / 1_000_000).toFixed(1)} MB` : `${Math.max(1, Math.round(n / 1000))} KB`);
const newKey = () => (typeof crypto !== "undefined" && crypto.randomUUID ? crypto.randomUUID() : `k-${Date.now()}-${Math.random().toString(36).slice(2)}`);

/** Multi-file attachments with live progress, retry and remove. Each file uploads on its own as soon as it is added. */
export function useAttachments(profileId: string, onChange: () => void) {
  const [items, setItems] = useState<Att[]>([]);
  const itemsRef = useRef<Att[]>([]);
  const removed = useRef(new Set<string>());
  const patch = useCallback((key: string, p: Partial<Att>) => {
    itemsRef.current = itemsRef.current.map((a) => (a.key === key ? { ...a, ...p } : a));
    setItems(itemsRef.current);
  }, []);

  const run = useCallback(async (key: string, file: PickedFile) => {
    patch(key, { state: "uploading", progress: 4 });
    try {
      const up = await patientApi.uploadFile(profileId, file, (percent: number) => patch(key, { progress: percent }));
      if (removed.current.has(key)) { void patientApi.discardUpload(profileId, up.id).catch(() => {}); return; }
      patch(key, { state: "done", progress: 100, uploadId: up.id });
    } catch {
      patch(key, { state: "error" });
    }
  }, [profileId, patch]);

  const add = useCallback((files: PickedFile[]): string[] => {
    const problems: string[] = [];
    let next = itemsRef.current;
    const started: { key: string; file: PickedFile }[] = [];
    for (const f of files) {
      const bad = fileProblem(f);
      if (bad) { problems.push(bad); continue; }
      if (next.some((a) => a.file.name === f.name && a.file.size === f.size)) { problems.push(`${f.name} is already attached.`); continue; }
      if (next.length >= MAX_FILES) { problems.push(`You can attach up to ${MAX_FILES} files per case.`); break; }
      const key = newKey();
      const type = f.type || extType(f.name);
      const previewUrl = f.blob && type.startsWith("image/") ? URL.createObjectURL(f.blob) : undefined;
      next = [...next, { key, file: { ...f, type }, state: "uploading", progress: 4, previewUrl }];
      started.push({ key, file: f });
    }
    itemsRef.current = next;
    setItems(next);
    started.forEach((s) => void run(s.key, s.file));
    onChange();
    return problems;
  }, [run, onChange]);

  const retry = useCallback((key: string) => {
    const a = itemsRef.current.find((x) => x.key === key);
    if (a) void run(key, a.file);
  }, [run]);
  const remove = useCallback((key: string) => {
    removed.current.add(key);
    const a = itemsRef.current.find((x) => x.key === key);
    if (a?.uploadId) void patientApi.discardUpload(profileId, a.uploadId).catch(() => {});
    if (a?.previewUrl) URL.revokeObjectURL(a.previewUrl);
    itemsRef.current = itemsRef.current.filter((x) => x.key !== key);
    setItems(itemsRef.current);
    onChange();
  }, [profileId, onChange]);
  const clear = useCallback(() => { itemsRef.current = []; setItems([]); }, []);
  return { items, add, retry, remove, clear };
}

/** The chat-first landing: tell your story, attach records right inside the composer, press Send. */
export function NewCaseChat() {
  const { active, credits, reloadCredits, reloadConsent } = useAccount();
  const router = useRouter();
  const toast = useToast();
  const profile = active!;
  const draftKey = `${KEYS.draft}.${profile.id}`;
  const [text, setText] = useState("");
  const [picker, setPicker] = useState(false);
  const [preview, setPreview] = useState<Att | null>(null);
  const [noCredit, setNoCredit] = useState(false);
  const [err, setErr] = useState("");
  const [sending, setSending] = useState(false);
  const [urgent, setUrgent] = useState<{ text: string; selfHarm: boolean; firm: boolean } | null>(null);
  /** The story the person has said is not happening now (only for loose wording; never for wording the server would also stop). */
  const acked = useRef("");
  const ta = useRef<HTMLTextAreaElement>(null);
  const fileInput = useRef<HTMLInputElement>(null);
  const camInput = useRef<HTMLInputElement>(null);
  const idem = useRef(newKey());
  const rotate = useCallback(() => { idem.current = newKey(); setErr(""); }, []);
  const att = useAttachments(profile.id, rotate);

  useEffect(() => { setText(local.get(draftKey) ?? ""); }, [draftKey]);
  useEffect(() => { if (text) local.set(draftKey, text); else local.remove(draftKey); }, [text, draftKey]);
  useEffect(() => { const el = ta.current; if (el) { el.style.height = "auto"; el.style.height = `${Math.min(160, el.scrollHeight)}px`; } }, [text]);

  const uploading = att.items.some((f) => f.state === "uploading");
  const failed = att.items.some((f) => f.state === "error");
  const can = (text.trim().length > 0 || att.items.length > 0) && !uploading && !sending;

  const pickFromInput = (list: FileList | null) => {
    if (!list || list.length === 0) return;
    const probs = att.add(Array.from(list).map((f) => ({ name: f.name, size: f.size, type: f.type, blob: f })));
    if (probs.length) setErr(probs[0]);
  };

  const send = async () => {
    if (sending) return;
    // FIRST, before the credit check, the upload checks and any network call: is this an emergency?
    const story = text.trim();
    const found = story ? screenUrgent(story) : null;
    if (found && !(!found.firm && acked.current === story)) {
      setNoCredit(false); setErr("");
      setUrgent({ text: urgentReply(found.category), selfHarm: found.category === "self_harm", firm: found.firm });
      return;
    }
    setUrgent(null);
    if (!text.trim() && att.items.length === 0) { setErr("Tell us what's happening, or attach a document."); return; }
    if (uploading) { setErr("Please wait. Your files are still uploading."); return; }
    if (failed) { setErr("A file failed to upload. Retry or remove it, then send."); return; }
    const fresh = await reloadCredits();
    if ((fresh ?? credits)?.balance !== undefined && (fresh ?? credits)!.balance < 1) { setNoCredit(true); return; }
    setSending(true); setErr("");
    try {
      const { caseId } = await patientApi.submitCase({ profileId: profile.id, story: text.trim(), uploadIds: att.items.map((a) => a.uploadId!).filter(Boolean), idempotencyKey: idem.current });
      local.remove(draftKey);
      void reloadCredits();
      router.replace(caseHref("analysis", caseId));
    } catch (e) {
      setSending(false);
      if (isUrgentHelp(e)) {
        // The server's own emergency wording wins over every other answer (credits, agreement, paused).
        setNoCredit(false); setErr("");
        setUrgent({ text: (e as Error).message, selfHarm: /14416|not alone/i.test((e as Error).message), firm: true });
      }
      else if (isPaused(e)) { setErr((e as Error).message + " Your message and files are saved."); }
      else if (isNoCredits(e)) { void reloadCredits(); setNoCredit(true); }
      else if (isConsentRequired(e)) { setErr("The agreement was updated. Please read it, then come back. Your message is saved."); void reloadConsent(); }
      else setErr("We couldn't start your report. Your message and files are saved. Please press Send again.");
    }
  };

  return (
    <div className="grow col" style={{ minHeight: 0 }}>
      <div className="scroll" style={{ display: "flex", flexDirection: "column" }}>
        <div className="page grow col" style={{ gap: 14 }}>
          <DemoBanner />
          <div className="msgs">
            <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} className="bubble rohini">
              Hello, I&apos;m here for {profile.owner ? "you" : firstName(profile.name)}. Tell me what&apos;s been happening: symptoms, worries, anything you&apos;ve been told. You can also attach reports and photos below. There&apos;s no form to fill in.
            </motion.div>
            {!text && att.items.length === 0 && (
              <div className="row wrap" style={{ alignSelf: "flex-start", gap: 8 }}>
                <span className="xs faint" style={{ width: "100%" }}>Examples</span>
                {STARTERS.map((q) => <button type="button" key={q} className="qchip" onClick={() => { setText(`${q}. `); rotate(); ta.current?.focus(); }}>{q}</button>)}
              </div>
            )}
          </div>
          <div className="grow" />
        </div>
      </div>

      <div className="composer">
        <LazyMotion features={loadMotionMax}>
        <AnimatePresence initial={false}>
          {att.items.length > 0 && (
            <motion.ul className="att" style={{ listStyle: "none", margin: "0 auto" }} initial={{ height: 0, opacity: 0 }} animate={{ height: "auto", opacity: 1 }} exit={{ height: 0, opacity: 0 }} aria-label="Attached files">
              {att.items.map((f) => (
                <motion.li layout key={f.key} className={`attc ${f.state === "error" ? "err" : ""}`} initial={{ scale: 0.8, opacity: 0 }} animate={{ scale: 1, opacity: 1 }} exit={{ scale: 0.8, opacity: 0 }}>
                  <button type="button" className="thumb" style={{ width: "100%", overflow: "hidden" }} onClick={() => setPreview(f)} aria-label={`Preview ${f.file.name}`}>
                    {f.previewUrl ? <img src={f.previewUrl} alt="" style={{ width: "100%", height: "100%", objectFit: "cover" }} /> : f.file.type === "application/pdf" ? <FileText size={26} /> : <Img size={26} />}
                  </button>
                  <div className="fname">{f.file.name}</div>
                  <div className="faint">{f.state === "done" ? `${sizeLabel(f.file.size)} · uploaded` : f.state === "error" ? "Upload failed" : `Uploading ${Math.round(f.progress)}%`}</div>
                  {f.state === "uploading" && <div className="bar" style={{ height: 4, marginTop: 6 }} role="progressbar" aria-valuenow={Math.round(f.progress)} aria-valuemin={0} aria-valuemax={100} aria-label={`Uploading ${f.file.name}`}><i style={{ width: `${f.progress}%` }} /></div>}
                  {f.state === "error" && <button type="button" className="chip danger" style={{ marginTop: 6 }} onClick={() => att.retry(f.key)}><RotateCw size={11} />Retry</button>}
                  <button type="button" className="xbtn" aria-label={`Remove ${f.file.name}`} onClick={() => att.remove(f.key)}><X size={14} /></button>
                </motion.li>
              ))}
            </motion.ul>
          )}
        </AnimatePresence>
        </LazyMotion>
        {urgent && <UrgentCard text={urgent.text} selfHarm={urgent.selfHarm} onClose={() => setUrgent(null)} onContinue={urgent.firm ? undefined : () => { acked.current = text.trim(); setUrgent(null); void send(); }} />}
        {err && <div className="callout danger sm" role="alert" style={{ maxWidth: 760, margin: "0 auto 8px" }}><AlertCircle size={16} style={{ flex: "none" }} />{err}</div>}
        <div className="composer-in">
          <button type="button" className="ib" aria-label="Attach documents or photos" onClick={() => setPicker(true)}><Paperclip size={22} /></button>
          <textarea ref={ta} rows={1} aria-label="Describe what's happening" placeholder="Describe what's happening, or attach your reports…" value={text} onChange={(e) => { setText(e.target.value); setUrgent(null); rotate(); }} onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey && can) { e.preventDefault(); void send(); } }} />
          <button type="button" className="send" aria-label="Send" disabled={!can} onClick={() => void send()}><ArrowUp size={22} /></button>
        </div>
        <div className="xs faint center" style={{ marginTop: 6 }}>{uploading ? "Waiting for uploads to finish…" : sending ? "Starting your report…" : `Pressing Send starts your report straight away. PDF, JPG, PNG · up to ${MAX_FILES} files.`}</div>
        <SyntheticNote />
        <input ref={fileInput} type="file" multiple hidden accept=".pdf,image/jpeg,image/png" onChange={(e) => { pickFromInput(e.target.files); e.target.value = ""; }} data-testid="file-input" />
        <input ref={camInput} type="file" accept="image/*" capture="environment" hidden onChange={(e) => { pickFromInput(e.target.files); e.target.value = ""; }} />
      </div>

      <Sheet open={picker} onClose={() => setPicker(false)} label="Attach files">
        <h2 className="h2">Attach to your case</h2>
        <div className="grid2" style={{ margin: "12px 0" }}>
          <button type="button" className="card flat click row" onClick={() => { setPicker(false); fileInput.current?.click(); }}><FolderOpen className="teal" /><div><div className="h3">Files</div><div className="xs muted">PDF, JPG, PNG · several at once</div></div></button>
          <button type="button" className="card flat click row" onClick={() => { setPicker(false); camInput.current?.click(); }}><Camera className="teal" /><div><div className="h3">Camera</div><div className="xs muted">Photograph a page</div></div></button>
        </div>
        {effectiveApiMode() === "mock" && (
          <>
            <div className="xs muted" style={{ marginBottom: 6 }}><span className="chip"><FlaskConical size={12} />Demo</span> sample files: pick several (fictional documents only)</div>
            {SAMPLE_FILES.map((f) => {
              const on = att.items.some((x) => x.file.name === f.name);
              return (
                <button type="button" key={f.name} className="li" onClick={() => { const p = att.add([f]); if (p.length) toast(p[0]); }} disabled={on}>
                  {f.type === "application/pdf" ? <FileText className="teal" /> : <Img className="teal" />}
                  <div className="grow"><div style={{ fontWeight: 600 }}>{f.name}</div><div className="xs muted">{sizeLabel(f.size)}{f.failsOnce ? " · fails once, then retry works" : ""}</div></div>
                  {on ? <span className="chip teal">Attached</span> : <span className="chip">Add</span>}
                </button>
              );
            })}
          </>
        )}
        <Btn kind="gold" block onClick={() => setPicker(false)} style={{ marginTop: 12 }}>Done</Btn>
      </Sheet>

      <Sheet open={!!preview} onClose={() => setPreview(null)} label="Attachment preview">
        {preview && (
          <>
            <div className="row"><h2 className="h2 grow" style={{ fontSize: "1.2rem" }}>{preview.file.name}</h2><button type="button" className="ib" onClick={() => setPreview(null)} aria-label="Close"><X /></button></div>
            <div className="paper" style={{ margin: "12px 0", minHeight: 220, display: "grid", placeItems: "center", textAlign: "center" }}>
              {preview.previewUrl ? <img src={preview.previewUrl} alt={`Preview of ${preview.file.name}`} style={{ maxWidth: "100%", maxHeight: 320 }} /> : (
                <div><FileIcon size={40} style={{ opacity: 0.5 }} /><div style={{ marginTop: 8 }}>{preview.file.type === "application/pdf" ? "PDF document" : "Photograph"}</div><div style={{ fontSize: ".8rem", opacity: 0.6 }}>{sizeLabel(preview.file.size)}</div></div>
              )}
            </div>
            <div className="row wrap"><Btn kind="danger" onClick={() => { att.remove(preview.key); setPreview(null); }}>Remove</Btn><Btn kind="quiet" onClick={() => setPreview(null)}>Close</Btn></div>
          </>
        )}
      </Sheet>

      <Sheet open={noCredit} onClose={() => setNoCredit(false)} label="No reports left" mid>
        <Wallet className="gold" size={30} />
        <h2 className="h2" style={{ margin: "8px 0" }}>You&apos;re out of reports</h2>
        <p className="muted" style={{ marginBottom: 16 }}>Each new analysis uses one report. Your message and files are saved, so nothing is lost. Get more, then press Send again. Reports you&apos;ve already received stay free to open, and follow-up questions don&apos;t use a report.</p>
        <div className="row wrap"><Btn kind="gold" onClick={() => { setNoCredit(false); router.push("/credits"); }}>See packages</Btn><Btn kind="quiet" onClick={() => setNoCredit(false)}>Not now</Btn></div>
      </Sheet>
    </div>
  );
}
