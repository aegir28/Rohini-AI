"use client";

import { useState } from "react";
import { Plus, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { LoadingState } from "@/components/medical/states";
import type { Lang } from "@/domain/case-report";
import type { AvailabilityWindow, BookingSettings } from "@/domain/visit-clinic";
import { useAvailability, useClosures, useSettings } from "@/features/visit-clinic/hooks";
import { visitClinicApi } from "@/lib/api/visit-clinic";
import { istDayLabel, PRESETS, slotPreview, windowProblems } from "@/lib/visit-clinic/logic";
import { tvc } from "@/i18n/visit-clinic-text";
import { errorKey, inputClass, Message, Section, TAP } from "./parts";

const SLOT_LENGTHS: BookingSettings["slotMinutes"][] = [10, 15, 20, 30, 45, 60];
const DAYS = [0, 1, 2, 3, 4, 5, 6];

function NumberField({ id, label, value, min, max, onChange, help }: { id: string; label: string; value: number; min: number; max: number; onChange: (n: number) => void; help?: string }) {
  return (
    <div className="space-y-1">
      <label htmlFor={id} className="text-sm font-medium">{label}</label>
      <input id={id} type="number" inputMode="numeric" min={min} max={max} value={value} onChange={(e) => onChange(Math.min(max, Math.max(min, Number(e.target.value) || min)))} className={inputClass} />
      {help && <p className="text-sm text-muted-foreground">{help}</p>}
    </div>
  );
}

/** The live preview: what patients would be offered over the next 7 days with these hours, closed days and least notice. */
export function SlotPreview({ windows, settings, closed, lang, now }: { windows: AvailabilityWindow[]; settings: BookingSettings; closed: string[]; lang: Lang; now: number }) {
  const preview = slotPreview(windows, settings, closed, now);
  return (
    <Section title={tvc("vc.av.preview", {}, lang)} id="vc-av-preview">
      <p className="text-sm text-muted-foreground">{tvc("vc.av.previewNote", {}, lang)}</p>
      <ul className="space-y-2" data-testid="slot-preview">
        {preview.map((d) => (
          <li key={d.day} className="rounded-xl border p-3" data-testid="preview-day">
            <p className="flex flex-wrap items-baseline justify-between gap-2">
              <span className="font-medium">{istDayLabel(d.day, lang)}</span>
              <span className="text-sm text-muted-foreground">{d.closed ? tvc("vc.av.closedDay", {}, lang) : d.times.length === 0 ? tvc("vc.av.noSlotsDay", {}, lang) : tvc("vc.av.slotsN", { n: d.times.length }, lang)}</span>
            </p>
            {d.times.length > 0 && (
              <p className="mt-1 flex flex-wrap gap-1 text-sm tabular-nums">
                {d.times.slice(0, 10).map((t) => <span key={t} className="rounded-lg bg-secondary px-2 py-0.5">{t}</span>)}
                {d.times.length > 10 && <span className="px-1 text-muted-foreground">+{d.times.length - 10}</span>}
              </p>
            )}
          </li>
        ))}
      </ul>
    </Section>
  );
}

function Editor({ pid, initialWindows, initialSettings, initialClosed, canEdit, lang, now }: { pid: string; initialWindows: AvailabilityWindow[]; initialSettings: BookingSettings; initialClosed: string[]; canEdit: boolean; lang: Lang; now: number }) {
  const [windows, setWindows] = useState(initialWindows);
  const [settings, setSettings] = useState(initialSettings);
  const [closed, setClosed] = useState(initialClosed);
  const [leaveDay, setLeaveDay] = useState("");
  const [message, setMessage] = useState<{ kind: "ok" | "error"; text: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const problems = windowProblems(windows);
  const set = <K extends keyof BookingSettings>(k: K, v: BookingSettings[K]) => setSettings((s) => ({ ...s, [k]: v }));
  const setWindow = (i: number, patch: Partial<AvailabilityWindow>) => setWindows((w) => w.map((x, j) => (j === i ? { ...x, ...patch } : x)));

  const save = async () => {
    setBusy(true);
    setMessage(null);
    try {
      await visitClinicApi.putSettings(pid, settings);
      await visitClinicApi.putAvailability(pid, windows);
      setMessage({ kind: "ok", text: tvc("vc.saved", {}, lang) });
    } catch (e) {
      setMessage({ kind: "error", text: tvc(errorKey(e), {}, lang) });
    } finally {
      setBusy(false);
    }
  };
  const closeDay = async (day: string, isClosed: boolean) => {
    setMessage(null);
    try {
      const { affectedBookings } = await visitClinicApi.setClosure(pid, day, isClosed);
      setClosed((c) => (isClosed ? [...new Set([...c, day])].sort() : c.filter((d) => d !== day)));
      setLeaveDay("");
      if (isClosed && affectedBookings > 0) setMessage({ kind: "error", text: tvc("vc.cal.affected", { n: affectedBookings }, lang) });
    } catch (e) {
      setMessage({ kind: "error", text: tvc(errorKey(e), {}, lang) });
    }
  };

  return (
    <div className="space-y-8" data-testid="availability">
      {!canEdit && <Message kind="ok">{tvc("vc.av.readonly", {}, lang)}</Message>}

      {canEdit && (
        <Section title={tvc("vc.av.presets", {}, lang)} id="vc-av-presets">
          <div className="grid gap-2">
            {PRESETS.map((p) => (
              <Button key={p.id} variant="outline" className={`${TAP} h-auto justify-start whitespace-normal py-2 text-left`} onClick={() => { setWindows(p.windows); set("slotMinutes", p.slotMinutes); }}>
                {tvc(`vc.av.preset.${p.id}`, {}, lang)}
              </Button>
            ))}
          </div>
        </Section>
      )}

      <Section title={tvc("vc.av.windows", {}, lang)} id="vc-av-windows">
        {windows.length === 0 && <p className="text-muted-foreground">{tvc("vc.av.noWindows", {}, lang)}</p>}
        {DAYS.map((d) => {
          const mine = windows.map((w, i) => ({ w, i })).filter((x) => x.w.weekday === d);
          return (
            <fieldset key={d} className="space-y-2 rounded-xl border p-3" disabled={!canEdit}>
              <legend className="px-1 font-medium">{tvc(`vc.day.${d}`, {}, lang)}</legend>
              {mine.map(({ w, i }) => (
                <div key={i} className="flex flex-wrap items-end gap-2">
                  <div>
                    <label htmlFor={`from-${i}`} className="block text-sm">{tvc("vc.av.from", {}, lang)}</label>
                    <input id={`from-${i}`} type="time" value={w.start} onChange={(e) => setWindow(i, { start: e.target.value })} className={`${inputClass} w-32`} />
                  </div>
                  <div>
                    <label htmlFor={`to-${i}`} className="block text-sm">{tvc("vc.av.to", {}, lang)}</label>
                    <input id={`to-${i}`} type="time" value={w.end} onChange={(e) => setWindow(i, { end: e.target.value })} className={`${inputClass} w-32`} />
                  </div>
                  {canEdit && (
                    <Button variant="ghost" size="icon" aria-label={`${tvc("vc.av.removeWindow", {}, lang)} (${tvc(`vc.day.${d}`, {}, lang)})`} onClick={() => setWindows((all) => all.filter((_, j) => j !== i))}>
                      <Trash2 aria-hidden />
                    </Button>
                  )}
                </div>
              ))}
              {canEdit && (
                <Button variant="ghost" className={TAP} onClick={() => setWindows((all) => [...all, { weekday: d, start: "10:00", end: "13:00" }])}>
                  <Plus aria-hidden /> {tvc("vc.av.addWindow", {}, lang)} ({tvc(`vc.day.${d}`, {}, lang)})
                </Button>
              )}
            </fieldset>
          );
        })}
        {problems.map((p) => <Message key={p} kind="error">{tvc(`vc.av.problem.${p}`, {}, lang)}</Message>)}
      </Section>

      <fieldset className="space-y-4" disabled={!canEdit}>
        <div className="space-y-1">
          <label htmlFor="av-slot" className="text-sm font-medium">{tvc("vc.av.slotMinutes", {}, lang)}</label>
          <select id="av-slot" value={settings.slotMinutes} onChange={(e) => set("slotMinutes", Number(e.target.value) as BookingSettings["slotMinutes"])} className={inputClass}>
            {SLOT_LENGTHS.map((m) => <option key={m} value={m}>{tvc("vc.av.minutes", { n: m }, lang)}</option>)}
          </select>
        </div>
        <NumberField id="av-cap" label={tvc("vc.av.capacity", {}, lang)} value={settings.capacity} min={1} max={20} onChange={(n) => set("capacity", n)} />
        <NumberField id="av-answer" label={tvc("vc.av.answer", {}, lang)} value={settings.expiryHours} min={1} max={168} onChange={(n) => set("expiryHours", n)} help={tvc("vc.av.answerHelp", {}, lang)} />
        <NumberField id="av-horizon" label={tvc("vc.av.horizon", {}, lang)} value={settings.horizonDays} min={1} max={60} onChange={(n) => set("horizonDays", n)} />
        <NumberField id="av-notice" label={tvc("vc.av.notice", {}, lang)} value={settings.minNoticeMinutes} min={0} max={10080} onChange={(n) => set("minNoticeMinutes", n)} />
      </fieldset>

      <SlotPreview windows={windows} settings={settings} closed={closed} lang={lang} now={now} />

      <Section title={tvc("vc.av.leave", {}, lang)} id="vc-av-leave">
        {closed.length === 0 && <p className="text-muted-foreground">{tvc("vc.av.leaveNone", {}, lang)}</p>}
        <ul className="flex flex-wrap gap-2">
          {closed.map((d) => (
            <li key={d}><Button variant="outline" className={TAP} onClick={() => void closeDay(d, false)}>{tvc("vc.av.leaveReopen", { day: istDayLabel(d, lang) }, lang)}</Button></li>
          ))}
        </ul>
        <div className="flex flex-wrap items-end gap-2">
          <div>
            <label htmlFor="av-leave" className="block text-sm font-medium">{tvc("vc.av.leaveAdd", {}, lang)}</label>
            <input id="av-leave" type="date" value={leaveDay} onChange={(e) => setLeaveDay(e.target.value)} className={`${inputClass} w-48`} />
          </div>
          <Button className={TAP} disabled={!leaveDay} onClick={() => void closeDay(leaveDay, true)}>{tvc("vc.cal.closeDay", {}, lang)}</Button>
        </div>
      </Section>

      {message && <Message kind={message.kind}>{message.text}</Message>}
      {canEdit && <Button size="lg" className={TAP} disabled={busy || problems.length > 0} onClick={() => void save()}>{tvc("vc.save", {}, lang)}</Button>}
    </div>
  );
}

/** AVAILABILITY: weekly windows, slot length, capacity, closed days, the answer-time promise, and a live preview. */
export function AvailabilitySettings({ pid, canEdit, lang, now }: { pid: string; canEdit: boolean; lang: Lang; now: number }) {
  const windows = useAvailability(pid);
  const settings = useSettings(pid);
  const closures = useClosures(pid);
  if (!windows.data || !settings.data || !closures.data) return <LoadingState rows={3} />;
  return <Editor pid={pid} initialWindows={windows.data} initialSettings={settings.data} initialClosed={closures.data} canEdit={canEdit} lang={lang} now={now} />;
}
