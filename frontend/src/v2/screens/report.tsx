"use client";

import { ArrowRight, FolderOpen, Loader2, AlertTriangle, ChevronRight, FileText, Paperclip, Phone, ShieldAlert } from "lucide-react";
import { useRouter, useSearchParams } from "next/navigation";
import { memo } from "react";
import { DISCLAIMER, PARTIAL_BANNER, QUESTION_LIMIT } from "../lib/constants";
import { patientApi, PatientApiError } from "../lib/api";
import { key, useSwr } from "../lib/swr";
import { caseHref, reportHref } from "../lib/routes";
import type { PatientReport, ReportListItem, SummarySource } from "../lib/schemas";
import { useAccount } from "../state/account";
import { Btn, Chip, Empty, Header, fmtDate } from "../ui/kit";
import { DemoBanner } from "../ui/notices";

export const SOURCE_LABEL: Record<SummarySource, string> = {
  you: "You told us",
  documents: "From your documents",
  calculated: "Calculated",
  interpretation: "Rohini's interpretation",
  your_information: "From what you shared",
  reference: "General background",
};

/** Always on the report, near the top. Fixed words (the stored report has no case-specific urgent text a patient may be shown). */
export const URGENT_HELP_TITLE = "When to get help urgently";
export const URGENT_HELP_BODY =
  "Call 112 or 108 now, or go to the nearest emergency department, if you have chest pain or tightness at rest or that lasts more than a few minutes, trouble breathing, fainting, sudden weakness, a drooping face or slurred speech, or bleeding that will not stop. If you are thinking of harming yourself, call Tele-MANAS 14416 (free, any time) or 112. If you are getting worse, do not wait for your appointment.";
function UrgentHelp() {
  return (
    <section className="callout danger col" aria-labelledby="urgent-help" data-testid="urgent-help" style={{ gap: 8, flexDirection: "column" }}>
      <h2 className="h3 row" id="urgent-help" style={{ gap: 8 }}><ShieldAlert size={18} style={{ flex: "none" }} />{URGENT_HELP_TITLE}</h2>
      <p style={{ margin: 0 }}>{URGENT_HELP_BODY}</p>
      <div className="row wrap" style={{ gap: 8 }}>
        <a className="btn gold" href="tel:112"><Phone size={14} /> Call 112</a>
        <a className="btn ghost" href="tel:108"><Phone size={14} /> Call 108</a>
      </div>
    </section>
  );
}

/** The case's own level, from the report's warning-sign check. Fixed words for each level; numbers that can be tapped. */
export const URGENCY_TEXT = {
  emergency: {
    title: "This may be an emergency",
    body: "Something in your records or your words can be a sign of an emergency. Call 112 or 108 now, or go to the nearest emergency department. Do not wait for an appointment.",
  },
  today: {
    title: "Please see a doctor today",
    body: "Something in your records or your words should be checked by a doctor today, not at a routine visit. If it gets worse, or you have chest pain, trouble breathing or you faint, call 112.",
  },
} as const;
function UrgencyCard({ level }: { level: "emergency" | "today" }) {
  const t = URGENCY_TEXT[level];
  return (
    <section className={`callout ${level === "emergency" ? "danger" : "warn"} col`} role="alert" aria-labelledby="urgency" data-testid={`urgency-${level}`} style={{ gap: 8, flexDirection: "column" }}>
      <h2 className="h3 row" id="urgency" style={{ gap: 8 }}><ShieldAlert size={18} style={{ flex: "none" }} />{t.title}</h2>
      <p style={{ margin: 0 }}>{t.body}</p>
      <div className="row wrap" style={{ gap: 8 }}>
        <a className={`btn ${level === "emergency" ? "gold" : "ghost"}`} href="tel:112"><Phone size={14} /> Call 112</a>
        <a className="btn ghost" href="tel:108"><Phone size={14} /> Call 108</a>
      </div>
    </section>
  );
}

function Questions({ title, sub, qs }: { title: string; sub: string; qs: string[] }) {
  return (
    <section className="card col" aria-labelledby={`q-${title.replace(/\W+/g, "-")}`}>
      <div><h2 className="h2" id={`q-${title.replace(/\W+/g, "-")}`}>{title}</h2><p className="muted sm">{sub}</p></div>
      <ol className="col" style={{ paddingLeft: 20, margin: 0, gap: 10, listStyle: "decimal" }}>{qs.map((q, i) => <li key={i}>{q}</li>)}</ol>
    </section>
  );
}

/** The whole report: a summary and two sets of questions, then a way to ask Rohini. Nothing else is shown to patients. */
export function ReportScreen() {
  const id = useSearchParams().get("id") ?? "";
  const { active } = useAccount();
  const router = useRouter();
  const profileId = active!.id;
  // A finished report never changes, so a copy younger than five minutes is shown without asking again (the profile id is part of the key).
  const { data: r, error } = useSwr<PatientReport>(key(profileId, "report", id), (signal) => patientApi.getReport(profileId, id, { signal }), { freshMs: 300_000 });
  const state: "loading" | "missing" | "notready" | "error" = !error ? "loading" : error instanceof PatientApiError && error.code === "NOT_READY" ? "notready" : error instanceof PatientApiError && (error.status === 404 || error.status === 403) ? "missing" : "error";

  if (!r) {
    return (
      <div className="grow col" style={{ minHeight: 0 }}>
        <Header title="Report" back="/reports" />
        <div className="page center muted" style={{ padding: 40 }}>
          {state === "loading" ? "Loading your report…" : state === "notready" ? <>This report isn&apos;t ready yet. <Btn kind="gold" onClick={() => router.replace(caseHref("analysis", id))}>See progress</Btn></> : state === "missing" ? "This report isn't available for the selected profile." : "We couldn't load this report. Please try again."}
        </div>
      </div>
    );
  }
  return (
    <div className="grow col" style={{ minHeight: 0 }}>
      <Header title={r.title} sub={`${active?.name} · prepared ${new Date(r.generatedAt).toLocaleDateString("en-IN", { day: "numeric", month: "short" })}`} back="/reports" />
      <div className="scroll"><div className="page col" style={{ gap: 16 }}>
        <DemoBanner />
        {r.urgency && <UrgencyCard level={r.urgency} />}
        <UrgentHelp />
        {(r.partial || r.partialNote) && <div className="callout warn sm" role="note" data-testid="partial-banner">{r.partialNote ?? PARTIAL_BANNER}</div>}
        <section className="card col" aria-labelledby="sum"><div className="eyebrow" id="sum">Summary</div>{r.summary.map((t, i) => (
          <p key={i} style={{ fontSize: i === 0 ? "1.12rem" : "1rem" }} className={i === 0 ? "serif" : "muted"}>
            {t.source && <span className="chip teal xs" data-testid="source-tag" style={{ marginRight: 8, verticalAlign: "2px" }}>{SOURCE_LABEL[t.source]}</span>}
            {t.flag && <span className={`chip ${t.flag === "missing" ? "" : "gold"}`} style={{ marginRight: 8, verticalAlign: "2px" }}>{t.flag === "missing" ? "Missing information" : "Not certain"}</span>}
            {t.text}
          </p>
        ))}</section>
        <Questions title="Questions for your current doctor" sub="For the doctor who is treating you now." qs={r.questionsCurrentDoctor} />
        <Questions title="Questions for a second-opinion doctor" sub="Take your records with you, so they can see the whole picture." qs={r.questionsSecondOpinion} />
        <div className="card row askcard">
          <div className="grow"><div className="h3">Questions about this report?</div><div className="xs muted">{r.questionsLeft} of {r.questionLimit} questions left · no extra report used</div></div>
          <Btn kind="gold" onClick={() => router.push(caseHref("ask", r.caseId))}>Ask Rohini <ArrowRight size={16} /></Btn>
        </div>
        <p className="xs faint center">{DISCLAIMER}</p>
      </div></div>
    </div>
  );
}

export const ReportRow = memo(function ReportRow({ c }: { c: ReportListItem }) {
  const router = useRouter();
  return (
    <button type="button" className="card click flat row" onClick={() => router.push(reportHref(c.caseId, c.status))}>
      <div className="rowicon" data-tone={c.status === "failed" ? "danger" : "teal"}>
        {c.status === "processing" ? <Loader2 className="spin teal" size={20} /> : c.status === "failed" ? <AlertTriangle size={20} style={{ color: "var(--danger)" }} /> : <FileText className="teal" size={20} />}
      </div>
      <div className="grow">
        <div className="h3 ellipsis">{c.title}</div>
        <div className="xs muted row wrap" style={{ gap: 8 }}>{fmtDate(c.createdAt)} · <Paperclip size={11} />{c.fileCount}
          {c.status === "processing" && <Chip tone="gold">In progress</Chip>}
          {c.status === "failed" && <Chip tone="danger">Needs retry</Chip>}
          {c.questionsLeft !== null && <Chip>{c.questionsLeft} of {QUESTION_LIMIT} questions left</Chip>}
        </div>
      </div>
      <ChevronRight className="faint" size={18} />
    </button>
  );
});

/** Past reports for the active profile only. */
export function ReportsList() {
  const { active } = useAccount();
  const router = useRouter();
  const profileId = active!.id;
  // Shown from the cache at once when there is one, then refreshed. Polls only while a report is still being prepared, and not in a background tab.
  const { data: items, error } = useSwr<ReportListItem[]>(key(profileId, "reports"), (signal) => patientApi.listReports(profileId, { signal }), {
    pollMs: (d) => (d && d.some((c) => c.status === "processing") ? 4000 : null),
  });
  const err = !!error;
  return (
    <div className="scroll"><div className="page col">
      <p className="muted sm">Reports for <b>{active?.name}</b></p>
      {err ? <p role="alert" className="muted">We couldn&apos;t load your reports. Please try again.</p> : items === null ? <p className="muted">Loading…</p> : items.length === 0 ? <Empty icon={<FolderOpen size={30} />} title="No reports yet" body="Tell Rohini what's happening and your report will appear here." action={<Btn kind="gold" onClick={() => router.push("/new")}>Start a case</Btn>} /> : items.map((c) => <ReportRow key={c.caseId} c={c} />)}
    </div></div>
  );
}
