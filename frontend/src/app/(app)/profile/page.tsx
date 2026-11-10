"use client";

import { prototype } from "@/lib/prototype";
import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ChevronRight } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group";
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { ProfileLanguage } from "@/components/case/profile-language";
import { PatientProfile } from "@/components/case/patient-profile";
import { FamilyManager } from "@/components/family/family-manager";
import { personLabel } from "@/components/family/person-chips";
import { PageHeader } from "@/components/layout/page-header";
import { ThemeSwitch } from "@/components/layout/theme-switch";
import { useAuth } from "@/features/auth/auth-context";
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
import { creditsLabel } from "@/i18n/credits-text";
import { detailsLine } from "@/lib/profile/details";
import { cn } from "@/lib/utils";
import { t } from "@/i18n";

const SIZES: { value: TextSize; label: string }[] = [
  { value: "normal", label: "16" },
  { value: "large", label: "18" },
  { value: "xlarge", label: "20" },
];

type Panel = "details" | "family" | "language" | "size" | "legal" | null;

const row =
  "flex min-h-14 w-full items-center justify-between gap-3 px-4 py-3 text-left text-base transition-colors hover:bg-card-raised focus-visible:outline-2 focus-visible:outline-ring";

function Row({ label, value, onClick, href, tone }: { label: string; value?: React.ReactNode; onClick?: () => void; href?: string; tone?: "danger" }) {
  const body = (
    <>
      <span className={cn("font-medium", tone === "danger" && "text-urgent")}>{label}</span>
      <span className="flex min-w-0 items-center gap-2 text-muted-foreground">
        {value !== undefined && <span className="truncate">{value}</span>}
        <ChevronRight aria-hidden className="size-5 shrink-0" />
      </span>
    </>
  );
  return (
    <li>
      {href ? (
        <Link href={href} className={row}>{body}</Link>
      ) : (
        <button type="button" onClick={onClick} className={row}>{body}</button>
      )}
    </li>
  );
}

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

      <section aria-label={user?.displayName} className="flex items-center gap-4">
        <Avatar name={user?.displayName} email={user?.email} className="size-14 text-2xl" />
        <div className="min-w-0">
          <p className="font-medium">{user?.displayName}</p>
          <p className="truncate text-muted-foreground">{user?.email}</p>
        </div>
      </section>

      <ul className="divide-y overflow-hidden rounded-[20px] border bg-card" data-testid="settings-list">
        <Row label={ta("set.details", {}, lang)} value={self ? detailsLine(self, lang).replace(/^[^·]*·\s*/, "") : undefined} onClick={() => setPanel("details")} />
        <Row label={ta("set.family", {}, lang)} value={others.length ? others.join(", ") : undefined} onClick={() => setPanel("family")} />
        <Row label={ta("set.language", {}, lang)} value={langName} onClick={() => setPanel("language")} />
        <li className="flex min-h-14 items-center justify-between gap-3 px-4 py-2">
          <span className="font-medium">{ta("set.theme", {}, lang)}</span>
          <ThemeSwitch />
        </li>
        <Row label={ta("set.textSize", {}, lang)} value={SIZES.find((s) => s.value === size)?.label} onClick={() => setPanel("size")} />
        {notifySupported && (
          <li className="flex min-h-14 items-center justify-between gap-3 px-4 py-2" data-testid="notify-row">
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
          </li>
        )}
        <Row label={ta("set.credits", {}, lang)} value={credits.data ? creditsLabel(credits.data.balance, lang) : undefined} onClick={() => openBuyCredits()} />
        <Row label={ta("set.legal", {}, lang)} onClick={() => setPanel("legal")} />
        <Row label={ta("set.signOut", {}, lang)} onClick={leave} />
        <Row label={ta("set.delete", {}, lang)} href="/profile/delete-account" tone="danger" />
      </ul>
      <p className="text-sm text-muted-foreground">{ta("set.deleteHint", {}, lang)}</p>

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
