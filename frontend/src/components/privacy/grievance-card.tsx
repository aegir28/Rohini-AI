"use client";

import Link from "next/link";
import { grievanceContacts, hasAnyContact, type GrievanceContacts } from "@/config/grievance";
import type { Lang } from "@/domain/case-report";
import { tdr } from "@/i18n/data-rights-text";

function Line({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1 px-4 py-3">
      <dt className="text-sm text-muted-foreground">{label}</dt>
      <dd className="min-w-0 break-all font-medium">{children}</dd>
    </div>
  );
}

/**
 * The configured support contact and grievance officer. Every line is hidden when its configuration is empty; nothing is
 * invented or filled in. The "send a privacy concern" button is always there, because it needs no contact detail.
 */
export function GrievanceCard({ lang, contacts = grievanceContacts() }: { lang: Lang; contacts?: GrievanceContacts }) {
  const { support, officerName, officerEmail } = contacts;
  return (
    <div className="space-y-4" data-testid="grievance-card">
      {hasAnyContact(contacts) ? (
        <dl className="divide-y rounded-2xl border bg-card">
          {support && (
            <Line label={tdr("dr.contact.support", {}, lang)}>
              {support.href ? <a className="underline underline-offset-4" href={support.href}>{support.text}</a> : support.text}
            </Line>
          )}
          {officerName && <Line label={`${tdr("dr.contact.officer", {}, lang)}: ${tdr("dr.contact.name", {}, lang)}`}>{officerName}</Line>}
          {officerEmail && (
            <Line label={`${tdr("dr.contact.officer", {}, lang)}: ${tdr("dr.contact.email", {}, lang)}`}>
              <a className="underline underline-offset-4" href={officerEmail.href}>{officerEmail.text}</a>
            </Line>
          )}
        </dl>
      ) : (
        <p className="text-muted-foreground" data-testid="grievance-none">{tdr("dr.contact.none", {}, lang)}</p>
      )}
      <Link
        href="/profile/privacy/requests"
        className="flex min-h-12 w-full items-center justify-center rounded-full bg-primary px-5 text-base font-medium text-primary-foreground"
        data-testid="grievance-write"
      >
        {tdr("dr.contact.write", {}, lang)}
      </Link>
    </div>
  );
}
