"use client";

import { useState } from "react";
import { Check, ShieldAlert } from "lucide-react";
import { Button } from "@/components/ui/button";
import { EmptyState, LoadingState } from "@/components/medical/states";
import type { AdminApplication, AdminPartner } from "@/domain/admin-partners";
import { useAdminApplications, useAdminPartners } from "@/features/appointments/admin-hooks";
import { useIsAdmin } from "@/features/case/hooks";
import { api } from "@/lib/api";
import { parseLatLng } from "@/lib/admin/parse-location";
import { visitFlowEnabled } from "@/lib/visit-clinic/flag";
import { BookingHealthPanel, PartnerOwnerTools } from "./booking-health";

const input = "block h-11 w-full rounded-xl border bg-card px-3 text-base";

/** One application waiting for the owner: the details to check, then approve (with its code, place on the map and a verified phone) or reject. */
function ApplicationCard({ app }: { app: AdminApplication }) {
  const [code, setCode] = useState("");
  const [place, setPlace] = useState("");
  const [called, setCalled] = useState(false);
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const located = place.trim() ? parseLatLng(place) : null;
  const badPlace = place.trim() !== "" && located === null;

  const decide = async (approve: boolean) => {
    if (approve && badPlace) return;
    setBusy(true);
    setError(null);
    try {
      const partner = await api.adminDecideClinicApplication(app.id, {
        approve,
        code: code.trim() || undefined,
        lat: located?.lat,
        lng: located?.lng,
        phoneVerified: approve && called && located !== null,
      });
      setDone(approve && partner ? "Approved. The clinic is open on its 30-day trial." : "Rejected.");
    } catch {
      setError("That did not go through. It may already be decided, or the code may be taken. Reload and try again.");
    } finally {
      setBusy(false);
    }
  };

  if (done) {
    return (
      <li className="surface flex items-center gap-3 p-4" role="status" data-testid="application-done">
        <Check aria-hidden className="size-5 text-ok" /> <span><strong>{app.label}</strong>: {done}</span>
      </li>
    );
  }
  return (
    <li className="surface space-y-3 p-4" data-testid="application-card">
      <div>
        <p className="text-lg font-medium">{app.label}</p>
        <p className="text-muted-foreground">
          {app.kind} · {app.city} ·{" "}
          <a href={`tel:${app.phone.replace(/[^+\d]/g, "")}`} className="font-medium text-primary underline underline-offset-4">{app.phone}</a>
        </p>
        <p className="text-sm text-muted-foreground">
          Registration no.: {app.registrationNo ?? "not given"}
          {app.applicantEmail && ` · ${app.applicantEmail}`}
        </p>
      </div>
      <div className="space-y-1">
        <label htmlFor={`code-${app.id}`} className="text-sm font-medium">Code for the sign (optional)</label>
        <input id={`code-${app.id}`} value={code} maxLength={24} onChange={(e) => setCode(e.target.value.toUpperCase().replace(/[^A-Z0-9]/g, ""))} className={`${input} font-mono tracking-widest`} />
      </div>
      <div className="space-y-1">
        <label htmlFor={`place-${app.id}`} className="text-sm font-medium">Place on the map: latitude, longitude (optional)</label>
        <input id={`place-${app.id}`} value={place} placeholder="22.7196, 75.8577" onChange={(e) => setPlace(e.target.value)} className={input} />
        <p className="text-sm text-muted-foreground">In Google Maps, long-press the clinic and copy the two numbers. Without it the clinic is not shown in Nearby.</p>
        {badPlace && <p role="alert" className="text-sm text-destructive">That is not a latitude and longitude.</p>}
      </div>
      <label className="flex cursor-pointer items-start gap-3 text-sm">
        <input type="checkbox" checked={called} onChange={(e) => setCalled(e.target.checked)} className="mt-0.5 size-4 shrink-0 accent-[var(--accent-brand)]" data-testid="called-checkbox" />
        <span>I called this number and a person at the clinic answered. (Needed, together with a place, for it to be listed in Nearby.)</span>
      </label>
      <div className="flex gap-2">
        <Button disabled={busy || badPlace} onClick={() => void decide(true)}>Approve</Button>
        <Button variant="outline" disabled={busy} onClick={() => void decide(false)}>Reject</Button>
      </div>
      {error && <p role="alert" className="text-sm text-destructive">{error}</p>}
    </li>
  );
}

function PartnerRow({ p }: { p: AdminPartner }) {
  const [place, setPlace] = useState("");
  const [note, setNote] = useState<string | null>(null);
  const located = place.trim() ? parseLatLng(place) : null;
  const run = async (what: () => Promise<void>, ok: string) => {
    try {
      await what();
      setNote(ok);
    } catch {
      setNote("That did not go through.");
    }
  };
  const plan =
    p.subscriptionStatus === "trial" ? `Trial${p.trialEndsAt ? ` to ${p.trialEndsAt.slice(0, 10)}` : ""}` : p.subscriptionStatus === "active" ? `Active${p.monthlyPriceInr ? ` · ₹${p.monthlyPriceInr}/month` : ""}` : p.subscriptionStatus === "past_due" ? "Payment overdue" : "Cancelled";
  return (
    <li className="surface space-y-2 p-4" data-testid="partner-row">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="font-medium">{p.label} <span className="font-mono text-sm text-muted-foreground">{p.code}</span></p>
        <span className="rounded-full bg-secondary px-2.5 py-0.5 text-sm">{plan}</span>
      </div>
      <p className="flex flex-wrap gap-2 text-sm">
        {!p.active && <span className="rounded-full bg-destructive/10 px-2 py-0.5 text-destructive">Switched off</span>}
        {p.hidden && <span className="rounded-full bg-destructive/10 px-2 py-0.5 text-destructive">Hidden by patient reports</span>}
        {p.recentReports > 0 && <span className="rounded-full bg-secondary px-2 py-0.5">{p.recentReports} reports in 30 days</span>}
        {!p.phoneVerified && <span className="rounded-full bg-secondary px-2 py-0.5">Phone not verified</span>}
      </p>
      <div className="flex flex-wrap items-center gap-2">
        {!p.phoneVerified && <Button variant="outline" onClick={() => void run(() => api.adminSetPartnerPhoneVerified(p.id, true), "Phone marked as verified.")}>Phone answered</Button>}
        {(p.hidden || p.recentReports > 0) && <Button variant="outline" onClick={() => void run(() => api.adminClearPartnerReports(p.id), "Reports cleared.")}>Clear reports</Button>}
        <input value={place} aria-label={`Location for ${p.label}`} placeholder="Set location: 22.7196, 75.8577" onChange={(e) => setPlace(e.target.value)} className={`${input} max-w-60`} />
        <Button variant="outline" disabled={!located} onClick={() => located && void run(() => api.adminSetPartnerLocation(p.id, located.lat, located.lng), "Location saved.")}>Save location</Button>
      </div>
      {note && <p role="status" className="text-sm text-muted-foreground">{note}</p>}
      {visitFlowEnabled() && <PartnerOwnerTools partnerId={p.id} label={p.label} />}
    </li>
  );
}

/** The owner's page for clinics: who applied, who is listed, and what needs a look. Visible only to the owner. */
export function PartnersConsole() {
  const admin = useIsAdmin();
  const applications = useAdminApplications();
  const partners = useAdminPartners();
  if (admin.status === "loading" && admin.data === undefined) return <LoadingState rows={2} />;
  if (!admin.data) return <EmptyState icon={ShieldAlert} title="This page is for the owner of Rohini AI." />;
  const waiting = (applications.data ?? []).filter((a) => a.status === "pending");
  return (
    <div className="space-y-8" data-testid="partners-console">
      <section className="space-y-3" aria-label="Applications">
        <h2 className="font-heading text-lg text-ink">Applications waiting ({waiting.length})</h2>
        <p className="text-sm text-muted-foreground">Call the number and check the registration number before approving. Patients are sent to what is listed.</p>
        {applications.status === "loading" && !applications.data && <LoadingState rows={2} />}
        {applications.data && waiting.length === 0 && <p className="text-muted-foreground">Nothing waiting.</p>}
        <ul className="space-y-3">{waiting.map((a) => <ApplicationCard key={a.id} app={a} />)}</ul>
      </section>
      {visitFlowEnabled() && <BookingHealthPanel />}
      <section className="space-y-3" aria-label="Clinics">
        <h2 className="font-heading text-lg text-ink">Clinics and doctors ({partners.data?.length ?? 0})</h2>
        {partners.status === "loading" && !partners.data && <LoadingState rows={2} />}
        {partners.data && partners.data.length === 0 && <p className="text-muted-foreground">None yet.</p>}
        <ul className="space-y-2">{(partners.data ?? []).map((p) => <PartnerRow key={p.id} p={p} />)}</ul>
      </section>
    </div>
  );
}
