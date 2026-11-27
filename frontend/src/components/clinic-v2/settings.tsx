"use client";

import { useState } from "react";
import { ChevronRight } from "lucide-react";
import { Button } from "@/components/ui/button";
import { ClinicBillingCard } from "@/components/clinic/clinic-billing";
import { LoadingState } from "@/components/medical/states";
import type { Lang } from "@/domain/case-report";
import type { ClinicSummary } from "@/domain/clinic";
import type { ClinicRole } from "@/domain/visit-clinic";
import { visitClinicApi } from "@/lib/api/visit-clinic";
import { useQuery } from "@/lib/use-query";
import { can } from "@/lib/visit-clinic/logic";
import { tvc } from "@/i18n/visit-clinic-text";
import { AvailabilitySettings } from "./availability";
import { errorKey, Message, TAP } from "./parts";
import { ClinicProfile } from "./profile";
import { TeamScreen } from "./team";

export type SettingsPage = "hub" | "availability" | "team" | "profile" | "billing" | "blocks";

function BlocksScreen({ pid, lang }: { pid: string; lang: Lang }) {
  const blocks = useQuery(`vc-blocks:${pid}`, () => visitClinicApi.listBlocks(pid));
  const [error, setError] = useState<string | null>(null);
  if (!blocks.data) return <LoadingState rows={2} />;
  return (
    <div className="space-y-3" data-testid="blocks">
      <p className="text-sm text-muted-foreground">{tvc("vc.pt.blockNote", {}, lang)}</p>
      {blocks.data.length === 0 && <p className="text-muted-foreground">{tvc("vc.pt.none", {}, lang)}</p>}
      <ul className="space-y-2">
        {blocks.data.map((b) => (
          <li key={b.id} className="surface flex flex-wrap items-center justify-between gap-2 p-4">
            <span className="text-lg font-medium">{b.patientName ?? tvc("vc.aPatient", {}, lang)}</span>
            {b.bookingId && (
              <Button variant="outline" className={TAP} onClick={() => void visitClinicApi.block(pid, b.bookingId as string, false).then(blocks.reload, (e) => setError(tvc(errorKey(e), {}, lang)))}>
                {tvc("vc.pt.unblock", {}, lang)}
              </Button>
            )}
          </li>
        ))}
      </ul>
      {error && <Message kind="error">{error}</Message>}
    </div>
  );
}

/**
 * SETTINGS: availability, team, clinic profile and the plan and billing card (moved here: it is not the home). Each entry
 * is shown only to the roles that may use it.
 */
export function SettingsScreen({ clinic, role, lang, now, page, onPage }: { clinic: ClinicSummary; role: ClinicRole | undefined; lang: Lang; now: number; page: SettingsPage; onPage: (p: SettingsPage) => void }) {
  const entries: { id: Exclude<SettingsPage, "hub">; show: boolean }[] = [
    { id: "availability", show: can(role, "settings") },
    { id: "profile", show: can(role, "settings") },
    { id: "blocks", show: can(role, "block") },
    { id: "team", show: can(role, "team") },
    { id: "billing", show: can(role, "team") },
  ];
  const visible = entries.filter((e) => e.show);
  const allowed = page === "hub" || visible.some((e) => e.id === page);
  if (page === "hub" || !allowed) {
    return (
      <div className="space-y-4" data-testid="settings-hub">
        {role && <p className="text-sm text-muted-foreground">{tvc("vc.set.role", { role: tvc(`vc.role.${role}`, {}, lang) }, lang)}</p>}
        <ul className="space-y-2">
          {visible.map((e) => (
            <li key={e.id}>
              <button type="button" onClick={() => onPage(e.id)} className="surface flex min-h-14 w-full items-center justify-between gap-3 px-4 text-left text-lg font-medium">
                {tvc(`vc.set.${e.id}`, {}, lang)} <ChevronRight aria-hidden className="size-5 text-muted-foreground" />
              </button>
            </li>
          ))}
        </ul>
        {!can(role, "team") && <p className="text-sm text-muted-foreground">{tvc("vc.set.ownerOnly", {}, lang)}</p>}
      </div>
    );
  }
  return (
    <div className="space-y-4">
      <Button variant="ghost" className={TAP} onClick={() => onPage("hub")}>{tvc("vc.back", {}, lang)}</Button>
      <h2 className="font-heading text-xl text-ink">{tvc(`vc.set.${page}`, {}, lang)}</h2>
      {page === "availability" && <AvailabilitySettings pid={clinic.id} canEdit={can(role, "settings")} lang={lang} now={now} />}
      {page === "profile" && <ClinicProfile clinic={clinic} lang={lang} canEdit={role === "owner"} />}
      {page === "blocks" && <BlocksScreen pid={clinic.id} lang={lang} />}
      {page === "team" && <TeamScreen pid={clinic.id} clinicLabel={clinic.label} lang={lang} />}
      {page === "billing" && <ClinicBillingCard partnerId={clinic.id} />}
    </div>
  );
}
