"use client";

import { useState } from "react";
import Link from "next/link";
import { ArrowLeft, FileText } from "lucide-react";
import { Button } from "@/components/ui/button";
import { LoadingState } from "@/components/medical/states";
import type { Lang } from "@/domain/case-report";
import type { ClinicBooking, ClinicBrief } from "@/domain/visit-clinic";
import { useBrief, useClinicSlots } from "@/features/visit-clinic/hooks";
import { visitClinicApi } from "@/lib/api/visit-clinic";
import { clinicCaseHref } from "@/lib/clinic-paths";
import { istDay, istDayLabel, istTime, istWhen, previewLines } from "@/lib/visit-clinic/logic";
import { tvc } from "@/i18n/visit-clinic-text";
import { cn } from "@/lib/utils";
import { errorKey, inputClass, isGone, Message, patientLine, StatusBadge, TAP } from "./parts";

/**
 * Approve / Suggest another time / Decline. Approve and Decline are one tap each and need no reason. Suggest opens a
 * list of the clinic's own free times (one more tap to pick, one to send). Used on the queue card and the request page.
 */
export function RequestActions({ pid, booking, lang, note, onChanged, onAnswered }: { pid: string; booking: ClinicBooking; lang: Lang; note?: string; onChanged: (message?: string) => void; onAnswered?: () => void }) {
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<{ kind: "ok" | "error"; text: string } | null>(null);
  const [suggesting, setSuggesting] = useState(false);
  const [picked, setPicked] = useState<string | null>(null);
  const slots = useClinicSlots(pid, suggesting);

  const run = async (call: () => Promise<void>, okKey: string) => {
    setBusy(true);
    setMessage(null);
    try {
      await call();
      const text = tvc(okKey, {}, lang);
      setMessage({ kind: "ok", text });
      setSuggesting(false);
      onChanged(text);
      onAnswered?.();
    } catch (e) {
      setMessage({ kind: "error", text: tvc(errorKey(e), {}, lang) });
      if (isGone(e)) onChanged();
    } finally {
      setBusy(false);
    }
  };

  const free = (slots.data ?? []).filter((s) => s.held < s.capacity && s.start !== booking.slotStart && Date.parse(s.start) > Date.now());
  const byDay = new Map<string, typeof free>();
  for (const s of free) byDay.set(istDay(s.start), [...(byDay.get(istDay(s.start)) ?? []), s]);

  return (
    <div className="space-y-3">
      <div className="grid gap-2 sm:grid-cols-3">
        <Button size="lg" className={TAP} disabled={busy} onClick={() => void run(() => visitClinicApi.confirm(pid, booking.id, note), "vc.approved")}>
          {tvc("vc.approve", {}, lang)}
        </Button>
        <Button size="lg" variant="outline" className={TAP} disabled={busy} aria-expanded={suggesting} onClick={() => setSuggesting((v) => !v)}>
          {tvc("vc.suggest", {}, lang)}
        </Button>
        <Button size="lg" variant="outline" className={TAP} disabled={busy} onClick={() => void run(() => visitClinicApi.decline(pid, booking.id, note), "vc.declined")}>
          {tvc("vc.decline", {}, lang)}
        </Button>
      </div>
      {suggesting && (
        <div className="space-y-3 rounded-xl border p-3" data-testid="suggest-panel">
          <p className="font-medium">{tvc("vc.suggest.pick", {}, lang)}</p>
          {slots.status === "loading" && !slots.data && <LoadingState rows={1} />}
          {slots.data && free.length === 0 && <p className="text-sm text-muted-foreground">{tvc("vc.suggest.none", {}, lang)}</p>}
          {[...byDay.entries()].map(([day, list]) => (
            <div key={day} className="space-y-1">
              <p className="text-sm text-muted-foreground">{istDayLabel(day, lang)}</p>
              <div className="flex flex-wrap gap-2">
                {list.map((s) => (
                  <button
                    key={s.start}
                    type="button"
                    aria-pressed={picked === s.start}
                    onClick={() => setPicked(s.start)}
                    className={cn("min-h-11 min-w-20 rounded-xl border px-3 text-base", picked === s.start ? "border-primary bg-primary text-primary-foreground" : "bg-card")}
                  >
                    {istTime(s.start, lang)}
                  </button>
                ))}
              </div>
            </div>
          ))}
          <Button className={TAP} disabled={!picked || busy} onClick={() => picked && void run(() => visitClinicApi.propose(pid, booking.id, picked, note), "vc.proposed")}>
            {tvc("vc.suggest.send", {}, lang)}
          </Button>
        </div>
      )}
      {message && <Message kind={message.kind}>{message.text}</Message>}
    </div>
  );
}

function PreviewLines({ brief, lang }: { brief: ClinicBrief; lang: Lang }) {
  const lines = previewLines(brief, { reason: tvc("vc.brief.reasonShort", {}, lang), medicines: tvc("vc.brief.medicines", {}, lang), question: tvc("vc.brief.questionShort", {}, lang) });
  if (lines.length === 0) return <p className="text-sm text-muted-foreground">{tvc("vc.brief.empty", {}, lang)}</p>;
  return (
    <ul className="space-y-0.5 text-sm" data-testid="brief-preview">
      {lines.map((l) => (
        <li key={l} className="line-clamp-1">
          {l}
        </li>
      ))}
    </ul>
  );
}

/** One waiting request: who (as shared), when, a 3-line brief, and the three answers. Tapping the top opens the one-page summary. */
export function RequestCard({ pid, booking, lang, onOpen, onChanged }: { pid: string; booking: ClinicBooking; lang: Lang; onOpen: (id: string) => void; onChanged: (message?: string) => void }) {
  const brief = useBrief(pid, booking);
  return (
    <li className="surface space-y-3 p-4" data-testid="request-card">
      <button type="button" onClick={() => onOpen(booking.id)} className={cn("block w-full space-y-1 rounded-lg text-left", TAP)} aria-label={`${patientLine(booking, lang)}. ${tvc("vc.queue.open", {}, lang)}`}>
        <span className="flex flex-wrap items-center gap-2">
          <span className="text-lg font-medium" data-testid="request-patient">{patientLine(booking, lang)}</span>
          <span className="rounded-full bg-secondary px-2 py-0.5 text-xs font-bold text-secondary-foreground">{booking.isNewPatient ? tvc("vc.newPatient", {}, lang) : tvc("vc.seenBefore", {}, lang)}</span>
          {booking.bookedFor === "someone_else" && <span className="text-sm text-muted-foreground">{tvc("vc.forSomeone", {}, lang)}</span>}
        </span>
        <span className="block text-base" data-testid="request-slot">{tvc("vc.queue.asks", { when: istWhen(booking.slotStart, lang) }, lang)}</span>
        <span className="block text-sm text-muted-foreground">{tvc("vc.queue.expires", { when: istWhen(booking.expiresAt, lang) }, lang)}</span>
        {!booking.linkId && <span className="block text-sm text-muted-foreground">{booking.shareBrief ? tvc("vc.queue.briefWithdrawn", {}, lang) : tvc("vc.queue.noBrief", {}, lang)}</span>}
        {booking.linkId && brief.data && <PreviewLines brief={brief.data} lang={lang} />}
        {booking.linkId && brief.data === null && <span className="block text-sm text-muted-foreground">{tvc("vc.queue.briefWithdrawn", {}, lang)}</span>}
        {booking.linkId && <span className="block text-sm font-medium text-primary">{tvc("vc.queue.open", {}, lang)}</span>}
      </button>
      <RequestActions pid={pid} booking={booking} lang={lang} onChanged={onChanged} />
    </li>
  );
}

function Block({ title, lines, id }: { title: string; lines: string[]; id: string }) {
  if (lines.length === 0) return null;
  return (
    <section aria-label={title} data-testid={`brief-${id}`} className="space-y-1">
      <h3 className="text-base font-medium text-ink">{title}</h3>
      <ul className="space-y-1">
        {lines.map((l, i) => (
          <li key={`${i}-${l}`} className="flex gap-2">
            <span aria-hidden className="mt-2.5 size-1.5 shrink-0 rounded-full bg-primary" />
            <span>{l}</span>
          </li>
        ))}
      </ul>
    </section>
  );
}

/** The one-page doctor brief: facts as written in the records, in short blocks. */
export function BriefBlocks({ brief, lang }: { brief: ClinicBrief; lang: Lang }) {
  const results = brief.results.map((r) => `${r.name} ${r.value}${r.range ? ` (${tvc("vc.brief.range", { range: r.range }, lang)})` : ""}${r.date ? ` · ${r.date}` : ""}`);
  const allergies = brief.allergies.length ? brief.allergies : brief.allergiesNoneKnown ? [tvc("vc.brief.allergyNone", {}, lang)] : [];
  const empty = [brief.reason, brief.medicines, brief.conditions, allergies, results, brief.done, brief.pending, brief.questions].every((l) => l.length === 0);
  return (
    <div className="space-y-4" data-testid="brief-blocks">
      {empty && <p className="text-muted-foreground">{tvc("vc.brief.empty", {}, lang)}</p>}
      <Block id="reason" title={tvc("vc.brief.reason", {}, lang)} lines={brief.reason} />
      <Block id="medicines" title={tvc("vc.brief.medicines", {}, lang)} lines={brief.medicines} />
      <Block id="conditions" title={tvc("vc.brief.conditions", {}, lang)} lines={brief.conditions} />
      <Block id="allergies" title={tvc("vc.brief.allergies", {}, lang)} lines={allergies} />
      <Block id="results" title={tvc("vc.brief.results", {}, lang)} lines={results} />
      <Block id="done" title={tvc("vc.brief.done", {}, lang)} lines={brief.done} />
      <Block id="pending" title={tvc("vc.brief.pending", {}, lang)} lines={brief.pending} />
      <Block id="questions" title={tvc("vc.brief.questions", {}, lang)} lines={brief.questions} />
    </div>
  );
}

/**
 * The request page: the patient's details as shared, the one-page summary, a note for the patient, and the same three
 * answers. A notice's deep link opens this directly, so Approve is one tap from here.
 */
export function RequestView({ pid, booking, lang, canBlock, onBack, onChanged }: { pid: string; booking: ClinicBooking | undefined; lang: Lang; canBlock: boolean; onBack: () => void; onChanged: (message?: string) => void }) {
  const [note, setNote] = useState("");
  const brief = useBrief(pid, booking, true);
  const [blockMsg, setBlockMsg] = useState<string | null>(null);
  if (!booking) {
    return (
      <div className="space-y-4">
        <Button variant="ghost" className={TAP} onClick={onBack}><ArrowLeft aria-hidden /> {tvc("vc.back", {}, lang)}</Button>
        <Message kind="ok">{tvc("vc.err.gone", {}, lang)}</Message>
      </div>
    );
  }
  const waiting = booking.status === "requested";
  const toggleBlock = async () => {
    try {
      await visitClinicApi.block(pid, booking.id, !booking.patientBlocked);
      setBlockMsg(null);
      onChanged();
    } catch (e) {
      setBlockMsg(tvc(errorKey(e), {}, lang));
    }
  };
  return (
    <div className="space-y-5" data-testid="request-view">
      <Button variant="ghost" className={TAP} onClick={onBack}><ArrowLeft aria-hidden /> {tvc("vc.back", {}, lang)}</Button>
      <header className="space-y-1">
        <h2 className="font-heading text-2xl text-ink">{patientLine(booking, lang)}</h2>
        <p className="flex flex-wrap items-center gap-2 text-base">
          <StatusBadge status={booking.status} lang={lang} />
          <span>{istWhen(booking.slotStart, lang)}</span>
        </p>
        {booking.patientContact && <p className="text-base">{tvc("vc.brief.contact", {}, lang)}: <a className="font-medium text-primary underline underline-offset-4" href={`tel:${booking.patientContact.replace(/[^+\d]/g, "")}`}>{booking.patientContact}</a></p>}
        {booking.shareExpiresAt && booking.linkId && <p className="text-sm text-muted-foreground">{tvc("vc.brief.until", { when: istWhen(booking.shareExpiresAt, lang) }, lang)}</p>}
        {booking.reply && <p className="text-sm text-muted-foreground">{tvc("vc.reply", { text: booking.reply }, lang)}</p>}
      </header>

      <section className="surface space-y-3 p-4" aria-label={tvc("vc.brief.title", {}, lang)}>
        <h3 className="font-heading text-lg text-ink">{tvc("vc.brief.title", {}, lang)}</h3>
        <p className="text-sm text-muted-foreground">{tvc("vc.brief.intro", {}, lang)}</p>
        {!booking.linkId && <p data-testid="brief-state">{booking.shareBrief ? tvc("vc.brief.gone", {}, lang) : tvc("vc.brief.none", {}, lang)}</p>}
        {booking.linkId && brief.status === "loading" && !brief.data && <LoadingState rows={2} />}
        {booking.linkId && brief.data === null && <p data-testid="brief-state">{tvc("vc.brief.gone", {}, lang)}</p>}
        {brief.data && <BriefBlocks brief={brief.data} lang={lang} />}
        {booking.linkId && brief.data && (
          <Link href={clinicCaseHref(pid, booking.linkId)} className={cn("inline-flex items-center gap-2 rounded-full border px-4 text-base font-medium hover:bg-foreground/5", TAP)}>
            <FileText aria-hidden className="size-4" /> {tvc("vc.brief.full", {}, lang)}
          </Link>
        )}
      </section>

      {waiting && (
        <section className="space-y-3" aria-label={tvc("vc.approve", {}, lang)}>
          <div className="space-y-1">
            <label htmlFor="vc-note" className="text-sm font-medium">{tvc("vc.note.label", {}, lang)}</label>
            <input id="vc-note" value={note} maxLength={200} onChange={(e) => setNote(e.target.value)} className={inputClass} />
            <p className="text-sm text-muted-foreground">{tvc("vc.noHealth", {}, lang)}</p>
          </div>
          <RequestActions pid={pid} booking={booking} lang={lang} note={note || undefined} onChanged={onChanged} onAnswered={onBack} />
        </section>
      )}
      {canBlock && (
        <div className="space-y-1">
          <Button variant="outline" className={TAP} onClick={() => void toggleBlock()}>
            {booking.patientBlocked ? tvc("vc.pt.unblock", {}, lang) : tvc("vc.pt.block", {}, lang)}
          </Button>
          <p className="text-sm text-muted-foreground">{tvc("vc.pt.blockNote", {}, lang)}</p>
          {blockMsg && <Message kind="error">{blockMsg}</Message>}
        </div>
      )}
    </div>
  );
}
