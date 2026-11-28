import { SUPPORT_CONTACT, type SupportContact } from "./support";

/**
 * Who a person can write to about their data, set in the build environment. Nothing is invented: every value is hidden
 * when its variable is empty or malformed, and the founder decides the names and addresses.
 *   NEXT_PUBLIC_SUPPORT_CONTACT            a support email, web link or phone number (see ./support)
 *   NEXT_PUBLIC_GRIEVANCE_OFFICER_NAME     the grievance officer's name
 *   NEXT_PUBLIC_GRIEVANCE_OFFICER_EMAIL    the grievance officer's email address
 */
export interface GrievanceContacts {
  support: SupportContact | null;
  officerName: string | null;
  officerEmail: { text: string; href: string } | null;
}

export function parseOfficerName(raw: string | undefined): string | null {
  const text = (raw ?? "").trim().replace(/\s+/g, " ");
  if (!text || text.length > 120 || /[<>]/.test(text)) return null;
  return text;
}

export function parseOfficerEmail(raw: string | undefined): { text: string; href: string } | null {
  const text = (raw ?? "").trim();
  if (!text || text.length > 200 || !/^[^\s@<>]+@[^\s@<>]+\.[^\s@<>]+$/.test(text)) return null;
  return { text, href: `mailto:${text}` };
}

export function grievanceContacts(env: {
  support?: SupportContact | null;
  name?: string;
  email?: string;
} = {}): GrievanceContacts {
  return {
    support: env.support === undefined ? SUPPORT_CONTACT : env.support,
    officerName: parseOfficerName(env.name ?? process.env.NEXT_PUBLIC_GRIEVANCE_OFFICER_NAME),
    officerEmail: parseOfficerEmail(env.email ?? process.env.NEXT_PUBLIC_GRIEVANCE_OFFICER_EMAIL),
  };
}

export function hasAnyContact(c: GrievanceContacts): boolean {
  return Boolean(c.support || c.officerName || c.officerEmail);
}
