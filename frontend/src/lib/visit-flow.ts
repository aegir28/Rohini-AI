/**
 * The patient's Visit Flow v2 (clock slots, consent v2, bookings, notices inbox) is behind ONE public flag. It must be
 * switched on together with the server's ADVISORAI_VISIT_FLOW_ENABLED: with the server flag off every new route answers
 * 404. Default OFF: with the flag off the existing request flow (/nearby, /appointment, /appointments) is untouched.
 */
export function visitFlowEnabled(raw: string | undefined = process.env.NEXT_PUBLIC_VISIT_FLOW_ENABLED): boolean {
  return raw === "true" || raw === "1";
}

/** The consent wording version the server accepts today (backend `CONSENT_VERSION`). Bump with the wording. */
export const VISIT_CONSENT_VERSION = "vf2.1";
