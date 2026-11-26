"use client";

import { LifeBuoy } from "lucide-react";
import { SettingsControlRow } from "@/components/settings/settings-row";
import { SUPPORT_CONTACT, type SupportContact } from "@/config/support";
import { t } from "@/i18n";
import type { Lang } from "@/domain/case-report";
import { ta } from "@/i18n/app-text";

/** A Settings row with the contact. Renders nothing when no contact is configured. */
export function SupportContactRow({ lang, contact = SUPPORT_CONTACT }: { lang: Lang; contact?: SupportContact | null }) {
  if (!contact) return null;
  return (
    <SettingsControlRow icon={LifeBuoy} testId="support-contact-row">
      <span className="min-w-0 flex-1">
        <span className="block font-medium">{ta("set.support", {}, lang)}</span>
        {contact.href ? (
          <a href={contact.href} className="block break-all text-sm text-muted-foreground underline underline-offset-4">{contact.text}</a>
        ) : (
          <span className="block break-all text-sm text-muted-foreground">{contact.text}</span>
        )}
      </span>
    </SettingsControlRow>
  );
}

/** One line under an error: where to write if the problem stays. Renders nothing when no contact is configured. */
export function SupportContactNote({ contact = SUPPORT_CONTACT }: { contact?: SupportContact | null }) {
  if (!contact) return null;
  return (
    <p className="max-w-md text-sm text-muted-foreground" data-testid="support-contact-note">
      {t("support.note")}{" "}
      {contact.href ? (
        <a href={contact.href} className="font-medium text-foreground underline underline-offset-4">{contact.text}</a>
      ) : (
        <span className="font-medium text-foreground">{contact.text}</span>
      )}
    </p>
  );
}
