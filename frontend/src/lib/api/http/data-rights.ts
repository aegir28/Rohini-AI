import { z } from "zod";
import type { HttpClient } from "./client";

/**
 * Data rights (gate data_rights_workflows): export, withdraw every consent, privacy / wrong-report tickets, the
 * deletion receipt. Strict wire shapes; every one is checked against the backend surface in wire-parity.test.ts.
 */
export type TicketKind = "privacy_concern" | "report_error" | "correction" | "other";
export type TicketStatus = "open" | "in_review" | "resolved" | "closed";

export const ConsentWithdrawalWireSchema = z.strictObject({
  share_links_revoked: z.number().int().min(0),
  notice_devices_removed: z.number().int().min(0),
  reminders_stopped: z.number().int().min(0),
  app_consent_cleared: z.boolean(),
});

export interface ConsentWithdrawal {
  shareLinksRevoked: number;
  noticeDevicesRemoved: number;
  remindersStopped: number;
  appConsentCleared: boolean;
}

export const TicketWireSchema = z.strictObject({
  id: z.string().min(1),
  kind: z.enum(["privacy_concern", "report_error", "correction", "other"]),
  case_id: z.string().optional(),
  message: z.string(),
  status: z.enum(["open", "in_review", "resolved", "closed"]),
  resolution: z.string().optional(),
  created_at: z.string(),
  updated_at: z.string(),
});

export const TicketCreatedWireSchema = z.strictObject({ id: z.string().min(1) });

export interface SupportTicket {
  id: string;
  kind: TicketKind;
  caseId: string | null;
  message: string;
  status: TicketStatus;
  resolution: string | null;
  createdAt: string;
  updatedAt: string;
}

export interface NewTicket {
  kind: TicketKind;
  caseId?: string;
  message: string;
}

/** What the administrator sees: the same row plus who wrote it (a privacy concern has to be answerable). */
export interface AdminTicket extends SupportTicket {
  ownerUserId: string;
}

const AdminTicketWireSchema = TicketWireSchema.extend({ owner_user_id: z.string().min(1) });

export const DeletionReceiptWireSchema = z.strictObject({
  deleted_at: z.string(),
  removed: z.record(z.string(), z.number().int().min(0)).nullable(),
  files_removed: z.number().int().min(0),
  also_removed: z.array(z.string()),
  retained: z.array(z.strictObject({ item: z.string(), reason: z.string() })),
});

export interface DeletionReceipt {
  deletedAt: string;
  /** Counts of what was removed, by kind; null when the counts could not be read (the deletion still happened). */
  removed: Record<string, number> | null;
  filesRemoved: number;
  alsoRemoved: string[];
  retained: { item: string; reason: string }[];
}

/** The downloaded file: the JSON text exactly as the server made it, and a count per section for the screen. */
export interface DataExport {
  text: string;
  sections: { key: string; count: number }[];
}

export function decodeConsentWithdrawal(wire: unknown): ConsentWithdrawal {
  const w = ConsentWithdrawalWireSchema.parse(wire);
  return {
    shareLinksRevoked: w.share_links_revoked,
    noticeDevicesRemoved: w.notice_devices_removed,
    remindersStopped: w.reminders_stopped,
    appConsentCleared: w.app_consent_cleared,
  };
}

function decodeTicket(w: z.infer<typeof TicketWireSchema>): SupportTicket {
  return {
    id: w.id,
    kind: w.kind,
    caseId: w.case_id ?? null,
    message: w.message,
    status: w.status,
    resolution: w.resolution ?? null,
    createdAt: w.created_at,
    updatedAt: w.updated_at,
  };
}

export function decodeTickets(wire: unknown): SupportTicket[] {
  return z.array(TicketWireSchema).parse(wire).map(decodeTicket);
}

export function decodeAdminTickets(wire: unknown): AdminTicket[] {
  return z
    .array(AdminTicketWireSchema.partial({ case_id: true, resolution: true }))
    .parse(wire)
    .map((w) => ({ ...decodeTicket(w as z.infer<typeof TicketWireSchema>), ownerUserId: w.owner_user_id }));
}

export function decodeDeletionReceipt(wire: unknown): DeletionReceipt {
  const w = DeletionReceiptWireSchema.parse(wire);
  return {
    deletedAt: w.deleted_at,
    removed: w.removed,
    filesRemoved: w.files_removed,
    alsoRemoved: w.also_removed,
    retained: w.retained,
  };
}

/** Counts per top-level section, so the screen can say what the file contains without showing any content. */
export function summariseExport(text: string): DataExport {
  const parsed: unknown = JSON.parse(text);
  const sections: { key: string; count: number }[] = [];
  if (parsed && typeof parsed === "object" && !Array.isArray(parsed)) {
    for (const [key, value] of Object.entries(parsed as Record<string, unknown>)) {
      if (Array.isArray(value)) sections.push({ key, count: value.length });
    }
  }
  return { text, sections };
}

export async function fetchDataExport(client: HttpClient): Promise<DataExport> {
  const blob = await client.requestBlob("GET", "/me/data-export");
  return summariseExport(await blob.text());
}

export async function postWithdrawAllConsents(client: HttpClient): Promise<ConsentWithdrawal> {
  return decodeConsentWithdrawal(await client.request("POST", "/me/consent/withdraw"));
}

export async function postSupportTicket(client: HttpClient, input: NewTicket): Promise<string> {
  const body = { kind: input.kind, message: input.message, ...(input.caseId ? { case_id: input.caseId } : {}) };
  return TicketCreatedWireSchema.parse(await client.request("POST", "/me/support-tickets", { body })).id;
}

export async function fetchMyTickets(client: HttpClient): Promise<SupportTicket[]> {
  return decodeTickets(await client.request("GET", "/me/support-tickets"));
}

export async function fetchAdminTickets(client: HttpClient): Promise<AdminTicket[]> {
  return decodeAdminTickets(await client.request("GET", "/admin/support-tickets"));
}

export async function patchAdminTicket(
  client: HttpClient,
  id: string,
  input: { status: TicketStatus; resolution?: string },
): Promise<void> {
  await client.request("PATCH", `/admin/support-tickets/${encodeURIComponent(id)}`, {
    body: { status: input.status, ...(input.resolution ? { resolution: input.resolution } : {}) },
  });
}

export async function postDeleteAccount(client: HttpClient): Promise<DeletionReceipt | null> {
  const wire = await client.request("POST", "/me/account-deletion", { body: { confirm: "DELETE", receipt: true } });
  const parsed = DeletionReceiptWireSchema.safeParse(wire);
  return parsed.success ? decodeDeletionReceipt(wire) : null;
}
