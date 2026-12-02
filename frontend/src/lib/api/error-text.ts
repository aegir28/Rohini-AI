import { ApiError } from "./http/client";
import type { SafetyCheckResult } from "@/domain/types";
import { currentLocale, t, tr, type MessageKey } from "@/i18n";

/**
 * Every backend error code (backend/app/schemas/errors.py `ErrorCode`) mapped to a catalogue key.
 * A test fails when a backend code is missing here, so a new code cannot reach a Hindi reader in English.
 */
export const ERROR_CODE_KEYS: Record<string, MessageKey> = {
  BAD_REQUEST: "apierr.invalid",
  VALIDATION_ERROR: "apierr.invalid",
  UNAUTHENTICATED: "apierr.signIn",
  FORBIDDEN: "apierr.forbidden",
  NOT_FOUND: "apierr.notFound",
  METHOD_NOT_ALLOWED: "apierr.generic",
  CONFLICT: "apierr.conflict",
  PAYLOAD_TOO_LARGE: "apierr.tooLarge",
  HTTP_ERROR: "apierr.generic",
  INTERNAL_ERROR: "apierr.generic",
  SERVICE_UNAVAILABLE: "apierr.unavailable",
  CASE_NOT_FOUND: "apierr.notFound",
  RUN_NOT_FOUND: "apierr.notFound",
  TRACE_ITEM_NOT_FOUND: "apierr.notFound",
  PROFILE_NOT_FOUND: "apierr.notFound",
  DOCUMENT_NOT_FOUND: "apierr.notFound",
  DOCUMENT_LIMIT_REACHED: "apierr.docLimit",
  UPLOAD_NOT_RECEIVED: "apierr.uploadNotReceived",
  STORAGE_UNAVAILABLE: "apierr.storage",
  EVIDENCE_NOT_FOUND: "apierr.notFound",
  EVIDENCE_REVIEW_INVALID: "apierr.invalid",
  EVIDENCE_REVIEW_CONFLICT: "apierr.conflict",
  PERSON_NOT_FOUND: "apierr.notFound",
  INSUFFICIENT_CREDITS: "apierr.outOfReports",
  PAYMENTS_UNAVAILABLE: "apierr.unavailable",
  PAYMENTS_CURRENCY_UNAVAILABLE: "apierr.unavailable",
  PAYMENT_INVALID: "apierr.invalid",
  PERSON_LIMIT_REACHED: "apierr.invalid",
  PERSON_INCOMPLETE: "apierr.personIncomplete",
  SHARE_LINK_NOT_READY: "apierr.unavailable",
  PARTNER_CODE_INVALID: "apierr.invalid",
  PARTNER_CODE_ALREADY_USED: "apierr.invalid",
  NEW_CASES_PAUSED: "apierr.paused",
  CONSENT_REQUIRED: "apierr.consent",
  CONSENT_VERSION_MISMATCH: "apierr.consent",
  PROFILE_REQUIRED: "apierr.invalid",
  PROFILE_MISMATCH: "apierr.invalid",
  PROFILE_NOT_ALLOWED: "apierr.forbidden",
  NOT_INVITED: "apierr.notInvited",
  URGENT_HELP_NEEDED: "apierr.urgent",
};

/** Generic or technical codes: their server sentence is never shown, in any language. */
const NEVER_RAW = new Set(["VALIDATION_ERROR", "BAD_REQUEST", "INTERNAL_ERROR", "HTTP_ERROR", "METHOD_NOT_ALLOWED"]);

/**
 * Words for a failed request, in the language the person chose. Never shows the server's own text to a Hindi reader.
 *  1. a call that failed on this phone already carries a text in the chosen language (status 0 or a local id);
 *  2. a rate limit or a known code maps to the catalogue;
 *  3. English readers keep the short server sentence ("Add at least one document before starting.") unless the code
 *     is generic or technical; Hindi readers get the catalogue text of the code;
 *  4. an unknown code gets `fallback`, a text the caller already has in the chosen language.
 */
export function apiErrorText(e: unknown, fallback: string): string {
  if (!(e instanceof ApiError)) return fallback;
  if (e.status === 0 || e.requestId === "req_local") return e.message || fallback;
  if (e.status === 429) return t("apierr.rateLimited");
  const translated = tr(e.message);
  if (translated !== e.message) return translated;
  if (currentLocale() === "en" && !NEVER_RAW.has(e.code) && e.message && e.message.length < 140) {
    return e.message;
  }
  const key = ERROR_CODE_KEYS[e.code];
  return key ? t(key) : fallback;
}

/** True when the server's kill switch is on (new cases, uploads and chat messages are paused; reading stays open). */
export function isPaused(e: unknown): boolean {
  return e instanceof ApiError && e.code === "NEW_CASES_PAUSED";
}

const URGENT_CATEGORIES = ["cardiac", "stroke", "breathing", "bleeding", "self_harm"] as const;

/**
 * The server runs its own red-flag screen when a case is created (URGENT_HELP_NEEDED). When it fires, the screens show the
 * same urgent-care page as the client check does. Only the category comes back, never the person's words.
 */
export function urgentFromError(e: unknown): SafetyCheckResult | null {
  if (!(e instanceof ApiError) || e.code !== "URGENT_HELP_NEEDED") return null;
  const category = URGENT_CATEGORIES.find((c) => c === e.details?.category);
  return { redFlag: true, matched: [], ...(category ? { category } : {}) };
}
