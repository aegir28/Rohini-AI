"use client";

import { prototype } from "@/lib/prototype";
import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import dynamic from "next/dynamic";
import { BookHeart, Building2, CalendarCheck, CircleHelp, MessageSquareText, Share2, Star, ChevronRight, Gauge, Globe, KeyRound, LockKeyhole, LogOut, Palette, ShieldAlert, Sparkles, Trash2, Type, Users, Volume2, Bell, Database, FileText, IdCard } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group";
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { ProfileLanguage } from "@/components/case/profile-language";
import { PatientProfile } from "@/components/case/patient-profile";
import { FamilyManager } from "@/components/family/family-manager";
import { personLabel } from "@/components/family/person-chips";
import { PageHeader } from "@/components/layout/page-header";
import { SettingsCard, SettingsControlRow, SettingsRow } from "@/components/settings/settings-row";
import { ThemeSwitch } from "@/components/layout/theme-switch";
import { useAuth } from "@/features/auth/auth-context";
import { useCases } from "@/features/case/hooks";
import { useMyClinics } from "@/features/clinic/hooks";
import { useRole } from "@/features/role/use-role";
import { speechSupported } from "@/features/speech/speak";
import type { Lang } from "@/domain/case-report";
import { openBuyCredits, useCredits } from "@/features/credits/hooks";
import { usePeople } from "@/features/family/hooks";
import { useUiLang } from "@/features/family/language";
import { useSelfProfile } from "@/features/profile/hooks";
import { Avatar } from "@/components/layout/avatar";
import { Switch } from "@/components/ui/switch";
import { readNotify } from "@/features/settings/notify";
import { disablePush, enablePush, forgetThisPhone, pushSupported, type EnableResult } from "@/features/push/push";
import { readTextSize, saveTextSize, type TextSize } from "@/features/settings/preferences";
import { readDefaultLanguage, REPORT_LANGUAGES, saveDefaultLanguage } from "@/features/settings/report-language";
import { PUBLIC_PAGES } from "@/content/public-pages";
import { ta } from "@/i18n/app-text";
import { tap } from "@/i18n/appointments-text";
import { thp } from "@/i18n/help-text";
import { ShareAppSheet } from "@/components/help/share-app";
import { FEEDBACK_EMAIL, PLAY_LISTING_URL } from "@/lib/links";
import { creditsLabel } from "@/i18n/credits-text";
import { detailsLine } from "@/lib/profile/details";
import { cn } from "@/lib/utils";
import { t } from "@/i18n";

const SIZES: { value: TextSize; label: string }[] = [
  { value: "normal", label: "16" },
  { value: "large", label: "18" },
  { value: "xlarge", label: "20" },
];

type Panel = "details" | "family" | "language" | "size" | "legal" | "usage" | "voice" | "security" | "storage" | null;

// Restore purchases exists only in an app build made with NEXT_PUBLIC_GOOGLE_BILLING=1 (same literal comparisons as the
// reports sheet, so the bundler drops the import everywhere else).
const googlePlay = process.env.NEXT_PUBLIC_TARGET === "app" && process.env.NEXT_PUBLIC_GOOGLE_BILLING === "1";
const RestoreRow = process.env.NEXT_PUBLIC_TARGET === "app" && process.env.NEXT_PUBLIC_GOOGLE_BILLING === "1"
  ? dynamic(() => import("@/components/credits/restore-purchases-row").then((m) => m.RestorePurchasesRow))
  : (() => null) as React.ComponentType<{ lang: Lang }>;

function SettingsSheet({ title, open, onOpenChange, children }: { title: string; open: boolean; onOpenChange: (o: boolean) => void; children: React.ReactNode }) {
  return (
    <Sheet open={open} onOpenChange={onOpenChange}>
      <SheetContent side="bottom" className="mx-auto max-h-[92dvh] max-w-lg gap-0 p-0" data-testid="settings-sheet">
        <SheetHeader className="border-b p-5 pr-14">
          <SheetTitle className="text-2xl">{title}</SheetTitle>
          <SheetDescription className="sr-only">{title}</SheetDescription>
        </SheetHeader>
        <div className="space-y-6 overflow-y-auto p-5">{children}</div>
      </SheetContent>
    </Sheet>
  );
}

export default function ProfilePage() {
  const { user, signOut } = useAuth();
  const router = useRouter();
  const lang = useUiLang();
  const credits = useCredits();
  const people = usePeople();
  const { self } = useSelfProfile();
  const clinics = useMyClinics();
  // A clinic or the owner sees Settings without the patient's things (credits, appointments they asked for, Health Book, family).
  const patientView = useRole().mode === "patient";
  const cases = useCases();
  const [voice, setVoice] = useState(false);
  useEffect(() => setVoice(speechSupported()), []);
  const [shareOpen, setShareOpen] = useState(false);
  const [panel, setPanel] = useState<Panel>(null);
  const [confirm, setConfirm] = useState(false);
  const [size, setSize] = useState<TextSize>("normal");
  // Read the stored preference after mount to avoid a hydration mismatch.
  useEffect(() => setSize(readTextSize()), []);
  const [notify, setNotify] = useState(false);
  const [notifySupported, setNotifySupported] = useState(false);
  const [notifyProblem, setNotifyProblem] = useState<Exclude<EnableResult, "ok"> | null>(null);
  const account = user?.email ?? null;
  useEffect(() => {
    setNotifySupported(pushSupported());
    setNotify(readNotify(account) === "on");
  }, [account]);
  const changeNotify = async (on: boolean) => {
    if (!account) return;
    setNotifyProblem(null);
    if (!on) {
      setNotify(false);
      await disablePush(account);
      return;
    }
    const result = await enablePush(account, lang);
    setNotify(result === "ok");
    if (result !== "ok") setNotifyProblem(result);
  };

  const leave = async () => {
    // This phone must stop getting this person's notices before the session ends (the sign-in is still valid here).
    await forgetThisPhone();
    signOut();
    router.push("/");
  };

  const resetPrototype = () => {
    try {
      window.localStorage.removeItem("advisorai.mock.v1");
    } catch {
      /* ignore */
    }
    signOut();
    router.push("/");
    setTimeout(() => window.location.reload(), 50);
  };

  const others = (people.data?.people ?? []).filter((p) => !p.isSelf).map((p) => personLabel(p, lang));
  const chosen = readDefaultLanguage();
  const langName = REPORT_LANGUAGES.find((l) => l.value === (chosen === "auto" ? "en" : chosen))?.label ?? "English";

  return (
    <div className="space-y-6">
      <PageHeader title={ta("set.title", {}, lang)} />

      {/* Subscription first, like "Upgrade" at the top of a chat app's settings: balance, and the plans one tap away. */}
      <SettingsCard label={ta("set.credits", {}, lang)} testId="settings-subscription">
        <SettingsRow
          icon={Sparkles}
          tone="accent"
          label={ta("set.credits", {}, lang)}
          value={credits.data ? creditsLabel(credits.data.balance, lang) : undefined}
          onClick={() => openBuyCredits()}
          testId="subscription-row"
        />
        {googlePlay && <RestoreRow lang={lang} />}
      </SettingsCard>

      <SettingsCard label={ta("set.account", {}, lang)} testId="settings-account">
        <li className="flex min-h-16 items-center gap-4 px-4 py-3">
          <Avatar name={user?.displayName} email={user?.email} className="size-11 text-xl" />
          <div className="min-w-0">
            <p className="truncate font-medium">{user?.displayName}</p>
            <p className="truncate text-sm text-muted-foreground">{user?.email}</p>
          </div>
        </li>
        <SettingsRow icon={IdCard} label={ta("set.details", {}, lang)} value={self ? detailsLine(self, lang).replace(/^[^·]*·\s*/, "") : undefined} onClick={() => setPanel("details")} />
        <SettingsRow icon={LogOut} label={ta("set.switch", {}, lang)} onClick={leave} testId="sign-out-row" />
      </SettingsCard>

      <SettingsCard label={ta("set.language", {}, lang)} testId="settings-general">
        <SettingsRow icon={Globe} label={ta("set.language", {}, lang)} value={langName} onClick={() => setPanel("language")} />
        <SettingsRow icon={Type} label={ta("set.textSize", {}, lang)} value={SIZES.find((s) => s.value === size)?.label} onClick={() => setPanel("size")} />
        <SettingsControlRow icon={Palette}>
          <span className="min-w-0 flex-1 font-medium">{ta("set.theme", {}, lang)}</span>
          <ThemeSwitch />
        </SettingsControlRow>
        {notifySupported && (
          <SettingsControlRow icon={Bell} testId="notify-row">
            <span className="min-w-0 flex-1">
              <span className="block font-medium">{ta("set.notify", {}, lang)}</span>
              <span id="notify-note" className="block text-sm text-muted-foreground">{ta("set.notifyNote", {}, lang)}</span>
              {notifyProblem && (
                <span role="alert" className="mt-1 block text-sm font-medium text-destructive">
                  {ta(notifyProblem === "denied" ? "set.notifyDenied" : notifyProblem === "unavailable" ? "set.notifyUnavailable" : "set.notifyError", {}, lang)}
                </span>
              )}
            </span>
            <Switch checked={notify} onCheckedChange={(on) => void changeNotify(on)} label={ta("set.notify", {}, lang)} describedBy="notify-note" />
          </SettingsControlRow>
        )}
        <SettingsRow icon={Volume2} label={ta("set.voice", {}, lang)} value={ta(voice ? "set.voiceOn" : "set.voiceOff", {}, lang)} onClick={() => setPanel("voice")} />
      </SettingsCard>

      <SettingsCard label={ta("set.usage", {}, lang)} testId="settings-usage-safety">
        {patientView && <SettingsRow icon={Gauge} label={ta("set.usage", {}, lang)} value={credits.data ? creditsLabel(credits.data.balance, lang) : undefined} onClick={() => setPanel("usage")} />}
        <SettingsRow icon={ShieldAlert} label={ta("set.safety", {}, lang)} href="/limitations" />
        <SettingsRow icon={LockKeyhole} label={ta("set.security", {}, lang)} onClick={() => setPanel("security")} />
        <SettingsRow icon={Database} label={ta("set.storage", {}, lang)} onClick={() => setPanel("storage")} />
        <SettingsRow icon={KeyRound} label={ta("set.privacy", {}, lang)} href="/privacy" />
        <SettingsRow icon={FileText} label={ta("set.legal", {}, lang)} onClick={() => setPanel("legal")} />
      </SettingsCard>

      <SettingsCard label={ta("set.family", {}, lang)} testId="settings-people">
        {(clinics.data?.length ?? 0) > 0 && <SettingsRow icon={Building2} label={ta("set.clinic", {}, lang)} href="/clinic" testId="clinic-row" />}
        {patientView && <SettingsRow icon={CalendarCheck} label={tap("appt.mineTitle", {}, lang)} href="/appointments" testId="appointments-row" />}
        {clinics.status !== "loading" && (clinics.data?.length ?? 0) === 0 && (
          <SettingsRow icon={Building2} label={tap("apply.row", {}, lang)} href="/clinic/apply" testId="apply-row" />
        )}
        {patientView && <SettingsRow icon={BookHeart} label={ta("set.healthBook", {}, lang)} href="/health-book" />}
        {patientView && <SettingsRow icon={Users} label={ta("set.family", {}, lang)} value={others.length ? others.join(", ") : undefined} onClick={() => setPanel("family")} />}
      </SettingsCard>

      <SettingsCard label={thp("about.group", {}, lang)} testId="settings-about">
        <SettingsRow icon={CircleHelp} label={thp("about.help", {}, lang)} href="/help" testId="help-row" />
        <SettingsRow icon={Star} label={thp("about.rate", {}, lang)} href={PLAY_LISTING_URL} testId="rate-row" />
        <SettingsRow icon={Share2} label={thp("about.share", {}, lang)} onClick={() => setShareOpen(true)} testId="share-row" />
        <SettingsRow
          icon={MessageSquareText}
          label={thp("about.feedback", {}, lang)}
          href={`mailto:${FEEDBACK_EMAIL}?subject=${encodeURIComponent(thp("about.feedbackSubject", {}, lang))}`}
          testId="feedback-row"
        />
      </SettingsCard>
      <ShareAppSheet open={shareOpen} onOpenChange={setShareOpen} />

      {prototype && (
        <section aria-labelledby="data" className="space-y-3">
          <h2 id="data" className="text-xl">{t("profile.localData")}</h2>
          <p className="max-w-lg text-sm text-muted-foreground">
            {t("profile.localDataBody")}
          </p>
          <Button variant="destructive" onClick={() => setConfirm(true)}>{t("profile.resetLocal")}</Button>
        </section>
      )}

      <SettingsSheet title={ta("set.details", {}, lang)} open={panel === "details"} onOpenChange={(o) => !o && setPanel(null)}>
        <PatientProfile />
      </SettingsSheet>
      <SettingsSheet title={ta("set.family", {}, lang)} open={panel === "family"} onOpenChange={(o) => !o && setPanel(null)}>
        <FamilyManager />
      </SettingsSheet>
      <SettingsSheet title={ta("set.usage", {}, lang)} open={panel === "usage"} onOpenChange={(o) => !o && setPanel(null)}>
        <ul className="divide-y rounded-2xl border" data-testid="usage-list">
          <li className="flex min-h-14 items-center justify-between gap-3 px-4 py-3"><span>{ta("set.usageLeft", {}, lang)}</span><span className="font-medium">{credits.data ? creditsLabel(credits.data.balance, lang) : "…"}</span></li>
          <li className="flex min-h-14 items-center justify-between gap-3 px-4 py-3"><span>{ta("set.usageDone", {}, lang)}</span><span className="font-medium">{cases.data ? cases.data.length : "…"}</span></li>
        </ul>
        <p className="text-sm text-muted-foreground">{ta("set.usageNote", {}, lang)}</p>
        <Button type="button" size="lg" className="h-12 w-full rounded-full" onClick={() => { setPanel(null); openBuyCredits(); }}>{ta("set.credits", {}, lang)}</Button>
      </SettingsSheet>
      <SettingsSheet title={ta("set.voice", {}, lang)} open={panel === "voice"} onOpenChange={(o) => !o && setPanel(null)}>
        <p className="text-base">{ta("set.voiceBody", {}, lang)}</p>
        <p className="text-sm font-medium text-muted-foreground">{ta(voice ? "set.voiceOn" : "set.voiceOff", {}, lang)}</p>
      </SettingsSheet>
      <SettingsSheet title={ta("set.security", {}, lang)} open={panel === "security"} onOpenChange={(o) => !o && setPanel(null)}>
        <p className="text-base">{ta("set.signedInAs", { email: user?.email ?? "" }, lang)}</p>
        <ul className="divide-y overflow-hidden rounded-2xl border">
          <SettingsRow icon={KeyRound} label={ta("set.password", {}, lang)} href="/reset-password" />
          <SettingsRow icon={LogOut} label={ta("set.switch", {}, lang)} onClick={leave} />
        </ul>
      </SettingsSheet>
      <SettingsSheet title={ta("set.storage", {}, lang)} open={panel === "storage"} onOpenChange={(o) => !o && setPanel(null)}>
        <p className="text-base">{ta("set.storageBody", {}, lang)}</p>
        <ul className="divide-y overflow-hidden rounded-2xl border">
          <SettingsRow icon={Trash2} label={ta("set.delete", {}, lang)} href="/profile/delete-account" tone="danger" />
        </ul>
        <p className="text-sm text-muted-foreground">{ta("set.deleteHint", {}, lang)}</p>
      </SettingsSheet>
      <SettingsSheet title={ta("set.language", {}, lang)} open={panel === "language"} onOpenChange={(o) => !o && setPanel(null)}>
        {/* The app's words change at once: every label, button and message follows this choice. */}
        <div role="radiogroup" aria-label={ta("set.language", {}, lang)} className="flex flex-wrap gap-2" data-testid="language-choice">
          {REPORT_LANGUAGES.map((l) => (
            <button
              key={l.value}
              type="button"
              role="radio"
              aria-checked={langName === l.label}
              onClick={() => saveDefaultLanguage(l.value)}
              lang={l.value === "hi" ? "hi" : "en"}
              className={cn(
                "min-h-12 rounded-full border px-5 text-base transition-colors focus-visible:outline-2 focus-visible:outline-ring",
                langName === l.label ? "border-primary bg-primary text-primary-foreground" : "bg-card hover:bg-card-raised",
              )}
            >
              {l.label}
            </button>
          ))}
        </div>
        <ProfileLanguage />
      </SettingsSheet>
      <SettingsSheet title={ta("set.textSize", {}, lang)} open={panel === "size"} onOpenChange={(o) => !o && setPanel(null)}>
        <RadioGroup
          value={size}
          onValueChange={(v) => { setSize(v as TextSize); saveTextSize(v as TextSize); }}
          className="flex flex-wrap gap-3"
          aria-label={ta("set.textSize", {}, lang)}
        >
          {SIZES.map((s) => (
            <label key={s.value} className="flex min-h-12 cursor-pointer items-center gap-2 rounded-full border px-5 has-data-checked:border-primary has-data-checked:bg-accent">
              <RadioGroupItem value={s.value} /> {s.label}
            </label>
          ))}
        </RadioGroup>
      </SettingsSheet>
      <SettingsSheet title={ta("set.legal", {}, lang)} open={panel === "legal"} onOpenChange={(o) => !o && setPanel(null)}>
        <ul className="divide-y rounded-xl border">
          {PUBLIC_PAGES.map((p) => (
            <li key={p.slug}>
              <Link href={`/${p.slug}`} className="flex min-h-14 items-center justify-between px-4 py-3 text-base hover:bg-card-raised">
                <span>{p.title}</span>
                <ChevronRight aria-hidden className="size-5 text-muted-foreground" />
              </Link>
            </li>
          ))}
        </ul>
      </SettingsSheet>

      <Dialog open={confirm} onOpenChange={setConfirm}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle className="text-xl">{t("profile.resetQ")}</DialogTitle>
            <DialogDescription>{t("profile.resetBody")}</DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button variant="outline" onClick={() => setConfirm(false)}>{t("common.cancel")}</Button>
            <Button variant="destructive" onClick={resetPrototype}>{t("profile.resetAll")}</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
