import { z } from "zod/mini";
import { PatientApiError, type NewProfileInput, type PatientApi, type PickedFile } from "./api";
import { PACK_COPY } from "./constants";
import { call } from "./http";
import { hueFor } from "./hue";
import { decodeCaseList, decodeConsent, decodeFollowUp, decodeOnboarding, decodeProgress, decodeReport, type CreditsInfo, type Profile } from "./schemas";

/**
 * The live implementation, written against docs/v2/api-contract.md (consent, tutorial, idempotent case creation, the
 * patient-safe progress feed, the patient report, the 20-question chat) and the long-standing /people, /credits, /cases
 * and document-upload endpoints. Every path is in this one file, so a change to the contract is a single-file change.
 * People are the profiles: the owner is the person marked `is_self`, and an account holds at most five.
 */
const SEX_TO_WIRE = { Female: "F", Male: "M", Other: "X" } as const;
const SEX_FROM_WIRE = { F: "Female", M: "Male", X: "Other" } as const;
const enc = encodeURIComponent;
/** What the "I have this person's permission" tick is recorded against. */
const FAMILY_CONSENT_VERSION = "family-v1";
const DRAFT_CONCERN = "Records shared by the patient";

const PersonWire = z.object({ id: z.string(), display_name: z.string(), is_self: z.boolean(), sex: z.optional(z.enum(["F", "M", "X"])), age_years: z.optional(z.int()) });
const toProfile = (w: unknown): Profile => {
  const p = PersonWire.parse(w);
  return { id: p.id, name: p.display_name, age: p.age_years ?? null, sex: SEX_FROM_WIRE[p.sex ?? "X"], owner: p.is_self, hue: hueFor(p.id) };
};

const CreditsWire = z.object({
  balance: z.int(),
  can_buy: z.boolean(),
  packs: z._default(z.array(z.object({ id: z.string(), credits: z.int(), label: z.string(), prices: z.object({ INR: z.int() }) })), []),
  recent: z._default(z.array(z.object({ delta: z.int(), reason: z.string(), created_at: z.string() })), []),
  play: z.optional(z.nullable(z.object({ account_id: z.string(), products: z.array(z.object({ pack_id: z.string(), product_id: z.string() })) }))),
});
const UploadSlotWire = z.object({ document_id: z.string(), upload_url: z.string() });
const CaseWire = z.object({ id: z.string(), title: z.optional(z.string()), concern: z.optional(z.string()) });

/**
 * Files are attached before Send, so they need somewhere to live: a draft case for the active profile, made on the first
 * attachment and never listed as a report until Send starts its analysis. (One draft per profile at a time.)
 */
const drafts = new Map<string, { caseId: string; docs: Set<string> }>();
const uid = (): string => (typeof crypto !== "undefined" && crypto.randomUUID ? crypto.randomUUID() : `${Date.now()}-${Math.random().toString(36).slice(2)}`);

async function createCase(profileId: string, concern: string, key: string): Promise<string> {
  const w = CaseWire.parse(await call("POST", "/cases", { profileId, idempotencyKey: `case-${key}`, body: { concern, person_id: profileId, age_years: 0, sex: "X" } }));
  return w.id;
}
/** The story typed with attached files: the case already exists (it holds the files), so the server is told what the person wrote and screens it the same way as on case creation. */
async function setConcern(profileId: string, caseId: string, concern: string): Promise<void> {
  try {
    await call("PUT", `/cases/${enc(caseId)}/concern`, { profileId, body: { concern: concern.slice(0, 4000) } });
  } catch (e) {
    // 409: the analysis already started on an earlier press of Send (its answer was lost). Starting it again is idempotent.
    if (!(e instanceof PatientApiError && e.status === 409)) throw e;
  }
}
async function startAnalysis(profileId: string, caseId: string, key: string): Promise<void> {
  await call("POST", `/cases/${enc(caseId)}/analysis`, { profileId, idempotencyKey: `run-${key}` });
}

export function createHttpPatientApi(): PatientApi {
  return {
    async getConsent() {
      return decodeConsent(await call("GET", "/consent/status"));
    },
    async acceptConsent(version, policyVersion) {
      return decodeConsent(await call("POST", "/consent", { body: { version, policy_version: policyVersion, scope: "account" } }));
    },
    async getOnboarding() {
      return decodeOnboarding(await call("GET", "/onboarding/tutorial"));
    },
    async completeTutorial() {
      return decodeOnboarding(await call("POST", "/onboarding/tutorial", { body: { action: "complete" } }));
    },

    async listProfiles() {
      const w = z.object({ people: z.array(z.unknown()) }).parse(await call("GET", "/people"));
      return w.people.map(toProfile);
    },
    async createProfile(input: NewProfileInput) {
      return toProfile(
        await call("POST", "/people", {
          body: { display_name: input.name, relation: "other", sex: SEX_TO_WIRE[input.sex], age_years: input.age, consent: { accepted: true, version: FAMILY_CONSENT_VERSION } },
        }),
      );
    },
    async updateProfile(id, patch) {
      return toProfile(
        await call("PATCH", `/people/${enc(id)}`, {
          body: { ...(patch.name !== undefined ? { display_name: patch.name } : {}), ...(patch.sex ? { sex: SEX_TO_WIRE[patch.sex] } : {}), ...(patch.age !== undefined ? { age_years: patch.age } : {}) },
        }),
      );
    },
    async deleteProfile(id) {
      await call("DELETE", `/people/${enc(id)}`);
    },

    async getCredits(): Promise<CreditsInfo> {
      const w = CreditsWire.parse(await call("GET", "/credits"));
      return {
        balance: w.balance,
        canBuy: w.can_buy,
        packs: w.packs.filter((p) => PACK_COPY[p.id] || /single|family|care/i.test(p.label)).map((p) => ({ id: p.id, credits: p.credits, label: p.label, priceRupees: Math.round(p.prices.INR / 100) })),
        recent: w.recent.map((r) => ({ delta: r.delta, reason: r.reason, createdAt: r.created_at })),
        play: w.play ? { accountId: w.play.account_id, products: w.play.products.map((x) => ({ packId: x.pack_id, productId: x.product_id })) } : null,
      };
    },

    async uploadFile(profileId, file: PickedFile, onProgress) {
      if (!file.blob) throw new PatientApiError(0, "FILE_MISSING", "That file could not be read. Please pick it again.");
      onProgress(4);
      let draft = drafts.get(profileId);
      if (!draft) {
        draft = { caseId: await createCase(profileId, DRAFT_CONCERN, `draft-${uid()}`), docs: new Set() };
        drafts.set(profileId, draft);
      }
      const { caseId } = draft;
      const slot = UploadSlotWire.parse(
        await call("POST", `/cases/${enc(caseId)}/documents/upload-url`, { profileId, body: { name: file.name, type: "other", mime_type: file.type, size_bytes: file.size } }),
      );
      // The same request shape the signed-upload storage endpoint expects (multipart, file under the empty key).
      const form = new FormData();
      form.append("cacheControl", "3600");
      form.append("", file.blob);
      const sent = await new Promise<boolean>((resolve) => {
        const xhr = new XMLHttpRequest();
        xhr.open("PUT", slot.upload_url);
        xhr.upload.onprogress = (e) => e.lengthComputable && onProgress(Math.max(5, Math.min(95, Math.round((e.loaded / e.total) * 95))));
        xhr.onload = () => resolve(xhr.status >= 200 && xhr.status < 300);
        xhr.onerror = () => resolve(false);
        xhr.send(form);
      });
      if (!sent) throw new PatientApiError(0, "UPLOAD_FAILED", "That file didn't upload. Please try again.");
      await call("POST", `/cases/${enc(caseId)}/documents/${enc(slot.document_id)}/complete`, { profileId });
      draft.docs.add(slot.document_id);
      onProgress(100);
      return { id: slot.document_id, name: file.name, sizeBytes: file.size, kind: file.type === "application/pdf" ? "pdf" : "image" };
    },
    async discardUpload(profileId, uploadId) {
      const draft = drafts.get(profileId);
      if (!draft) return;
      draft.docs.delete(uploadId);
      await call("DELETE", `/cases/${enc(draft.caseId)}/documents/${enc(uploadId)}`, { profileId });
    },
    async submitCase({ profileId, story, uploadIds, idempotencyKey }) {
      const draft = drafts.get(profileId);
      let caseId: string;
      if (draft && uploadIds.length > 0) {
        // The staged files are already on the draft case. Its visible name takes the story's first words.
        caseId = draft.caseId;
        // Before anything is charged or started: the server-side urgent-help screen must see the story.
        if (story.trim()) await setConcern(profileId, caseId, story.trim());
        if (story.trim()) await call("PATCH", `/cases/${enc(caseId)}`, { profileId, body: { title: story.trim().replace(/\s+/g, " ").slice(0, 80) } }).catch(() => undefined);
      } else {
        caseId = await createCase(profileId, story.trim() || DRAFT_CONCERN, idempotencyKey);
        if (draft) void call("DELETE", `/cases/${enc(draft.caseId)}`, { profileId }).catch(() => undefined);
      }
      await startAnalysis(profileId, caseId, idempotencyKey);
      drafts.delete(profileId);
      return { caseId };
    },
    async retryCase(profileId, caseId) {
      await startAnalysis(profileId, caseId, `retry-${caseId}-${Date.now()}`);
    },

    async listReports(profileId, opts) {
      return decodeCaseList(await call("GET", "/cases", { profileId, query: { person_id: profileId }, signal: opts?.signal }), profileId);
    },
    async getProgress(profileId, caseId, opts) {
      return decodeProgress(await call("GET", `/cases/${enc(caseId)}/progress`, { profileId, signal: opts?.signal }), caseId);
    },
    async getReport(profileId, caseId, opts) {
      try {
        const [report, summary, chat] = await Promise.all([
          call("GET", `/cases/${enc(caseId)}/report`, { profileId, signal: opts?.signal }),
          call("GET", `/cases/${enc(caseId)}`, { profileId, signal: opts?.signal }),
          call("GET", `/cases/${enc(caseId)}/chat`, { profileId, signal: opts?.signal }),
        ]);
        const c = CaseWire.parse(summary);
        const f = decodeFollowUp(chat);
        return decodeReport(report, { profileId, title: c.title ?? c.concern ?? "Your report", questionsLeft: f.remaining, questionLimit: f.limit });
      } catch (e) {
        if (e instanceof PatientApiError && e.code === "RUN_NOT_FOUND") throw new PatientApiError(409, "NOT_READY", "This report isn't ready yet.");
        throw e;
      }
    },
    async getFollowUp(profileId, caseId) {
      return decodeFollowUp(await call("GET", `/cases/${enc(caseId)}/chat`, { profileId }));
    },
    async askFollowUp(profileId, caseId, text) {
      const r = decodeFollowUp(await call("POST", `/cases/${enc(caseId)}/chat`, { profileId, body: { message: text.slice(0, 500) } }));
      return { added: r.messages, remaining: r.remaining, limit: r.limit };
    },

    async exportMyData() {
      const raw = await call("GET", "/me/data-export");
      const w = z.object({ profiles: z._default(z.int(), 0), reports: z._default(z.int(), 0), generated_at: z._default(z.string(), new Date().toISOString()) }).parse(raw);
      return { profiles: w.profiles, reports: w.reports, generatedAt: w.generated_at, data: raw };
    },
    async deleteMyAccount() {
      await call("POST", "/me/account-deletion");
    },
  };
}
