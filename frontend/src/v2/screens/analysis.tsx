"use client";

import { AnimatePresence, motion } from "framer-motion";
import { AlertTriangle, ArrowRight, Check, CloudOff, Home, RotateCw, ShieldCheck } from "lucide-react";
import { useRouter, useSearchParams } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import { isNoCredits, patientApi, PatientApiError } from "../lib/api";
import { STAGE_CODES, STAGE_COPY } from "../lib/constants";
import { highestStageIndex, percentFromFeed, secondsSinceLastEvent, SLOW_AFTER_SECONDS, viewOf } from "../lib/progress";
import { caseHref } from "../lib/routes";
import type { ProgressFeed, ReportListItem } from "../lib/schemas";
import { useAccount } from "../state/account";
import { Btn, Header, Mark, useToast } from "../ui/kit";
import { DemoBanner } from "../ui/notices";

const POLL_MS = 1500;

/** Polls the progress feed for one case of the ACTIVE profile. The feed is the only source of truth, so a reload resumes exactly. */
export function useProgressFeed(profileId: string, caseId: string) {
  const [feed, setFeed] = useState<ProgressFeed | null>(null);
  const [failures, setFailures] = useState(0);
  const [missing, setMissing] = useState(false);
  const [nonce, setNonce] = useState(0);
  const manual = useRef(false);
  const finished = feed ? feed.state !== "running" : false;

  useEffect(() => {
    if (!caseId || finished) return;
    let live = true;
    let timer: ReturnType<typeof setTimeout>;
    const tick = async () => {
      const wasManual = manual.current;
      manual.current = false;
      try {
        const f = await patientApi.getProgress(profileId, caseId, wasManual ? { manual: true } : undefined);
        if (!live) return;
        setFeed(f);
        setFailures(0);
        if (f.state !== "running") return;
      } catch (e) {
        if (!live) return;
        if (e instanceof PatientApiError && (e.code === "NOT_FOUND" || e.code === "FORBIDDEN")) { setMissing(true); return; }
        setFailures((n) => n + 1);
      }
      timer = setTimeout(tick, POLL_MS);
    };
    void tick();
    return () => { live = false; clearTimeout(timer); };
  }, [profileId, caseId, finished, nonce]);

  const reconnect = useCallback(() => { manual.current = true; setFailures(0); setNonce((n) => n + 1); }, []);
  const restart = useCallback(() => { setFeed(null); setFailures(0); setNonce((n) => n + 1); }, []);
  return { feed, failures, missing, reconnect, restart };
}

export function Analysis() {
  const id = useSearchParams().get("id") ?? "";
  const { active, reloadCredits } = useAccount();
  const profile = active!;
  const router = useRouter();
  const toast = useToast();
  const { feed, failures, missing, reconnect, restart } = useProgressFeed(profile.id, id);
  const [info, setInfo] = useState<ReportListItem | null>(null);
  const [now, setNow] = useState(() => Date.now());
  const [retrying, setRetrying] = useState(false);
  const [retryErr, setRetryErr] = useState("");

  useEffect(() => { const t = setInterval(() => setNow(Date.now()), 1000); return () => clearInterval(t); }, []);
  useEffect(() => {
    let live = true;
    patientApi.listReports(profile.id).then((r) => live && setInfo(r.find((x) => x.caseId === id) ?? null), () => {});
    return () => { live = false; };
  }, [profile.id, id, feed?.state]);
  useEffect(() => { if (feed && feed.state !== "running") void reloadCredits(); }, [feed?.state, reloadCredits]); // eslint-disable-line react-hooks/exhaustive-deps

  if (missing || !id) {
    return <div className="grow col" style={{ minHeight: 0 }}><Header title="Report" back="/new" /><div className="page center muted" style={{ padding: 40 }}>This case isn&apos;t available for the selected profile.</div></div>;
  }
  const view = viewOf(feed, { pollFailures: failures });
  const hi = feed ? highestStageIndex(feed) : -1;
  const pct = feed ? percentFromFeed(feed) : 0;
  const done = view === "done";
  const stageIdx = Math.max(0, Math.min(hi, STAGE_CODES.length - 2));
  const slow = view === "running" && !!feed && secondsSinceLastEvent(feed, now) > SLOW_AFTER_SECONDS;
  const paused = view === "stalled" || view === "failed";

  const retry = async () => {
    setRetrying(true); setRetryErr("");
    try { await patientApi.retryCase(profile.id, id); restart(); void reloadCredits(); }
    catch (e) { setRetryErr(isNoCredits(e) ? "You're out of reports. Get more, then try again." : "We couldn't restart that. Please try again."); }
    setRetrying(false);
  };

  const title = done ? STAGE_COPY.ready.title : view === "failed" ? "We couldn't finish this report" : view === "stalled" ? "Connection lost" : STAGE_COPY[STAGE_CODES[stageIdx]].title;
  const sub = done ? STAGE_COPY.ready.sub : view === "failed" ? "Nothing was lost, and your report credit has been returned." : view === "stalled" ? "We'll pick up exactly where we stopped." : STAGE_COPY[STAGE_CODES[stageIdx]].sub;

  return (
    <div className="grow col" style={{ minHeight: 0, position: "relative" }}>
      <Header title={info?.title ?? "Your report"} sub={done ? "Complete" : "Preparing your report"} back="/new" />
      <div className="scroll"><div className="page col" style={{ gap: 18, maxWidth: 620 }}>
        <DemoBanner />
        <div style={{ position: "relative", padding: "12px 0 4px" }}>
          <div className={`orbit ${paused || done ? "paused" : ""}`}>
            <div className="ring" /><div className="ring r2" /><div className="ring r3" />
            <div className="sat s1"><i /></div><div className="sat s2"><i /></div><div className="sat s3"><i /></div>
            <div className="core">{done ? <motion.span initial={{ scale: 0 }} animate={{ scale: 1 }} transition={{ type: "spring", damping: 10 }}><Check size={40} strokeWidth={3} /></motion.span> : view === "failed" ? <AlertTriangle size={34} /> : view === "stalled" ? <CloudOff size={34} /> : <Mark size={44} />}</div>
          </div>
        </div>

        <div className="col center" style={{ alignItems: "center", gap: 6 }} aria-live="polite">
          <AnimatePresence mode="wait">
            <motion.h2 key={`${view}-${stageIdx}`} className="h2" initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -8 }}>{title}</motion.h2>
          </AnimatePresence>
          <p className="muted sm">{sub}</p>
        </div>

        <div className="col" style={{ gap: 6 }}>
          <div className="bar" role="progressbar" aria-valuenow={pct} aria-valuemin={0} aria-valuemax={100} aria-label="Report progress"><i style={{ width: `${pct}%` }} /></div>
          <div className="row xs muted"><span>{done ? "Done" : feed ? `Step ${stageIdx + 1} of ${STAGE_CODES.length - 1}` : "Connecting…"}</span><span className="grow" /><span>{pct}%</span></div>
        </div>

        {view === "stalled" && (
          <div className="callout warn" role="alert"><CloudOff size={18} style={{ flex: "none" }} /><div className="col" style={{ gap: 8 }}>
            <span>We can&apos;t reach Rohini right now. Your report keeps being prepared, and this screen will catch up when you&apos;re back online.</span>
            <div><Btn kind="gold" small onClick={reconnect}><RotateCw size={15} />Reconnect</Btn></div>
          </div></div>
        )}
        {view === "partial-warning" && <div className="callout warn"><AlertTriangle size={18} style={{ flex: "none" }} /><span><b>One document was hard to read.</b> We&apos;re continuing with the rest. You&apos;ll see a note on the report about what we couldn&apos;t use.</span></div>}
        {view === "failed" && (
          <div className="callout danger" role="alert"><AlertTriangle size={18} style={{ flex: "none" }} /><div className="col" style={{ gap: 8 }}>
            <span>Something went wrong while preparing your report. Your information is saved and your report credit has been returned.</span>
            {retryErr && <span className="xs">{retryErr}</span>}
            <div className="row wrap"><Btn kind="gold" small disabled={retrying} onClick={retry}><RotateCw size={15} />Try again</Btn><Btn kind="quiet" small onClick={() => router.push("/new")}>Back to chat</Btn></div>
          </div></div>
        )}
        {slow && <div className="callout teal"><ShieldCheck size={18} style={{ flex: "none" }} /><span>This is taking a little longer than usual. You don&apos;t need to wait here. Your report will be under Past reports when it&apos;s ready.</span></div>}

        <ol className="col" style={{ gap: 0, listStyle: "none", padding: 0, margin: 0 }} aria-label="Progress steps">
          {STAGE_CODES.slice(0, -1).map((code, i) => {
            const st = i < hi || done ? "done" : i === hi ? "now" : "todo";
            return (
              <li key={code} className={`stage ${st}`} aria-current={st === "now" ? "step" : undefined}>
                <span className="dot">{st === "done" ? <Check size={14} strokeWidth={3} /> : st === "now" && !paused ? <span className="spin" style={{ width: 10, height: 10, border: "2px solid var(--gold)", borderTopColor: "transparent", borderRadius: "50%" }} /> : null}</span>
                <div><div style={{ fontWeight: 600 }}>{STAGE_COPY[code].title}</div>{st === "now" && <div className="xs muted">{STAGE_COPY[code].sub}</div>}</div>
              </li>
            );
          })}
        </ol>

        <div className="row wrap" style={{ justifyContent: "center", gap: 12 }}>
          {done ? <Btn kind="gold" onClick={() => router.push(caseHref("report", id))}>View your report <ArrowRight size={18} /></Btn> : <Btn kind="ghost" onClick={() => { toast("We'll keep working. Find this under Past reports."); router.push("/reports"); }}><Home size={16} />Keep working in the background</Btn>}
        </div>
        <p className="xs faint center">You can close this screen or the app. Progress is saved with your case and shown here exactly as it happens.</p>
      </div></div>
    </div>
  );
}
