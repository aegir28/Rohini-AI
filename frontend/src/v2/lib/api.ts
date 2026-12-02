import { effectiveApiMode } from "@/lib/environment";
import { clearCache, invalidate, key } from "./swr";
import type { ConsentStatus, CreditsInfo, FollowUp, FollowUpMessage, Onboarding, PatientReport, Profile, ProgressFeed, ReportListItem, UploadedFile } from "./schemas";

/** A failed call, with a code the screens can branch on and a message that is always safe to show to a patient. */
export class PatientApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
  ) {
    super(message);
    this.name = "PatientApiError";
  }
}
export const isNetworkError = (e: unknown): boolean => e instanceof PatientApiError && (e.code === "NETWORK_ERROR" || e.code === "OFFLINE" || e.code === "TIMEOUT");
export const isNoCredits = (e: unknown): boolean => e instanceof PatientApiError && (e.code === "INSUFFICIENT_CREDITS" || e.code === "NO_CREDITS");
export const isConsentRequired = (e: unknown): boolean => e instanceof PatientApiError && e.code === "CONSENT_REQUIRED";
export const isUrgentHelp = (e: unknown): boolean => e instanceof PatientApiError && e.code === "URGENT_HELP_NEEDED";
export const isPaused = (e: unknown): boolean => e instanceof PatientApiError && e.code === "NEW_CASES_PAUSED";
export const isProfileLimit = (e: unknown): boolean => e instanceof PatientApiError && e.code === "PERSON_LIMIT_REACHED";

/** A file the person picked. `blob` is the real file; the in-browser demo ignores its bytes. */
export interface PickedFile {
  name: string;
  size: number;
  type: string;
  blob?: Blob;
  /** Demo only: a sample file that fails its first upload, so the retry path can be seen. */
  failsOnce?: boolean;
}

/** Reads can be cancelled (a screen left, a profile switched): the HTTP client aborts the request, the mock ignores it. */
export interface ReadOptions {
  signal?: AbortSignal;
}

export interface NewProfileInput {
  name: string;
  age: number;
  sex: Profile["sex"];
}

export interface SubmitInput {
  profileId: string;
  story: string;
  uploadIds: string[];
  /** One key per Send press. A repeated request with the same key returns the same case and never charges twice. */
  idempotencyKey: string;
}

/**
 * Everything the patient app asks of the backend, in one place. Every call that touches a case, a report, a conversation
 * or an upload takes the ACTIVE PROFILE id, and the HTTP implementation sends it with the request, so one profile can
 * never see another's records (the server enforces the same rule). The mock implements the same interface in the browser.
 */
export interface PatientApi {
  getConsent(): Promise<ConsentStatus>;
  acceptConsent(version: string, policyVersion: string): Promise<ConsentStatus>;
  getOnboarding(): Promise<Onboarding>;
  completeTutorial(): Promise<Onboarding>;

  listProfiles(): Promise<Profile[]>;
  createProfile(input: NewProfileInput): Promise<Profile>;
  updateProfile(id: string, patch: Partial<NewProfileInput>): Promise<Profile>;
  deleteProfile(id: string): Promise<void>;

  getCredits(): Promise<CreditsInfo>;

  uploadFile(profileId: string, file: PickedFile, onProgress: (percent: number) => void): Promise<UploadedFile>;
  discardUpload(profileId: string, uploadId: string): Promise<void>;
  submitCase(input: SubmitInput): Promise<{ caseId: string }>;
  retryCase(profileId: string, caseId: string): Promise<void>;

  listReports(profileId: string, opts?: ReadOptions): Promise<ReportListItem[]>;
  getProgress(profileId: string, caseId: string, opts?: ReadOptions & { manual?: boolean }): Promise<ProgressFeed>;
  getReport(profileId: string, caseId: string, opts?: ReadOptions): Promise<PatientReport>;
  getFollowUp(profileId: string, caseId: string): Promise<FollowUp>;
  askFollowUp(profileId: string, caseId: string, text: string): Promise<{ added: FollowUpMessage[]; remaining: number; limit: number }>;

  exportMyData(): Promise<{ profiles: number; reports: number; generatedAt: string; data: unknown }>;
  deleteMyAccount(): Promise<void>;
}

let cached: PatientApi | null = null;
let override: PatientApi | null = null;

/** Tests inject their own implementation here. */
export function setPatientApiForTests(api: PatientApi | null): void {
  override = api;
}

export async function loadPatientApi(): Promise<PatientApi> {
  if (override) return override;
  if (cached) return cached;
  // The HTTP and mock implementations are loaded on demand so a build only ships the one it needs.
  cached = effectiveApiMode() === "http" ? (await import("./api-http")).createHttpPatientApi() : (await import("./api-mock")).createMockPatientApi();
  return cached;
}

/**
 * Which cached reads a successful write makes stale (see swr.ts). Keys all start with the profile id, so a write for one
 * profile never touches another's entries.
 */
const invalidationsFor: Record<string, (args: unknown[]) => string[] | "all"> = {
  submitCase: ([i]) => [key((i as SubmitInput).profileId, "")],
  retryCase: ([profileId]) => [key(profileId as string, "")],
  askFollowUp: ([profileId, caseId]) => [key(profileId as string, "report", caseId as string), key(profileId as string, "reports")],
  deleteProfile: ([id]) => [key(id as string, "")],
  deleteMyAccount: () => "all",
};

/** A proxy that loads the right implementation on first use, so screens can call `patientApi.x()` directly. */
export const patientApi: PatientApi = new Proxy({} as PatientApi, {
  get: (_t, prop: string) => async (...args: unknown[]) => {
    const api = await loadPatientApi();
    const result = await (api as unknown as Record<string, (...a: unknown[]) => unknown>)[prop](...args);
    const stale = invalidationsFor[prop]?.(args);
    if (stale === "all") clearCache();
    else stale?.forEach(invalidate);
    return result;
  },
});
