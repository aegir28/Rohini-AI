"use client";

import { useState } from "react";
import Link from "next/link";
import { Check, Copy, Inbox, MessageCircle, Printer } from "lucide-react";
import { Button } from "@/components/ui/button";
import { ApplyClinic } from "@/components/appointments/apply-clinic";
import { ClinicAppointments } from "@/components/appointments/clinic-appointments";
import { ClinicToday } from "@/components/appointments/clinic-today";
import { ClinicBillingCard } from "@/components/clinic/clinic-billing";
import { ClinicScheduleCard } from "@/components/clinic/clinic-schedule";
import { ClinicQr, printClinicSign } from "@/components/clinic/clinic-qr";
import { EmptyState, LoadingState } from "@/components/medical/states";
import type { ClinicSummary } from "@/domain/clinic";
import { useClinicInbox, useClinicStats, useMyClinics } from "@/features/clinic/hooks";
import { useUiLang } from "@/features/family/language";
import { clinicCaseHref } from "@/lib/clinic-paths";
import { clinicInstallLink } from "@/lib/links";
import { tcl } from "@/i18n/clinic-text";
import { cn } from "@/lib/utils";

type Lang = ReturnType<typeof useUiLang>;

const LOCALES: Record<Lang, string> = { en: "en-IN", hi: "hi-IN", hinglish: "en-IN" };

/** "20 minutes ago", "3 hours ago", "yesterday": in the person's own language where there is one. */
function when(iso: string, lang: Lang, now = Date.now()): string {
  const minutes = Math.round((new Date(iso).getTime() - now) / 60_000);
  const rtf = new Intl.RelativeTimeFormat(LOCALES[lang], { numeric: "auto" });
  if (Math.abs(minutes) < 60) return rtf.format(minutes, "minute");
  if (Math.abs(minutes) < 24 * 60) return rtf.format(Math.round(minutes / 60), "hour");
  return rtf.format(Math.round(minutes / (24 * 60)), "day");
}

function StatusLine({ clinic, lang }: { clinic: ClinicSummary; lang: Lang }) {
  let text: string;
  let tone = "bg-secondary text-secondary-foreground";
  if (clinic.subscriptionStatus === "active") text = tcl("clinic.active", {}, lang);
  else if (clinic.subscriptionStatus === "past_due") {
    text = tcl("clinic.pastDue", {}, lang);
    tone = "bg-destructive/10 text-destructive";
  } else if (clinic.subscriptionStatus === "cancelled") {
    text = tcl("clinic.cancelled", {}, lang);
    tone = "bg-destructive/10 text-destructive";
  } else if (clinic.accepting) text = tcl("clinic.trial", { n: clinic.trialDaysLeft ?? 0 }, lang);
  else {
    text = tcl("clinic.trialOver", {}, lang);
    tone = "bg-destructive/10 text-destructive";
  }
  return (
    <p className={cn("rounded-xl px-3 py-2 text-sm font-medium", tone)} data-testid="clinic-status">
      {text}
    </p>
  );
}

function Tile({ value, label, testId }: { value: number; label: string; testId: string }) {
  return (
    <div className="surface p-4" data-testid={testId}>
      <p className="font-heading text-3xl text-ink">{value}</p>
      <p className="text-sm text-muted-foreground">{label}</p>
    </div>
  );
}

function Stats({ partnerId, lang }: { partnerId: string; lang: Lang }) {
  const stats = useClinicStats(partnerId);
  if (stats.status === "loading" && !stats.data) return <LoadingState rows={1} />;
  const s = stats.data;
  if (!s) return null;
  return (
    <section aria-label={tcl("clinic.statsTitle", {}, lang)} className="space-y-3">
      <h2 className="font-heading text-lg text-ink">{tcl("clinic.statsTitle", {}, lang)}</h2>
      <div className="grid gap-3 sm:grid-cols-3">
        <Tile value={s.received} label={tcl("clinic.received", {}, lang)} testId="stat-received" />
        <Tile value={s.opened} label={tcl("clinic.opened", {}, lang)} testId="stat-opened" />
        <Tile value={s.estimatedMinutesSaved} label={tcl("clinic.saved", {}, lang)} testId="stat-saved" />
      </div>
      <p className="text-sm text-muted-foreground">{tcl("clinic.savedNote", {}, lang)}</p>
      {s.nearbyViewed + s.nearbyCalled + s.nearbyDirections + s.nearbyBooked > 0 && (
        <p className="text-sm text-muted-foreground" data-testid="stat-nearby">
          {tcl("clinic.nearbyTitle", {}, lang)}: {tcl("clinic.nearbyViewed", {}, lang)} {s.nearbyViewed} ·{" "}
          {tcl("clinic.nearbyCalled", {}, lang)} {s.nearbyCalled} · {tcl("clinic.nearbyDirections", {}, lang)}{" "}
          {s.nearbyDirections} · {tcl("clinic.nearbyBooked", {}, lang)} {s.nearbyBooked}
        </p>
      )}
    </section>
  );
}

/** The link a patient opens to send this clinic their case: shared on WhatsApp, or kept at reception. */
function ShareCard({ clinic, lang }: { clinic: ClinicSummary; lang: Lang }) {
  const [copied, setCopied] = useState(false);
  const link = clinicInstallLink(clinic.code);
  const whatsapp = `https://wa.me/?text=${encodeURIComponent(tcl("clinic.whatsappText", { clinic: clinic.label, link, code: clinic.code }, lang))}`;
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(link);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      /* clipboard may be unavailable; the link is shown in full, so it can still be selected by hand */
    }
  };
  return (
    <section className="surface space-y-3 p-5" data-testid="clinic-share">
      <h2 className="font-heading text-lg text-ink">{tcl("clinic.shareTitle", {}, lang)}</h2>
      <p className="text-sm text-muted-foreground">{tcl("clinic.shareBody", {}, lang)}</p>
      <p className="rounded-lg bg-secondary px-3 py-2" data-testid="clinic-code">
        <span className="text-sm text-muted-foreground">{tcl("clinic.codeLabel", {}, lang)}: </span>
        <span className="font-mono text-lg font-bold tracking-widest">{clinic.code}</span>
      </p>
      <p className="break-all text-xs text-muted-foreground" data-testid="clinic-link">
        {link}
      </p>
      <div className="flex flex-wrap items-center gap-4">
        <ClinicQr link={link} label={tcl("clinic.qrLabel", { clinic: clinic.label }, lang)} className="size-40 rounded-lg border" />
        <p className="max-w-xs text-sm text-muted-foreground">{tcl("clinic.qrTest", {}, lang)}</p>
      </div>
      <div className="flex flex-wrap gap-2">
        <Button variant="outline" onClick={() => void copy()}>
          {copied ? <Check aria-hidden className="size-4" /> : <Copy aria-hidden className="size-4" />}
          {copied ? tcl("clinic.copied", {}, lang) : tcl("clinic.copy", {}, lang)}
        </Button>
        <a
          href={whatsapp}
          target="_blank"
          rel="noreferrer"
          className="inline-flex h-10 items-center gap-2 rounded-full bg-primary px-5 text-sm font-medium text-primary-foreground transition-colors hover:bg-primary/90"
        >
          <MessageCircle aria-hidden className="size-4" /> {tcl("clinic.whatsapp", {}, lang)}
        </a>
        <Button
          variant="outline"
          onClick={() => printClinicSign({ clinic: clinic.label, line: tcl("clinic.signLine", { clinic: clinic.label, code: clinic.code }, lang), link, code: clinic.code })}
        >
          <Printer aria-hidden className="size-4" /> {tcl("clinic.print", {}, lang)}
        </Button>
      </div>
    </section>
  );
}

function InboxList({ clinic, lang }: { clinic: ClinicSummary; lang: Lang }) {
  const inbox = useClinicInbox(clinic.id);
  return (
    <section className="space-y-3" aria-label={tcl("clinic.inboxTitle", {}, lang)}>
      <h2 className="font-heading text-lg text-ink">{tcl("clinic.inboxTitle", {}, lang)}</h2>
      {inbox.status === "loading" && !inbox.data && <LoadingState rows={2} />}
      {inbox.data && inbox.data.length === 0 && <EmptyState icon={Inbox} title={tcl("clinic.inboxEmpty", {}, lang)} />}
      {inbox.data && inbox.data.length > 0 && (
        <ul className="space-y-2">
          {inbox.data.map((item) => (
            <li key={item.id} className="surface flex flex-wrap items-center justify-between gap-3 p-4" data-testid="inbox-item">
              <div className="min-w-0 space-y-0.5">
                <p className="font-medium" data-testid="inbox-label">
                  {item.patientLabel ?? tcl("clinic.aPatient", {}, lang)}
                </p>
                <p className="flex items-center gap-2 text-sm text-muted-foreground">
                  {tcl("clinic.receivedAt", { when: when(item.receivedAt, lang) }, lang)}
                  <span
                    className={cn(
                      "rounded-full px-2 py-0.5 text-xs font-bold",
                      item.opened ? "bg-secondary text-secondary-foreground" : "bg-primary text-primary-foreground",
                    )}
                  >
                    {item.opened ? tcl("clinic.openedTag", {}, lang) : tcl("clinic.new", {}, lang)}
                  </span>
                </p>
              </div>
              <Link
                href={clinicCaseHref(clinic.id, item.id)}
                className="inline-flex h-9 items-center rounded-full border px-4 text-sm font-medium transition-colors hover:bg-foreground/5"
              >
                {tcl("clinic.openCase", {}, lang)}
              </Link>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

/**
 * A clinic's own workspace: whether its plan is running, its numbers for the last 30 days, the link patients use
 * to send it a case, and the cases that have arrived. Shown only to the clinic's own members.
 */
export function ClinicWorkspace() {
  const lang = useUiLang();
  const clinics = useMyClinics();
  if (clinics.status === "loading" && !clinics.data) return <LoadingState rows={3} />;
  if (!clinics.data || clinics.data.length === 0) {
    // Not a member of a clinic yet: this is where a clinic or doctor registers, and where an application's progress shows.
    return <ApplyClinic />;
  }
  return (
    <div className="space-y-8">
      {clinics.data.map((clinic) => (
        <div key={clinic.id} className="space-y-5" data-testid="clinic-panel">
          <div className="space-y-2">
            <h2 className="font-heading text-2xl text-ink">{clinic.label}</h2>
            <StatusLine clinic={clinic} lang={lang} />
          </div>
          <ClinicBillingCard partnerId={clinic.id} />
          <ClinicToday partnerId={clinic.id} requestsId={`requests-${clinic.id}`} />
          <ClinicAppointments partnerId={clinic.id} anchorId={`requests-${clinic.id}`} />
          <ClinicScheduleCard partnerId={clinic.id} />
          <Stats partnerId={clinic.id} lang={lang} />
          <ShareCard clinic={clinic} lang={lang} />
          <InboxList clinic={clinic} lang={lang} />
        </div>
      ))}
    </div>
  );
}
