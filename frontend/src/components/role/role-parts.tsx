"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { Building2, ClipboardList, Gauge, PlusCircle, Settings, ShieldCheck, Stethoscope, UserRound } from "lucide-react";
import { Logo } from "@/components/layout/logo";
import { Avatar } from "@/components/layout/avatar";
import { ThemeFlip } from "@/components/layout/theme-switch";
import { useAuth } from "@/features/auth/auth-context";
import { useUiLang } from "@/features/family/language";
import { HOME, type Mode } from "@/features/role/role";
import { useRole } from "@/features/role/use-role";
import { trl } from "@/i18n/role-text";
import { cn } from "@/lib/utils";

const item =
  "flex min-h-12 w-full items-center gap-3 rounded-xl px-3 text-base font-medium transition-colors hover:bg-card-raised focus-visible:outline-2 focus-visible:outline-ring";

/** Rows that move between a person's views. Shown at the bottom of every view's menu. */
export function SwitchRows({ onNavigate, current }: { onNavigate?: () => void; current: Mode }) {
  const lang = useUiLang();
  const router = useRouter();
  const { modes, setMode } = useRole();
  const go = (m: Mode) => {
    setMode(m);
    onNavigate?.();
    router.push(HOME[m]);
  };
  const targets = modes.filter((m) => m !== current);
  return (
    <>
      {targets.map((m) => (
        <button key={m} type="button" onClick={() => go(m)} className={item} data-testid={`switch-${m}`}>
          {m === "patient" ? <UserRound aria-hidden className="size-5" /> : m === "partner" ? <Building2 aria-hidden className="size-5" /> : <ShieldCheck aria-hidden className="size-5" />}
          {trl(`role.switchTo.${m}`, {}, lang)}
        </button>
      ))}
      {current === "patient" && !modes.includes("partner") && (
        <Link
          href="/clinic/apply"
          onClick={() => {
            setMode("partner");
            onNavigate?.();
          }}
          className={item}
          data-testid="for-clinics"
        >
          <Stethoscope aria-hidden className="size-5" /> {trl("role.forClinics", {}, lang)}
        </Link>
      )}
    </>
  );
}

function NavLink({ href, icon: Icon, label, onNavigate, exact }: { href: string; icon: typeof Settings; label: string; onNavigate?: () => void; exact?: boolean }) {
  const pathname = usePathname().replace(/(.)\/+$/, "$1");
  const on = exact ? pathname === href : pathname === href || pathname.startsWith(`${href}/`);
  return (
    <Link href={href} onClick={onNavigate} aria-current={on ? "page" : undefined} className={cn(item, on && "bg-card")}>
      <Icon aria-hidden className="size-5" /> {label}
    </Link>
  );
}

/** The menu of the clinic view and the owner view. Nothing from the patient's menu (cases, Health Book, credits) is here. */
export function ModeSidebar({ mode, onNavigate }: { mode: Exclude<Mode, "patient">; onNavigate?: () => void }) {
  const lang = useUiLang();
  const { user } = useAuth();
  return (
    <div className="flex h-full min-h-0 flex-col gap-3 p-3" data-testid={`sidebar-${mode}`}>
      <div className="flex items-center justify-between px-1 pt-1">
        <Logo href={HOME[mode]} />
        <span className="rounded-full bg-secondary px-2.5 py-0.5 text-xs font-bold text-secondary-foreground">{trl(`role.viewing.${mode}`, {}, lang)}</span>
      </div>
      <nav className="min-h-0 flex-1 space-y-1 overflow-y-auto">
        {mode === "partner" ? (
          <>
            <NavLink href="/clinic" exact icon={Building2} label={trl("role.partnerNav.clinic", {}, lang)} onNavigate={onNavigate} />
            <NavLink href="/clinic/apply" icon={PlusCircle} label={trl("role.partnerNav.register", {}, lang)} onNavigate={onNavigate} />
          </>
        ) : (
          <>
            <NavLink href="/admin/partners" icon={ClipboardList} label="Clinics and doctors" onNavigate={onNavigate} />
            <NavLink href="/admin/errors" icon={Gauge} label="Errors" onNavigate={onNavigate} />
            <NavLink href="/admin/accuracy" icon={Gauge} label="Accuracy" onNavigate={onNavigate} />
            <NavLink href="/admin/clinical-review" icon={ShieldCheck} label="Clinical review" onNavigate={onNavigate} />
            <NavLink href="/admin/support" icon={ShieldCheck} label="Privacy requests" onNavigate={onNavigate} />
          </>
        )}
      </nav>
      <div className="space-y-1 border-t pt-3">
        <NavLink href="/profile" icon={Settings} label={trl("role.partnerNav.settings", {}, lang)} onNavigate={onNavigate} />
        <SwitchRows current={mode} onNavigate={onNavigate} />
        {user && (
          <div className="flex items-center gap-3 border-t px-3 pt-3">
            <Avatar name={user.displayName} email={user.email} className="size-10 text-base" />
            <span className="min-w-0 flex-1 leading-tight">
              <span className="block truncate text-sm font-bold">{user.displayName || user.email}</span>
            </span>
            <ThemeFlip />
          </div>
        )}
      </div>
    </div>
  );
}

/** Shown once to a new account that is nobody's partner or administrator: how will you use Rohini AI? */
export function RoleChooser() {
  const lang = useUiLang();
  const router = useRouter();
  const { setMode } = useRole();
  const card = "surface flex min-h-28 w-full flex-col items-start gap-1 rounded-2xl border p-5 text-left transition-colors hover:bg-card-raised focus-visible:outline-2 focus-visible:outline-ring";
  return (
    <div className="mx-auto max-w-lg space-y-5 pt-6" data-testid="role-chooser">
      <div className="space-y-1">
        <h1 className="font-heading text-2xl text-ink">{trl("role.title", {}, lang)}</h1>
        <p className="text-muted-foreground">{trl("role.intro", {}, lang)}</p>
      </div>
      <button type="button" className={card} data-testid="choose-patient" onClick={() => setMode("patient")}>
        <span className="flex items-center gap-2 text-lg font-medium"><UserRound aria-hidden className="size-6" /> {trl("role.patient", {}, lang)}</span>
        <span className="text-muted-foreground">{trl("role.patientHint", {}, lang)}</span>
      </button>
      <button
        type="button"
        className={card}
        data-testid="choose-partner"
        onClick={() => {
          setMode("partner");
          router.push("/clinic/apply");
        }}
      >
        <span className="flex items-center gap-2 text-lg font-medium"><Stethoscope aria-hidden className="size-6" /> {trl("role.partner", {}, lang)}</span>
        <span className="text-muted-foreground">{trl("role.partnerHint", {}, lang)}</span>
      </button>
    </div>
  );
}
