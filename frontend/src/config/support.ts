/**
 * The support / grievance contact, set in the build environment (NEXT_PUBLIC_SUPPORT_CONTACT): an email address, a web
 * link or a phone number. Nothing is invented: when the variable is empty the contact is hidden everywhere.
 * The founder decides the address; see company/engineering/safety-fixes.md.
 */
export type SupportContact = { text: string; href?: string };

export function parseSupportContact(raw: string | undefined): SupportContact | null {
  const text = (raw ?? "").trim();
  if (!text || text.length > 200) return null;
  if (/^https:\/\/\S+$/i.test(text)) return { text, href: text };
  if (/^[^\s@<>]+@[^\s@<>]+\.[^\s@<>]+$/.test(text)) return { text, href: `mailto:${text}` };
  if (/^\+?[\d\s()-]{6,20}$/.test(text)) return { text, href: `tel:${text.replace(/[^\d+]/g, "")}` };
  return { text };
}

export const SUPPORT_CONTACT: SupportContact | null = parseSupportContact(process.env.NEXT_PUBLIC_SUPPORT_CONTACT);
