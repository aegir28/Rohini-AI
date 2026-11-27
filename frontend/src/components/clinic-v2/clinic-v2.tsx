"use client";

import { Suspense, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { CalendarDays, Home, Bell, Settings, Users } from "lucide-react";
import { ApplyClinic } from "@/components/appointments/apply-clinic";
import { ErrorState, LoadingState } from "@/components/medical/states";
import { useAuth } from "@/features/auth/auth-context";
import { useUiLang } from "@/features/family/language";
import { useBookings, useNotices, useRoles, roleFor } from "@/features/visit-clinic/hooks";
import { useMyClinics } from "@/features/clinic/hooks";
import { can } from "@/lib/visit-clinic/logic";
import { tvc } from "@/i18n/visit-clinic-text";
import { cn } from "@/lib/utils";
import { DayView } from "./calendar";
import { NoticesScreen, NotifyStatus } from "./notices";
import { PatientsList } from "./patients";
import { RequestView } from "./requests";
import { SettingsScreen, type SettingsPage } from "./settings";
import { TodayHome } from "./today";

export type Tab = "today" | "calendar" | "patients" | "notices" | "settings";

function useNow(everyMs = 30_000): number {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const t = setInterval(() => setNow(Date.now()), everyMs);
    return () => clearInterval(t);
  }, [everyMs]);
  return now;
}

const ICONS = { today: Home, calendar: CalendarDays, patients: Users, notices: Bell, settings: Settings } as const;

const TABS: Tab[] = ["today", "calendar", "patients", "notices", "settings"];

function Workspace({ initialPartner, initialRequest, initialTab }: { initialPartner?: string; initialRequest?: string; initialTab?: Tab }) {
  const lang = useUiLang();
  const now = useNow();
  const { user } = useAuth();
  const account = user?.email ?? null;
  const clinics = useMyClinics();
  const roles = useRoles();
  const [picked, setPicked] = useState<string | undefined>(initialPartner);
  const [tab, setTab] = useState<Tab>(initialTab ?? "today");
  const [settingsPage, setSettingsPage] = useState<SettingsPage>("hub");
  const [openRequest, setOpenRequest] = useState<string | undefined>(initialRequest);
  const [day, setDay] = useState<string | undefined>(undefined);

  const list = clinics.data ?? [];
  const clinic = list.find((c) => c.id === picked) ?? list[0];
  const pid = clinic?.id ?? "";
  const role = roleFor(roles.data, pid);
  const bookings = useBookings(pid);
  const notices = useNotices();
  const unread = (notices.data?.items ?? []).filter((n) => !n.read && (!n.partnerId || n.partnerId === pid)).length;

  if (clinics.status === "loading" && !clinics.data) return <LoadingState rows={3} />;
  if (clinics.status === "error" && !clinics.data) return <ErrorState body={tvc("vc.err.load", {}, lang)} onRetry={clinics.reload} />;
  if (!clinic) return <ApplyClinic />;

  const tabs: Tab[] = can(role, "settings") || can(role, "team") ? ["today", "calendar", "patients", "notices", "settings"] : ["today", "calendar", "patients", "notices"];
  const open = (id: string) => setOpenRequest(id);
  const go = (t: Tab) => {
    setTab(t);
    setOpenRequest(undefined);
    if (t === "settings") setSettingsPage("hub");
  };

  return (
    <div className="space-y-5" data-testid="clinic-v2">
      <div className="space-y-2">
        <h2 className="font-heading text-2xl text-ink">{clinic.label}</h2>
        {list.length > 1 && (
          <label className="block text-sm">
            <span className="sr-only">{tvc("vc.title", {}, lang)}</span>
            <select value={clinic.id} onChange={(e) => { setPicked(e.target.value); setOpenRequest(undefined); }} className="block h-11 w-full rounded-xl border bg-card px-3 text-base">
              {list.map((c) => <option key={c.id} value={c.id}>{c.label}</option>)}
            </select>
          </label>
        )}
      </div>

      <nav aria-label={tvc("vc.nav.label", {}, lang)} className="sticky top-0 z-10 -mx-1 bg-background/95 px-1 py-1 backdrop-blur">
        <ul className="grid gap-1" style={{ gridTemplateColumns: `repeat(${tabs.length}, minmax(0, 1fr))` }}>
          {tabs.map((t) => {
            const Icon = ICONS[t];
            const active = tab === t;
            return (
              <li key={t}>
                <button
                  type="button"
                  aria-current={active ? "page" : undefined}
                  onClick={() => go(t)}
                  data-testid={`tab-${t}`}
                  className={cn("relative flex min-h-14 w-full flex-col items-center justify-center gap-0.5 rounded-xl px-1 text-xs font-medium sm:flex-row sm:gap-2 sm:text-base", active ? "bg-card shadow-[inset_0_-3px_0_var(--accent-brand)]" : "text-muted-foreground hover:bg-card-raised")}
                >
                  <Icon aria-hidden className="size-5" />
                  <span>{tvc(`vc.nav.${t}`, {}, lang)}</span>
                  {t === "notices" && unread > 0 && (
                    <span className="absolute right-1 top-1 min-w-5 rounded-full bg-primary px-1.5 text-center text-xs font-bold text-primary-foreground" data-testid="unread-badge" aria-label={tvc("vc.nt.unread", { n: unread }, lang)}>
                      {unread}
                    </span>
                  )}
                </button>
              </li>
            );
          })}
        </ul>
      </nav>

      {openRequest ? (
        <RequestView pid={pid} booking={bookings.data?.find((b) => b.id === openRequest)} lang={lang} canBlock={can(role, "block")} onBack={() => setOpenRequest(undefined)} onChanged={() => bookings.reload()} />
      ) : (
        <>
          {tab === "today" && (
            <>
              <NotifyStatus account={account} lang={lang} prompt />
              <TodayHome pid={pid} bookings={bookings} reload={bookings.reload} lang={lang} now={now} onOpen={open} onOpenDay={(d) => { setDay(d); setTab("calendar"); }} />
            </>
          )}
          {tab === "calendar" && <DayView key={day ?? "today"} pid={pid} bookings={bookings.data} reload={bookings.reload} lang={lang} now={now} initialDay={day} />}
          {tab === "patients" && <PatientsList bookings={bookings.data} lang={lang} />}
          {tab === "notices" && <NoticesScreen pid={pid} notices={notices.data} reload={notices.reload} lang={lang} account={account} onOpenRequest={open} />}
          {tab === "settings" && <SettingsScreen clinic={clinic} role={role} lang={lang} now={now} page={settingsPage} onPage={setSettingsPage} />}
        </>
      )}
    </div>
  );
}

function FromUrl() {
  const params = useSearchParams();
  const tab = params.get("tab");
  return <Workspace initialPartner={params.get("partner") ?? undefined} initialRequest={params.get("request") ?? undefined} initialTab={TABS.find((t) => t === tab)} />;
}

/**
 * The clinic dashboard of Visit Flow v2 (behind the flag). A notice's deep link, `/clinic?partner=..&request=..`, opens
 * that request directly, so Approve is one tap away from the notice. The page asks again on focus and every 60 seconds.
 */
export function ClinicV2() {
  return (
    <Suspense fallback={<LoadingState rows={3} />}>
      <FromUrl />
    </Suspense>
  );
}
