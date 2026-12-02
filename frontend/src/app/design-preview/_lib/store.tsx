"use client";
/* eslint-disable react/no-unescaped-entities */
// ROHINI AI 2.0 — DESIGN PREVIEW. Local state + deterministic simulation layer. No network, no AI, no payments.
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import type { AppState, Attachment, Case, ChatMsg, ConsentRecord, FollowUp, Job, Notice, Profile, SimMode, Txn } from "./types";
import { CONSENT_VERSION, MAX_PROFILES, PACKS, POLICY_VERSION, QUESTION_LIMIT, SAMPLE_PROFILES, STAGES, makeReport, seedCases, simulateAnswer } from "./data";

const KEY = "rohini-preview-v1";
export const uid = (p = "x") => `${p}-${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`;

export function freshState(): AppState {
  return {
    signedIn: false, consent: [], tutorialDone: false, theme: "dark", lang: "English",
    profiles: [], activeId: null, profileChosen: false,
    cases: [], jobs: {}, fu: {}, credits: 0, txns: [], notices: [],
    sim: "normal", buyOutcome: "success",
    prefs: { push: true, email: false, reminders: true, reportReady: true },
    draft: { text: "", files: [] }, toast: null,
  };
}

/** What a brand-new demo account looks like right after Google sign-in. */
function accountSeed(): Partial<AppState> {
  const asha = SAMPLE_PROFILES[0];
  const cases = seedCases();
  return {
    signedIn: true, profiles: [asha], activeId: asha.id, credits: 1,
    cases: cases.filter((c) => c.profileId === asha.id),
    fu: {
      "c-asha-2": {
        asked: 3, topic: "report",
        msgs: [
          { id: "m1", role: "user", text: "Is my TSH normal?", ts: Date.now() - 86400000 * 30 },
          { id: "m2", role: "rohini", text: "Your TSH of 3.2 mIU/L is inside the usual range (0.4–4.0) and has been stable across your last four tests. Tiredness has many causes, so a normal TSH does not explain it — worth discussing with your doctor.", ts: Date.now() - 86400000 * 30, ref: "Finding 6 · Thyroid panel" },
          { id: "m3", role: "user", text: "What else could cause tiredness?", ts: Date.now() - 86400000 * 30 },
          { id: "m4", role: "rohini", text: "Common contributors include low haemoglobin or iron, poor sleep, low vitamin D or B12, and stress. Your records only include thyroid markers, so I cannot narrow it down.", ts: Date.now() - 86400000 * 30 },
          { id: "m5", role: "user", text: "Thanks.", ts: Date.now() - 86400000 * 30 },
          { id: "m6", role: "rohini", text: "You're welcome. You have 17 questions left on this report.", ts: Date.now() - 86400000 * 30 },
        ],
      },
    },
    notices: [
      { id: "n1", ts: Date.now() - 3600000 * 5, title: "Welcome to Rohini", body: "Your free report is ready to use. Tell us what's happening to begin.", read: false, route: "chat" },
      { id: "n2", ts: Date.now() - 86400000, title: "Report ready", body: "Your report “Chest tightness and your recent blood tests” is ready.", read: false, route: "report/c-asha-1" },
    ],
    txns: [{ id: "t0", ts: Date.now() - 86400000 * 40, label: "Free report on joining", amount: "₹0", credits: 1, status: "completed" }],
  };
}

interface Ctx {
  s: AppState;
  route: string;
  go: (r: string, o?: { replace?: boolean }) => void;
  back: () => void;
  set: (p: Partial<AppState> | ((s: AppState) => Partial<AppState>)) => void;
  toast: (t: string) => void;
  active: Profile | null;
  profileCases: Case[];
  // actions
  signIn: () => void;
  signOut: () => void;
  acceptConsent: () => void;
  switchProfile: (id: string) => void;
  addProfile: (p: Omit<Profile, "id" | "hue">) => string | null;
  editProfile: (id: string, p: Partial<Profile>) => void;
  deleteProfile: (id: string) => void;
  sendCase: (story: string, files: Attachment[]) => { ok: boolean; reason?: string; caseId?: string };
  reconnect: (caseId: string) => void;
  retryJob: (caseId: string) => void;
  askFollowUp: (caseId: string, text: string) => { ok: boolean; reason?: string };
  buy: (packId: string) => "success" | "pending" | "failure";
  resolvePending: (txnId: string, to: "completed" | "failed") => void;
  reset: () => void;
  jump: (route: string) => void;
  remaining: (caseId: string) => number;
}

const C = createContext<Ctx | null>(null);
export const useApp = () => {
  const v = useContext(C);
  if (!v) throw new Error("useApp outside provider");
  return v;
};

const INTERVAL: Record<SimMode, number> = { normal: 2100, slow: 6500, network: 2100, partial: 2100, fail: 2100 };

export function AppProvider({ children }: { children: React.ReactNode }) {
  const [s, setS] = useState<AppState>(freshState);
  const [route, setRoute] = useState("welcome");
  const [ready, setReady] = useState(false);
  const sRef = useRef(s);
  sRef.current = s;

  // hydrate
  useEffect(() => {
    try {
      const raw = localStorage.getItem(KEY);
      if (raw) setS({ ...freshState(), ...JSON.parse(raw), toast: null });
    } catch { /* storage unavailable: start fresh */ }
    const readHash = () => setRoute(window.location.hash.replace(/^#\/?/, "") || "splash");
    readHash();
    window.addEventListener("hashchange", readHash);
    setReady(true);
    return () => window.removeEventListener("hashchange", readHash);
  }, []);

  // persist
  useEffect(() => {
    if (!ready) return;
    try { localStorage.setItem(KEY, JSON.stringify({ ...s, toast: null })); } catch { /* ignore */ }
  }, [s, ready]);

  const set: Ctx["set"] = useCallback((p) => setS((cur) => ({ ...cur, ...(typeof p === "function" ? p(cur) : p) })), []);
  const go: Ctx["go"] = useCallback((r, o) => {
    const url = `#/${r}`;
    if (o?.replace) window.location.replace(url);
    else window.location.hash = url;
  }, []);
  const back = useCallback(() => { if (window.history.length > 1) window.history.back(); else go("home"); }, [go]);
  const toast = useCallback((text: string) => {
    const id = Date.now();
    setS((c) => ({ ...c, toast: { id, text } }));
    setTimeout(() => setS((c) => (c.toast?.id === id ? { ...c, toast: null } : c)), 3200);
  }, []);

  /* ---------- the simulated "backend job" ticker: progress comes only from persisted job events ---------- */
  useEffect(() => {
    if (!ready) return;
    const t = setInterval(() => {
      const cur = sRef.current;
      const now = Date.now();
      const running = Object.values(cur.jobs).filter((j) => j.state === "running" || j.state === "partial");
      if (!running.length) return;
      setS((st) => {
        let next = st;
        for (const j0 of Object.values(st.jobs)) {
          if (j0.state !== "running" && j0.state !== "partial") continue;
          if (now - j0.lastTick < INTERVAL[j0.mode]) continue;
          const j: Job = { ...j0, lastTick: now, events: [...j0.events] };
          const stage = j.stage + 1;
          // simulated failure modes
          if (j.mode === "network" && stage === 2 && !j.warned) {
            j.state = "stalled"; j.warned = true;
            j.events.push({ stage: j.stage, ts: now, label: "Connection lost — waiting to reconnect" });
            next = { ...next, jobs: { ...next.jobs, [j.caseId]: j } };
            continue;
          }
          if (j.mode === "fail" && stage === 3) {
            j.state = "failed"; j.stage = 2;
            j.events.push({ stage: 2, ts: now, label: "Analysis could not be completed" });
            const refunded = next.txns.some((x) => x.id === `ref-${j.caseId}`) ? next.txns : [{ id: `ref-${j.caseId}`, ts: now, label: "Report credit returned (analysis did not complete)", amount: "—", credits: 1, status: "refunded" as const }, ...next.txns];
            next = { ...next, credits: next.txns.some((x) => x.id === `ref-${j.caseId}`) ? next.credits : next.credits + 1, txns: refunded, cases: next.cases.map((c) => (c.id === j.caseId ? { ...c, status: "failed" } : c)), jobs: { ...next.jobs, [j.caseId]: j } };
            continue;
          }
          if (j.mode === "partial" && stage === 3 && !j.warned) {
            j.warned = true; j.state = "partial";
            j.events.push({ stage: 2, ts: now, label: "One document was hard to read — continuing with the rest" });
            next = { ...next, jobs: { ...next.jobs, [j.caseId]: j } };
            continue;
          }
          j.stage = stage; j.state = "running";
          j.events.push({ stage, ts: now, label: stage >= 5 ? "Report ready" : STAGES[stage - 1].title });
          if (stage >= 5) {
            j.state = "done";
            const cs = next.cases.find((c) => c.id === j.caseId);
            const hadWarn = !!j.warned && j.mode === "partial";
            const variant = cs && /thyroid|tired/i.test(cs.story) ? "thyroid" : cs && /sugar|diabet/i.test(cs.story) ? "sugar" : "cardio";
            const report = cs ? makeReport(variant, cs.story, cs.files.map((f) => f.name), hadWarn) : undefined;
            const notice: Notice = { id: uid("n"), ts: now, title: "Your report is ready", body: cs ? `“${cs.title}” is ready to read.` : "Your report is ready.", read: false, route: `report/${j.caseId}` };
            next = {
              ...next,
              cases: next.cases.map((c) => (c.id === j.caseId && report ? { ...c, status: "ready", report, title: report.title } : c)),
              notices: [notice, ...next.notices],
              fu: next.fu[j.caseId] ? next.fu : { ...next.fu, [j.caseId]: { asked: 0, msgs: [] } },
            };
          }
          next = { ...next, jobs: { ...next.jobs, [j.caseId]: j } };
        }
        return next;
      });
    }, 500);
    return () => clearInterval(t);
  }, [ready]);

  /* ---------- actions ---------- */
  const signIn = useCallback(() => {
    setS((c) => {
      if (c.profiles.length) return { ...c, signedIn: true, profileChosen: false };
      return { ...c, ...accountSeed(), consent: c.consent, tutorialDone: c.tutorialDone, profileChosen: false, draft: { text: "", files: [] } } as AppState;
    });
  }, []);
  const signOut = useCallback(() => { setS((c) => ({ ...c, signedIn: false, profileChosen: false })); window.location.hash = "#/welcome"; }, []);
  const acceptConsent = useCallback(() => {
    const rec: ConsentRecord[] = [
      { id: uid("cr"), version: CONSENT_VERSION, policy: POLICY_VERSION, ts: Date.now(), scope: "Terms of use and AI-assisted information notice" },
      { id: uid("cr"), version: CONSENT_VERSION, policy: POLICY_VERSION, ts: Date.now(), scope: "Processing of the medical information you add (privacy policy)" },
    ];
    setS((c) => ({ ...c, consent: rec }));
  }, []);
  const switchProfile = useCallback((id: string) => setS((c) => ({ ...c, activeId: id, profileChosen: true })), []);
  const addProfile: Ctx["addProfile"] = useCallback((p) => {
    const cur = sRef.current;
    if (cur.profiles.length >= MAX_PROFILES) return null;
    const used = new Set(cur.profiles.map((x) => x.id));
    const sample = SAMPLE_PROFILES.find((x) => x.name === p.name && !used.has(x.id));
    const id = sample?.id ?? uid("p");
    const hue = sample?.hue ?? [168, 38, 330, 205, 280, 12][cur.profiles.length % 6];
    setS((c) => ({ ...c, profiles: [...c.profiles, { ...p, id, hue }], cases: sample ? [...c.cases, ...seedCases().filter((k) => k.profileId === id)] : c.cases }));
    return id;
  }, []);
  const editProfile = useCallback((id: string, p: Partial<Profile>) => setS((c) => ({ ...c, profiles: c.profiles.map((x) => (x.id === id ? { ...x, ...p } : x)) })), []);
  const deleteProfile = useCallback((id: string) => {
    setS((c) => {
      const profiles = c.profiles.filter((x) => x.id !== id);
      const gone = new Set(c.cases.filter((k) => k.profileId === id).map((k) => k.id));
      const fu = { ...c.fu }; const jobs = { ...c.jobs };
      gone.forEach((k) => { delete fu[k]; delete jobs[k]; });
      return { ...c, profiles, cases: c.cases.filter((k) => k.profileId !== id), fu, jobs, activeId: c.activeId === id ? profiles[0]?.id ?? null : c.activeId, profileChosen: c.activeId === id ? false : c.profileChosen };
    });
  }, []);

  const sendCase: Ctx["sendCase"] = useCallback((story, files) => {
    const cur = sRef.current;
    if (!cur.activeId) return { ok: false, reason: "Choose a profile first." };
    if (!story.trim() && !files.length) return { ok: false, reason: "Tell us what's happening, or attach a document." };
    if (files.some((f) => f.state === "uploading")) return { ok: false, reason: "Please wait — your files are still uploading." };
    if (files.some((f) => f.state === "error")) return { ok: false, reason: "A file failed to upload. Retry or remove it, then send." };
    if (cur.credits < 1) return { ok: false, reason: "no-credits" };
    const id = uid("c");
    const first = story.trim().split(/[.!?\n]/)[0].slice(0, 60) || "Your records";
    const now = Date.now();
    const c: Case = { id, profileId: cur.activeId, title: first, createdAt: now, story: story.trim(), files: files.map((f) => ({ name: f.name, size: f.size, kind: f.kind })), status: "processing" };
    const job: Job = { caseId: id, stage: 1, state: "running", mode: cur.sim, lastTick: now, warned: false, events: [{ stage: 1, ts: now, label: STAGES[0].title }] };
    const txn: Txn = { id: uid("t"), ts: now, label: `Report: ${first}`, amount: "—", credits: -1, status: "completed" };
    setS((st) => ({ ...st, cases: [c, ...st.cases], jobs: { ...st.jobs, [id]: job }, credits: st.credits - 1, txns: [txn, ...st.txns], draft: { text: "", files: [] } }));
    return { ok: true, caseId: id };
  }, []);

  const reconnect = useCallback((caseId: string) => setS((c) => { const j = c.jobs[caseId]; if (!j) return c; return { ...c, jobs: { ...c.jobs, [caseId]: { ...j, state: "running", mode: "normal", lastTick: Date.now() - 1500, events: [...j.events, { stage: j.stage, ts: Date.now(), label: "Reconnected — resuming where we left off" }] } } }; }), []);
  const retryJob = useCallback((caseId: string) => setS((c) => {
    const j = c.jobs[caseId]; if (!j) return c;
    if (c.credits < 1) return c;
    return { ...c, credits: c.credits - 1, cases: c.cases.map((k) => (k.id === caseId ? { ...k, status: "processing" } : k)), txns: [{ id: uid("t"), ts: Date.now(), label: "Report (retry)", amount: "—", credits: -1, status: "completed" }, ...c.txns], jobs: { ...c.jobs, [caseId]: { ...j, state: "running", mode: "normal", stage: 1, lastTick: Date.now(), warned: false, events: [{ stage: 1, ts: Date.now(), label: "Retrying — resuming from your saved information" }] } } };
  }), []);

  const remaining = useCallback((caseId: string) => QUESTION_LIMIT - (sRef.current.fu[caseId]?.asked ?? 0), []);
  const askFollowUp: Ctx["askFollowUp"] = useCallback((caseId, text) => {
    const cur = sRef.current;
    const fu: FollowUp = cur.fu[caseId] ?? { asked: 0, msgs: [] };
    if (!text.trim()) return { ok: false };
    if (fu.asked >= QUESTION_LIMIT) return { ok: false, reason: "limit" };
    const lastR = [...fu.msgs].reverse().find((m) => m.role === "rohini");
    const ans = simulateAnswer(text, fu.topic, lastR?.text);
    const asked = fu.asked + 1;
    const left = QUESTION_LIMIT - asked;
    const now = Date.now();
    const u: ChatMsg = { id: uid("m"), role: "user", text: text.trim(), ts: now };
    const placeholder: ChatMsg = { id: uid("m"), role: "rohini", text: ans.text, ts: now + 1, ref: ans.ref, urgent: ans.urgent };
    // the question is counted on the "server" before the answer arrives (cannot be undone from the screen)
    setS((c) => ({ ...c, fu: { ...c.fu, [caseId]: { asked, topic: ans.topic, msgs: [...fu.msgs, u, placeholder] } } }));
    void left;
    return { ok: true };
  }, []);

  const buy: Ctx["buy"] = useCallback((packId) => {
    const pack = PACKS.find((p) => p.id === packId);
    const outcome = sRef.current.buyOutcome;
    if (!pack) return "failure";
    const t: Txn = { id: uid("t"), ts: Date.now(), label: `${pack.name} pack (simulated)`, amount: pack.label, credits: pack.reports, status: outcome === "success" ? "completed" : outcome === "pending" ? "pending" : "failed" };
    setS((c) => ({ ...c, txns: [t, ...c.txns], credits: outcome === "success" ? c.credits + pack.reports : c.credits }));
    return outcome;
  }, []);
  const resolvePending = useCallback((txnId: string, to: "completed" | "failed") => setS((c) => {
    const t = c.txns.find((x) => x.id === txnId); if (!t || t.status !== "pending") return c;
    return { ...c, txns: c.txns.map((x) => (x.id === txnId ? { ...x, status: to } : x)), credits: to === "completed" ? c.credits + t.credits : c.credits };
  }), []);

  const reset = useCallback(() => { setS(freshState()); window.location.hash = "#/welcome"; }, []);
  /** Preview-only: satisfy sign-in/consent/tutorial/profile gates so any screen can be opened directly. */
  const jump = useCallback((r: string) => {
    const publicRoutes = ["splash", "welcome", "signin", "signup", "google", "consent", "tutorial"];
    const root = r.split("/")[0];
    if (!publicRoutes.includes(root) && root !== "profiles") {
      setS((c) => {
        const base = c.signedIn ? c : { ...c, ...accountSeed() };
        return { ...base, consent: base.consent.length ? base.consent : [{ id: uid("cr"), version: CONSENT_VERSION, policy: POLICY_VERSION, ts: Date.now(), scope: "Terms of use and AI-assisted information notice" }, { id: uid("cr"), version: CONSENT_VERSION, policy: POLICY_VERSION, ts: Date.now(), scope: "Processing of the medical information you add (privacy policy)" }], tutorialDone: true, profileChosen: true, activeId: base.activeId ?? base.profiles[0]?.id ?? null } as AppState;
      });
    }
    if (root === "signin" || root === "signup" || root === "welcome") setS((c) => ({ ...c, signedIn: false }));
    window.location.hash = `#/${r}`;
  }, []);

  const active = s.profiles.find((p) => p.id === s.activeId) ?? null;
  const profileCases = useMemo(() => (active ? s.cases.filter((c) => c.profileId === active.id) : []), [s.cases, active]);

  const value: Ctx = { s, route, go, back, set, toast, active, profileCases, signIn, signOut, acceptConsent, switchProfile, addProfile, editProfile, deleteProfile, sendCase, reconnect, retryJob, askFollowUp, buy, resolvePending, reset, jump, remaining };
  if (!ready) return null;
  return <C.Provider value={value}>{children}</C.Provider>;
}
