"use client";

import { useState } from "react";
import { Copy, Check } from "lucide-react";
import { Button } from "@/components/ui/button";
import { LoadingState } from "@/components/medical/states";
import type { Lang } from "@/domain/case-report";
import type { ClinicRole } from "@/domain/visit-clinic";
import { useQuery } from "@/lib/use-query";
import { visitClinicApi } from "@/lib/api/visit-clinic";
import { istWhen } from "@/lib/visit-clinic/logic";
import { tvc } from "@/i18n/visit-clinic-text";
import { errorKey, inputClass, Message, Section, TAP } from "./parts";

const ROLES: ClinicRole[] = ["owner", "doctor", "staff"];

/** The words an owner sends to the person they invited. The app sends no email, so this is copied and sent by hand. */
export function inviteMessage(email: string, clinic: string, role: ClinicRole, expiresAt: string, lang: Lang): string {
  return tvc("vc.team.message", { email, clinic, role: tvc(`vc.role.${role}`, {}, lang), when: istWhen(expiresAt, lang) }, lang);
}

function CopyMessage({ text, lang }: { text: string; lang: Lang }) {
  const [copied, setCopied] = useState(false);
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      /* the text is shown in full, so it can still be selected by hand */
    }
  };
  return (
    <div className="space-y-2 rounded-xl border p-3" data-testid="invite-helper">
      <p className="text-sm text-muted-foreground">{tvc("vc.team.noEmail", {}, lang)}</p>
      <p className="whitespace-pre-wrap rounded-lg bg-secondary px-3 py-2 text-base" data-testid="invite-text">{text}</p>
      <Button variant="outline" className={TAP} onClick={() => void copy()}>
        {copied ? <Check aria-hidden /> : <Copy aria-hidden />} {copied ? tvc("vc.team.copied", {}, lang) : tvc("vc.team.copy", {}, lang)}
      </Button>
    </div>
  );
}

/** TEAM (owner only): members and roles, invites by email with a copy-the-instructions helper, change role, remove. */
export function TeamScreen({ pid, clinicLabel, lang }: { pid: string; clinicLabel: string; lang: Lang }) {
  const members = useQuery(`vc-members:${pid}`, () => visitClinicApi.listMembers(pid));
  const invites = useQuery(`vc-invites:${pid}`, () => visitClinicApi.listInvites(pid));
  const [email, setEmail] = useState("");
  const [role, setRole] = useState<ClinicRole>("staff");
  const [message, setMessage] = useState<{ kind: "ok" | "error"; text: string } | null>(null);
  const [removing, setRemoving] = useState<string | null>(null);
  const [helper, setHelper] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const guard = async (fn: () => Promise<void>, okKey?: string) => {
    setBusy(true);
    setMessage(null);
    try {
      await fn();
      if (okKey) setMessage({ kind: "ok", text: tvc(okKey, {}, lang) });
      members.reload();
      invites.reload();
    } catch (e) {
      setMessage({ kind: "error", text: tvc(errorKey(e), {}, lang) });
    } finally {
      setBusy(false);
    }
  };
  const create = () =>
    guard(async () => {
      const cleaned = email.trim().toLowerCase();
      await visitClinicApi.createInvite(pid, cleaned, role);
      // The invite lasts 14 days from now: the helper tells the person until when.
      setHelper(inviteMessage(cleaned, clinicLabel, role, new Date(Date.now() + 14 * 86_400_000).toISOString(), lang));
      setEmail("");
    });

  if (!members.data || !invites.data) return <LoadingState rows={3} />;
  return (
    <div className="space-y-8" data-testid="team">
      <p className="text-base text-muted-foreground">{tvc("vc.team.intro", {}, lang)}</p>
      {message && <Message kind={message.kind}>{message.text}</Message>}
      <Section title={tvc("vc.team.title", {}, lang)} id="vc-members">
        <ul className="space-y-3">
          {members.data.map((m) => (
            <li key={m.userId} className="surface space-y-2 p-4" data-testid="member-row">
              <p className="break-all text-lg font-medium">{m.email} {m.isMe && <span className="text-sm font-normal text-muted-foreground">({tvc("vc.team.you", {}, lang)})</span>}</p>
              <div className="flex flex-wrap items-center gap-2">
                <label htmlFor={`role-${m.userId}`} className="sr-only">{tvc("vc.team.role", { email: m.email }, lang)}</label>
                <select id={`role-${m.userId}`} value={m.role} disabled={busy} onChange={(e) => void guard(() => visitClinicApi.setMemberRole(pid, m.userId, e.target.value as ClinicRole))} className={`${inputClass} w-40`}>
                  {ROLES.map((r) => <option key={r} value={r}>{tvc(`vc.role.${r}`, {}, lang)}</option>)}
                </select>
                {removing === m.userId ? (
                  <>
                    <Button className={TAP} disabled={busy} onClick={() => void guard(async () => { await visitClinicApi.removeMember(pid, m.userId); setRemoving(null); }, "vc.team.removed")}>{tvc("vc.team.removeYes", {}, lang)}</Button>
                    <Button variant="ghost" className={TAP} onClick={() => setRemoving(null)}>{tvc("vc.cancel", {}, lang)}</Button>
                  </>
                ) : (
                  <Button variant="outline" className={TAP} onClick={() => setRemoving(m.userId)}>{tvc("vc.team.remove", { email: m.email }, lang)}</Button>
                )}
              </div>
            </li>
          ))}
        </ul>
      </Section>

      <Section title={tvc("vc.team.invites", {}, lang)} id="vc-invites">
        {invites.data.length === 0 && <p className="text-muted-foreground">{tvc("vc.team.invitesNone", {}, lang)}</p>}
        <ul className="space-y-3">
          {invites.data.map((i) => (
            <li key={i.id} className="surface space-y-2 p-4" data-testid="invite-row">
              <p className="break-all text-lg font-medium">{i.email}</p>
              <p className="text-sm text-muted-foreground">{tvc(`vc.role.${i.role}`, {}, lang)} · {tvc("vc.team.expires", { when: istWhen(i.expiresAt, lang) }, lang)}</p>
              <div className="flex flex-wrap gap-2">
                <Button variant="outline" className={TAP} onClick={() => setHelper(inviteMessage(i.email, clinicLabel, i.role, i.expiresAt, lang))}>{tvc("vc.team.copy", {}, lang)}</Button>
                <Button variant="outline" className={TAP} disabled={busy} onClick={() => void guard(() => visitClinicApi.deleteInvite(pid, i.id))}>{tvc("vc.team.revoke", { email: i.email }, lang)}</Button>
              </div>
            </li>
          ))}
        </ul>
        <form className="space-y-3 rounded-xl border p-3" onSubmit={(e) => { e.preventDefault(); if (email.trim()) void create(); }}>
          <p className="font-medium">{tvc("vc.team.invite", {}, lang)}</p>
          <div className="space-y-1">
            <label htmlFor="inv-email" className="text-sm font-medium">{tvc("vc.team.email", {}, lang)}</label>
            <input id="inv-email" type="email" autoComplete="off" value={email} onChange={(e) => setEmail(e.target.value)} className={inputClass} />
          </div>
          <div className="space-y-1">
            <label htmlFor="inv-role" className="text-sm font-medium">{tvc("vc.team.roleField", {}, lang)}</label>
            <select id="inv-role" value={role} onChange={(e) => setRole(e.target.value as ClinicRole)} className={inputClass}>
              {ROLES.map((r) => <option key={r} value={r}>{tvc(`vc.role.${r}`, {}, lang)}</option>)}
            </select>
          </div>
          <Button type="submit" className={TAP} disabled={busy || !email.trim()}>{tvc("vc.team.create", {}, lang)}</Button>
        </form>
        {helper && <CopyMessage text={helper} lang={lang} />}
      </Section>
    </div>
  );
}
