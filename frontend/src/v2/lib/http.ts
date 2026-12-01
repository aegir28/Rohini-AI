import { mayUseConfiguredServices } from "@/lib/environment";
import { PatientApiError } from "./api";

/** A small JSON client for the patient API. It never logs, never puts a token in a URL, and turns every failure into a safe message. */
const API_PREFIX = "/api/v1";
export const PROFILE_HEADER = "X-Profile-Id";

let tokenGetter: (() => Promise<string | null>) | undefined;
/** The auth layer registers how to get the signed-in person's short-lived access token (never a service key). */
export function setTokenGetter(fn: (() => Promise<string | null>) | undefined): void {
  tokenGetter = fn;
}

export interface CallOptions {
  body?: unknown;
  query?: Record<string, string | undefined>;
  /** The active profile. Sent as a header (and by callers in the body or query where the contract asks for it). */
  profileId?: string;
  idempotencyKey?: string;
  signal?: AbortSignal;
  fetchImpl?: typeof fetch;
}

const baseUrl = (): string => (process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000").replace(/\/+$/, "");

const SAFE: Record<number, [string, string]> = {
  401: ["UNAUTHENTICATED", "Please sign in again."],
  402: ["INSUFFICIENT_CREDITS", "You are out of reports."],
  403: ["FORBIDDEN", "You don't have access to that."],
  404: ["NOT_FOUND", "We couldn't find that."],
  409: ["CONFLICT", "That changed in the meantime. Please try again."],
  423: ["NEW_CASES_PAUSED", "New reports are paused for a short while. Your saved reports are still available."],
  429: ["RATE_LIMITED", "Too many requests. Please wait a moment."],
};

export async function call(method: string, path: string, opts: CallOptions = {}): Promise<unknown> {
  if (!mayUseConfiguredServices()) throw new PatientApiError(0, "NOT_AVAILABLE", "The live service is not available from this build.");
  const token = tokenGetter ? await tokenGetter().catch(() => null) : null;
  const qs = opts.query ? Object.entries(opts.query).filter(([, v]) => v !== undefined).map(([k, v]) => `${encodeURIComponent(k)}=${encodeURIComponent(v as string)}`).join("&") : "";
  const url = `${baseUrl()}${API_PREFIX}${path}${qs ? `?${qs}` : ""}`;
  let res: Response;
  try {
    res = await (opts.fetchImpl ?? fetch)(url, {
      method,
      signal: opts.signal,
      headers: {
        Accept: "application/json",
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
        ...(opts.body !== undefined ? { "Content-Type": "application/json" } : {}),
        ...(opts.profileId ? { [PROFILE_HEADER]: opts.profileId } : {}),
        ...(opts.idempotencyKey ? { "Idempotency-Key": opts.idempotencyKey } : {}),
      },
      body: opts.body !== undefined ? JSON.stringify(opts.body) : undefined,
    });
  } catch {
    throw new PatientApiError(0, typeof navigator !== "undefined" && navigator.onLine === false ? "OFFLINE" : "NETWORK_ERROR", "We couldn't reach Rohini. Check your connection.");
  }
  if (res.status === 204) return undefined;
  if (!res.ok) {
    let code: string | undefined;
    let serverMessage: string | undefined;
    try {
      const j = (await res.json()) as { error?: { code?: unknown; message?: unknown } };
      if (typeof j?.error?.code === "string") code = j.error.code;
      // The ONE server message that is passed through: the urgent-help text, which is fixed wording written for the person.
      if (code === "URGENT_HELP_NEEDED" && typeof j?.error?.message === "string" && j.error.message.length > 0 && j.error.message.length <= 1500) serverMessage = j.error.message;
    } catch {
      /* no readable body */
    }
    const [fallbackCode, message] = SAFE[res.status] ?? ["SERVER_ERROR", "Something went wrong on our side. Please try again."];
    throw new PatientApiError(res.status, code && /^[A-Z_]{3,40}$/.test(code) ? code : fallbackCode, serverMessage ?? message);
  }
  try {
    return await res.json();
  } catch {
    throw new PatientApiError(res.status, "UNEXPECTED_RESPONSE", "We got an unexpected answer. Please try again.");
  }
}
