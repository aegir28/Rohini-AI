"use client";

import { AnimatePresence, motion } from "framer-motion";
import { ArrowRight, Check, ChevronLeft, ChevronRight, FileText, FlaskConical, Lock, Paperclip, Plus, ShieldCheck, Sparkles } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { MOCK_ACCOUNT, SYNTHETIC_NOTICE, TUTORIAL } from "../lib/constants";
import { useAuth } from "../auth/auth";
import { useAccount } from "../state/account";
import { Avatar, Btn, Mark, Sheet, Wordmark } from "../ui/kit";

function GoogleG() {
  return (
    <svg width="20" height="20" viewBox="0 0 48 48" aria-hidden>
      <path fill="#EA4335" d="M24 9.5c3.5 0 6.6 1.2 9.1 3.6l6.8-6.8C35.8 2.4 30.3 0 24 0 14.6 0 6.5 5.4 2.6 13.2l7.9 6.2C12.4 13.6 17.7 9.5 24 9.5z" />
      <path fill="#4285F4" d="M46.5 24.5c0-1.6-.1-3.1-.4-4.5H24v9h12.7c-.6 3-2.3 5.5-4.8 7.2l7.5 5.8c4.4-4.1 7.1-10.1 7.1-17.5z" />
      <path fill="#FBBC05" d="M10.5 28.6c-.5-1.4-.8-3-.8-4.6s.3-3.2.8-4.6l-7.9-6.2C.9 16.4 0 20.1 0 24s.9 7.6 2.6 10.8l7.9-6.2z" />
      <path fill="#34A853" d="M24 48c6.5 0 12-2.1 16-5.8l-7.5-5.8c-2.2 1.5-5 2.4-8.5 2.4-6.3 0-11.6-4.1-13.5-9.9l-7.9 6.2C6.5 42.6 14.6 48 24 48z" />
    </svg>
  );
}

/** The one and only sign-in screen: Google. (The old email/password, sign-up and reset screens redirect here.) */
export function Welcome() {
  const { mode, signInWithGoogle, mockSignIn } = useAuth();
  const [chooser, setChooser] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const start = async () => {
    setErr("");
    if (mode === "mock") { setChooser(true); return; }
    setBusy(true);
    try { await signInWithGoogle(); } catch { setErr("We couldn't open Google sign-in. Please try again."); setBusy(false); }
  };
  const pick = () => {
    setBusy(true);
    setTimeout(() => { mockSignIn({ email: MOCK_ACCOUNT.email, name: MOCK_ACCOUNT.name }); setChooser(false); setBusy(false); }, 700);
  };
  return (
    <div className="scroll" style={{ position: "relative", display: "flex" }}>
      <div className="gridbg" /><div className="hero-glow" />
      <div className="page col" style={{ justifyContent: "center", position: "relative", minHeight: "100%", gap: 22, padding: "24px 0" }}>
        <Wordmark />
        <motion.div initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} className="col" style={{ gap: 14 }}>
          <div className="eyebrow">Your complete medical picture</div>
          <h1 className="h1" style={{ fontSize: "clamp(2.2rem,6vw,3.4rem)" }}>Your complete medical picture, <span className="gold">finally connected.</span></h1>
          <p className="muted" style={{ fontSize: "1.08rem", maxWidth: 560 }}>One medical story. One clear picture, so you can walk into your next doctor conversation knowing exactly what to ask.</p>
        </motion.div>
        <div className="col" style={{ maxWidth: 420, gap: 12 }}>
          <button type="button" onClick={start} disabled={busy} className="btn block gbtn"><GoogleG /> Continue with Google</button>
          {err && <p role="alert" className="xs" style={{ color: "var(--danger)" }}>{err}</p>}
          <p className="xs faint row" style={{ gap: 6 }}><Lock size={13} /> Google is the only way to sign in. Rohini never sees your Google password.</p>
        </div>
        <div className="grid3" style={{ marginTop: 6 }}>
          {[["Tell your story", "Describe what's happening in your own words."], ["Add your records", "Reports, scans and prescriptions, all in one place."], ["Understand them", "A plain-language summary and questions for your doctor."]].map(([a, b], i) => (
            <motion.div key={a} className="card glass" initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.2 + i * 0.1 }}>
              <div className="eyebrow">0{i + 1}</div><h3 className="h3" style={{ margin: "4px 0" }}>{a}</h3><p className="muted sm">{b}</p>
            </motion.div>
          ))}
        </div>
        <div className="callout dashed xs"><FlaskConical size={16} className="gold" style={{ flex: "none" }} /><span>{SYNTHETIC_NOTICE}</span></div>
        <p className="xs faint">Rohini AI provides AI-assisted information to help you prepare for care. It is not a doctor and does not replace one.</p>
      </div>
      <Sheet open={chooser} onClose={() => !busy && setChooser(false)} label="Choose a Google account" mid>
        <div className="center col" style={{ alignItems: "center", gap: 4 }}>
          <GoogleG />
          <h2 className="h2" style={{ marginTop: 8 }}>Choose an account</h2>
          <p className="muted sm">to continue to Rohini AI</p>
        </div>
        <div style={{ marginTop: 14, borderTop: "1px solid var(--line)" }}>
          <button type="button" onClick={pick} disabled={busy} className="li">
            <Avatar p={{ name: MOCK_ACCOUNT.name, hue: 168 }} />
            <div className="grow"><div style={{ fontWeight: 600 }}>{MOCK_ACCOUNT.name}</div><div className="xs muted">{MOCK_ACCOUNT.email}</div></div>
            {busy && <span className="spin" style={{ width: 18, height: 18, border: "2px solid var(--line2)", borderTopColor: "var(--teal)", borderRadius: "50%" }} />}
          </button>
        </div>
        <p className="xs faint" style={{ marginTop: 10 }}>Simulated Google sign-in with a fictional account. In production this step is Google&apos;s own screen. Rohini receives only your name, email and profile picture.</p>
        <Btn kind="quiet" onClick={() => setChooser(false)} disabled={busy}>Cancel</Btn>
      </Sheet>
    </div>
  );
}

export function Consent() {
  const { consent, acceptConsent } = useAccount();
  const { signOut } = useAuth();
  const [a, setA] = useState(false);
  const [b, setB] = useState(false);
  const [more, setMore] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const accept = async () => {
    setBusy(true); setErr("");
    try { await acceptConsent(); } catch { setErr("We couldn't save your agreement. Please try again."); setBusy(false); }
  };
  const boxes: [boolean, (v: boolean) => void, string][] = [
    [a, setA, "I have read and agree to the Terms of Use and Privacy Policy."],
    [b, setB, "I understand Rohini gives AI-assisted information, not medical advice or a diagnosis."],
  ];
  return (
    <div className="scroll">
      <div className="page col" style={{ gap: 18, paddingTop: 14, maxWidth: 620 }}>
        <Wordmark size={18} />
        <div className="eyebrow">One-time agreement · asked once, not for every case</div>
        <h1 className="h1">Before we begin</h1>
        <div className="card col">
          <div className="row"><ShieldCheck className="teal" /><h3 className="h3">What Rohini is</h3></div>
          <p className="muted sm">Rohini helps you organise your medical records, understand your reports and prepare questions for a qualified doctor. It provides AI-assisted information. It is <b>not</b> a doctor, does not diagnose, and does not replace professional medical care. In an emergency call 112 or 108.</p>
          <div className="divider" />
          <div className="row"><Lock className="teal" /><h3 className="h3">What happens to your information</h3></div>
          <p className="muted sm">The documents and details you add are used to prepare your reports and answer your follow-up questions. They stay in your account, separated by family profile, and you can export or delete them at any time.</p>
          <div className="row wrap" style={{ gap: 4 }}>
            <button type="button" className="btn quiet" onClick={() => setMore(true)}>Read the full text <ArrowRight size={15} /></button>
            <Link href="/terms" className="btn quiet">Terms of Use</Link>
            <Link href="/privacy" className="btn quiet">Privacy Policy</Link>
          </div>
        </div>
        {boxes.map(([v, f, t], i) => (
          <button type="button" key={i} className="row cbrow" role="checkbox" aria-checked={v} onClick={() => f(!v)}>
            <span className="check" aria-checked={v}>{v ? <Check size={16} /> : null}</span><span>{t}</span>
          </button>
        ))}
        {consent && <p className="xs faint">Recorded against your account: consent version {consent.current.version}, policy {consent.current.policyVersion} and the time you agree. You will only be asked again if the policy materially changes.</p>}
        {err && <p role="alert" className="xs" style={{ color: "var(--danger)" }}>{err}</p>}
        <div className="row wrap"><Btn kind="gold" disabled={!(a && b) || busy} onClick={accept}>Agree and continue</Btn><Btn kind="quiet" onClick={signOut}>Decline and sign out</Btn></div>
        <div className="callout dashed xs"><FlaskConical size={16} className="gold" style={{ flex: "none" }} /><span>{SYNTHETIC_NOTICE}</span></div>
      </div>
      <Sheet open={more} onClose={() => setMore(false)} label="Full consent text">
        <h2 className="h2">Full text</h2>
        <p className="muted sm" style={{ margin: "10px 0" }}>This text is a placeholder until it has been reviewed by counsel against DPDP and the provider agreements. Until then Rohini remains in synthetic-data-only mode and must not be used with real medical records.</p>
        <Btn kind="ghost" block onClick={() => setMore(false)}>Close</Btn>
      </Sheet>
    </div>
  );
}

/* ---------------- Tutorial ---------------- */
function MiniProfiles() {
  const [sel, setSel] = useState(0);
  const ps = [["Asha", 168, 42], ["Rohan", 38, 45], ["Meera", 330, 71]] as const;
  return (
    <div className="col center" style={{ alignItems: "center", gap: 10 }}>
      <div className="xs faint">Try it: tap a profile</div>
      <div className="row" style={{ gap: 14 }}>
        {ps.map(([n, h, age], i) => (
          <motion.button type="button" key={n} whileTap={{ scale: 0.92 }} animate={{ scale: sel === i ? 1.1 : 1 }} onClick={() => setSel(i)} className="col" style={{ alignItems: "center", gap: 4 }} aria-pressed={sel === i}>
            <span style={{ borderRadius: 22, boxShadow: sel === i ? "0 0 0 3px var(--gold)" : "none" }}><Avatar p={{ name: n, hue: h }} size="lg" /></span>
            <span className="sm">{n}</span><span className="xs faint">{age}</span>
          </motion.button>
        ))}
        <div className="col" style={{ alignItems: "center", gap: 4 }}><span className="avatar lg" style={{ border: "2px dashed var(--line2)", color: "var(--muted)" }}><Plus /></span><span className="sm muted">Add</span></div>
      </div>
      <span className="chip teal">Up to 5 profiles · each kept separate</span>
    </div>
  );
}
function MiniChat() {
  const [n, setN] = useState(0);
  useEffect(() => { const t = setInterval(() => setN((x) => (x + 1) % 4), 1700); return () => clearInterval(t); }, []);
  return (
    <div className="card col" style={{ width: "100%", maxWidth: 340, gap: 8, background: "var(--surface2)" }}>
      <div className="bubble rohini sm">Tell me what&apos;s happening, in your own words.</div>
      {n >= 1 && <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="bubble user sm">Tight chest on stairs for six weeks…</motion.div>}
      {n >= 2 && <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="chip teal" style={{ alignSelf: "flex-end" }}><FileText size={12} /> lipid-profile.pdf</motion.div>}
      <div className="composer-in" style={{ padding: 4 }}><span className="ib" style={{ width: 36, height: 36 }}><Paperclip size={18} /></span><span className="muted sm grow">Type here…</span><span className="send" style={{ width: 36, height: 36 }}><ArrowRight size={16} /></span></div>
    </div>
  );
}
function MiniReport() {
  return (
    <div className="card col" style={{ width: "100%", maxWidth: 340, gap: 8, background: "var(--surface2)" }}>
      {[["Summary", "The few things that stand out", "gold"], ["Your doctor", "Could this be heart-related?", "teal"], ["Second opinion", "Is any test missing?", ""]].map(([t, x, c], i) => (
        <motion.div key={t} initial={{ opacity: 0, x: -10 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: i * 0.25 }} className={`finding ${c === "gold" ? "important" : ""}`} style={{ padding: 10 }}>
          <span className={`chip ${c}`}>{t}</span><div className="sm" style={{ marginTop: 4 }}>{x}</div>
        </motion.div>
      ))}
    </div>
  );
}
function Illustration({ k }: { k: string }) {
  if (k === "meet") {
    return (
      <div className="orbit" style={{ transform: "scale(.8)" }}>
        <div className="ring" /><div className="ring r2" /><div className="ring r3" />
        <div className="sat s1"><i /></div><div className="sat s2"><i /></div><div className="sat s3"><i /></div>
        <div className="core"><Mark size={46} /></div>
      </div>
    );
  }
  if (k === "family") return <MiniProfiles />;
  if (k === "chat") return <MiniChat />;
  return <MiniReport />;
}

/** Four screens, shown once (completion is saved on the account) and replayable from Settings. */
export function Tutorial({ replay }: { replay?: boolean }) {
  const { completeTutorial } = useAccount();
  const router = useRouter();
  const [i, setI] = useState(0);
  const [dir, setDir] = useState(1);
  const [busy, setBusy] = useState(false);
  const last = i === TUTORIAL.length - 1;
  const finish = async () => {
    if (replay) { router.replace("/settings"); return; }
    setBusy(true);
    try { await completeTutorial(); } catch { setBusy(false); }
  };
  const step = (d: number) => { setDir(d); setI((x) => Math.max(0, Math.min(TUTORIAL.length - 1, x + d))); };
  return (
    <div className="grow col" style={{ minHeight: 0, position: "relative" }}>
      <div className="hero-glow" />
      <div className="row" style={{ padding: "14px 18px", position: "relative" }}>
        <span className="eyebrow grow">{replay ? "Tutorial replay" : "Welcome"} · {i + 1} of {TUTORIAL.length}</span>
        <Btn kind="quiet" onClick={finish} disabled={busy}>Skip</Btn>
      </div>
      <div className="grow" style={{ position: "relative", overflow: "hidden", display: "flex" }}>
        <AnimatePresence mode="wait" custom={dir} initial={false}>
          <motion.div key={i} custom={dir} variants={{ in: (d: number) => ({ x: d * 60, opacity: 0 }), mid: { x: 0, opacity: 1 }, out: (d: number) => ({ x: d * -60, opacity: 0 }) }} initial="in" animate="mid" exit="out" transition={{ duration: 0.28 }} className="page col center" style={{ alignItems: "center", justifyContent: "center", gap: 26, padding: "0 20px", maxWidth: 560, margin: "auto" }}>
            <div style={{ minHeight: 230, display: "grid", placeItems: "center", width: "100%" }}><Illustration k={TUTORIAL[i].k} /></div>
            <div className="col" style={{ gap: 10 }}><h1 className="h1">{TUTORIAL[i].h}</h1><p className="muted" style={{ fontSize: "1.05rem" }}>{TUTORIAL[i].p}</p></div>
          </motion.div>
        </AnimatePresence>
      </div>
      <div className="col" style={{ alignItems: "center", gap: 16, padding: "10px 20px calc(24px + env(safe-area-inset-bottom))" }}>
        <div className="row" role="tablist" aria-label="Progress" style={{ gap: 8 }}>
          {TUTORIAL.map((_, k) => <motion.span key={k} role="tab" aria-selected={k === i} aria-label={`Screen ${k + 1}`} animate={{ width: k === i ? 28 : 8 }} style={{ height: 8, borderRadius: 8, background: k <= i ? "var(--gold)" : "var(--line2)" }} />)}
        </div>
        <div className="row" style={{ width: "100%", maxWidth: 420 }}>
          <Btn kind="ghost" onClick={() => step(-1)} disabled={i === 0} aria-label="Back"><ChevronLeft size={18} />Back</Btn>
          <span className="grow" />
          {last ? <Btn kind="gold" onClick={finish} disabled={busy}>{replay ? "Done" : "Get started"} <Sparkles size={16} /></Btn> : <Btn kind="gold" onClick={() => step(1)}>Next <ChevronRight size={18} /></Btn>}
        </div>
      </div>
    </div>
  );
}
