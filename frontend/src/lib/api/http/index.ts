import { z } from "zod";
import type { CaseReport } from "@/domain/case-report";
import { mayUseConfiguredServices } from "@/lib/environment";
import type {
  AdminAccuracy,
  AdminErrorReport,
  AdminErrorStats,
  AdminRegistries,
  AdvisorApi,
  SampleQueueItem,
  SampleRatingRow,
} from "../types";
import { ApiError, createHttpClient, type HttpClient } from "./client";
import {
  fetchAdminTickets,
  fetchDataExport,
  fetchMyTickets,
  patchAdminTicket,
  postDeleteAccount,
  postSupportTicket,
  postWithdrawAllConsents,
} from "./data-rights";
import { decodeEvidenceReview, decodeEvidenceReviewResult, encodeReview } from "./evidence";
import {
  ALLOWED_UPLOAD_TYPES,
  resolveUploadType,
  MAX_UPLOAD_BYTES,
  UploadUrlWireSchema,
  decodeCaseSummary,
  decodeDocumentItem,
  decodeSafetyCheck,
  encodeNewCase,
  guessDocumentType,
} from "./resources";
import {
  type Health,
  HealthSchema,
  decodeComparison,
  decodeCrossReview,
  decodeEvidence,
  decodePerspectives,
  decodeQuestion,
  decodeQuestions,
  decodeReport,
  decodeRun,
  decodeSecondOpinion,
  decodeSynthesis,
  decodeTimeline,
  decodeTrace,
} from "./wire";
import type { DocumentItem } from "@/domain/types";
import { decodeChat } from "./chat";
import { decodeCreditOrder, decodeCreditPaid, decodeCredits, decodePlayConfirmed, encodePaymentProof } from "./credits";
import { decodePeople, decodePerson, decodeHealthBook, encodeNewPerson, encodePersonPatch } from "./people";
import {
  decodeCaseFacts,
  decodeCreatedShareLink,
  decodeFactReview,
  decodeShareLinkFeedback,
  decodeShareLinkSummary,
  decodeSharedCase,
  encodeCreateShareLinkInput,
  encodeFactAnswer,
  encodeSubmitFeedbackInput,
} from "./case-share";
import { decodeCodeChecked, decodeCodeRedeemed, decodeNearbyPartner } from "./partners";
import { AdminDecidedWireSchema, decodeAdminApplications, decodeAdminPartners } from "./admin-partners";
import { CreatedWireSchema, decodeAppointments, decodeApplication, decodeClinicAppointments, decodeOpenSlots, decodeSchedule } from "./appointments";
import { decodeClinicBilling, decodeClinicList, decodeClinicLookup, decodeClinicStats, decodeInbox, PlayConfirmedWireSchema } from "./clinic";
import { t } from "@/i18n";

export { ApiError, ApiNotAvailableError, createHttpClient } from "./client";
export { fromWire, toWire } from "./casing";
export { decodeCase, decodeReport, decodeRun, decodeSpecialistReport, decodeTrace } from "./wire";
export { decodeCaseSummary, decodeDocumentItem, decodeSafetyCheck, encodeNewCase } from "./resources";

/** Every `AdvisorApi` method. A test keeps this in step with the interface and the mock. */
export const ADVISOR_API_METHODS = [
  "listCases",
  "getCase",
  "getCaseOverview",
  "createCase",
  "renameCase",
  "deleteCase",
  "deleteAccount",
  "exportMyData",
  "withdrawAllConsents",
  "createSupportTicket",
  "listMySupportTickets",
  "listAdminSupportTickets",
  "updateAdminSupportTicket",
  "registerPushDevice",
  "unregisterPushDevice",
  "setReportLanguage",
  "getDocumentViewUrl",
  "getCaseChat",
  "askAboutCase",
  "getCredits",
  "createCreditOrder",
  "confirmCreditPayment",
  "confirmPlayPurchase",
  "listPeople",
  "addPerson",
  "updatePerson",
  "removePerson",
  "getHealthBook",
  "getEvidenceReview",
  "reviewEvidenceItem",
  "safetyCheck",
  "getDocuments",
  "uploadDocument",
  "removeDocument",
  "startAnalysis",
  "resumeAnalysis",
  "getRun",
  "getTimeline",
  "getPerspectives",
  "getEvidence",
  "getCrossReview",
  "getSynthesis",
  "getReport",
  "getCaseReport",
  "getRunCaseReport",
  "startReanalysis",
  "listReportVersions",
  "getWhatChanged",
  "getAdminStatus",
  "reportAdminError",
  "getAdminErrorStats",
  "listAdminErrorReports",
  "adminReanalyze",
  "getAdminAccuracy",
  "listAdminRegistries",
  "reviewAdminRegistryItem",
  "getAdminSampleQueue",
  "rateAdminSample",
  "listAdminSampleRatings",
  "markAdminSampleRating",
  "logReportDownload",
  "getAdminFullAnalysis",
  "getQuestions",
  "updateQuestion",
  "getTrace",
  "getSecondOpinion",
  "submitSecondOpinion",
  "getComparison",
  "createShareLink",
  "listShareLinks",
  "revokeShareLink",
  "listShareFeedback",
  "openSharedCase",
  "submitSharedCaseFeedback",
  "listSharedCaseFacts",
  "answerSharedCaseFact",
  "confirmSharedCaseOverall",
  "getCaseFactReview",
  "checkPartnerCode",
  "redeemPartnerCode",
  "getNearbyPartners",
  "recordPartnerLead",
  "reportPartner",
  "getMyClinics",
  "lookupClinic",
  "sendCaseToClinic",
  "getClinicStats",
  "getClinicBilling",
  "confirmClinicPlaySubscription",
  "getClinicInbox",
  "openClinicInboxCase",
  "requestAppointment",
  "getMyAppointments",
  "cancelAppointment",
  "getClinicAppointments",
  "decideClinicAppointment",
  "markClinicAppointmentAttendance",
  "getClinicSchedule",
  "setClinicSchedule",
  "getClinicOpenSlots",
  "applyToRegisterClinic",
  "getMyClinicApplication",
  "adminListClinicApplications",
  "adminDecideClinicApplication",
  "adminListPartners",
  "adminSetPartnerLocation",
  "adminSetPartnerPhoneVerified",
  "adminClearPartnerReports",
] as const satisfies readonly (keyof AdvisorApi)[];

/**
 * The HTTP implementation of `AdvisorApi`.
 *
 * Everything the backend serves is wired: cases, the safety check, documents (library, secure upload, remove), run
 * start and status, and the finished analysis (timeline, perspectives, evidence, cross-review, synthesis, report,
 * questions with the person's own status and notes, trace, second opinion and comparison). Each result read
 * answers `null` while the backend says there is nothing yet ("no analysis finished for this case"): the screens'
 * empty state, never a made-up result. The mock implementation is untouched and stays the default.
 */
export function createHttpApi(client: HttpClient = defaultHttpClient()): AdvisorApi {
  /** A finished-analysis read. 404 means "nothing there yet" (the empty state), anything else is a real error. */
  const readResult = async <T>(path: string, decode: (wire: unknown) => T): Promise<T | null> => {
    const wire = await orNull(client.request("GET", path), RESULT_NOT_THERE);
    return wire === null ? null : decode(wire);
  };
  const results = (caseId: string, what: string) => `/cases/${enc(caseId)}/results/${what}`;

  /** A 404 from a "get one" call is "there is none", not an error the screen must show. */
  const orNull = async <T>(call: Promise<T>, codes: string[]): Promise<T | null> => {
    try {
      return await call;
    } catch (e) {
      if (e instanceof ApiError && e.status === 404 && codes.includes(e.code)) return null;
      throw e;
    }
  };

  const api: AdvisorApi = {
    async listCases() {
      const wire = await client.request("GET", "/cases");
      return z.array(z.unknown()).parse(wire).map(decodeCaseSummary);
    },
    async getCase(caseId) {
      const wire = await orNull(client.request("GET", `/cases/${enc(caseId)}`), ["CASE_NOT_FOUND"]);
      return wire === null ? null : decodeCaseSummary(wire);
    },
    async getCaseOverview(caseId) {
      const summary = await api.getCase(caseId);
      if (!summary) return null;
      const documents = await api.getDocuments(caseId);
      const analysisAvailable = summary.status === "complete" || summary.status === "partial";
      // The first two sections of the report are the plain-language summary; each statement links to its trace.
      const report = analysisAvailable ? await api.getReport(caseId) : null;
      const highlights = (report?.sections ?? [])
        .filter((s) => s.number <= 2)
        .flatMap((s) => s.items)
        .filter((i) => i.kind !== "template" && !!i.id)
        .slice(0, 4)
        .map((i) => ({ id: i.id as string, text: i.text, ...(i.flag ? { flag: i.flag } : {}) }));
      return { summary, documents, highlights, analysisAvailable };
    },
    async createCase(input) {
      return decodeCaseSummary(await client.request("POST", "/cases", { body: encodeNewCase(input) }));
    },
    async setReportLanguage(caseId, language) {
      return decodeCaseSummary(
        await client.request("PUT", `/cases/${enc(caseId)}/report-language`, { body: { report_language: language } }),
      );
    },
    async getDocumentViewUrl(caseId, docId) {
      const wire = await orNull(client.request("GET", `/cases/${enc(caseId)}/documents/${enc(docId)}/view-url`), [
        "DOCUMENT_NOT_FOUND",
        "SERVICE_UNAVAILABLE",
      ]);
      return wire === null ? null : z.object({ url: z.string().min(1), expires_in: z.number() }).parse(wire).url;
    },
    async getCaseChat(caseId) {
      return decodeChat(await client.request("GET", `/cases/${enc(caseId)}/chat`));
    },
    async askAboutCase(caseId, message, language) {
      // One key per tap: a retry of the SAME question never uses a second question of the allowance.
      return decodeChat(
        await client.request("POST", `/cases/${enc(caseId)}/chat`, {
          body: { message, ...(language ? { language } : {}) },
          headers: { "Idempotency-Key": newIdempotencyKey("chat") },
        }),
      );
    },
    async getCredits() {
      return decodeCredits(await client.request("GET", "/credits"));
    },
    async createCreditOrder(packId, currency) {
      return decodeCreditOrder(await client.request("POST", "/credits/orders", { body: { pack_id: packId, currency } }));
    },
    async confirmPlayPurchase(productId, purchaseToken) {
      return decodePlayConfirmed(
        await client.request("POST", "/credits/play/confirm", { body: { product_id: productId, purchase_token: purchaseToken } }),
      );
    },
    async confirmCreditPayment(proof) {
      return decodeCreditPaid(await client.request("POST", "/credits/confirm", { body: encodePaymentProof(proof) }));
    },
    async listPeople() {
      return decodePeople(await client.request("GET", "/people"));
    },
    async addPerson(input) {
      // One key per form submit: a retry of the SAME tap adds the same person once.
      return decodePerson(
        await client.request("POST", "/people", { body: encodeNewPerson(input), headers: { "Idempotency-Key": newIdempotencyKey("person") } }),
      );
    },
    async updatePerson(personId, patch) {
      return decodePerson(await client.request("PATCH", `/people/${enc(personId)}`, { body: encodePersonPatch(patch) }));
    },
    async removePerson(personId) {
      await client.request("DELETE", `/people/${enc(personId)}`);
    },
    async getHealthBook(personId, lang) {
      return decodeHealthBook(await client.request("GET", `/people/${enc(personId)}/health-book?lang=${enc(lang)}`));
    },
    async getEvidenceReview(caseId) {
      return decodeEvidenceReview(await client.request("GET", `/cases/${enc(caseId)}/evidence`));
    },
    async reviewEvidenceItem(caseId, docId, itemId, input) {
      // One key per decision: a retry of the SAME click is the same decision, never a second row in the trail.
      const wire = await client.request(
        "POST",
        `/cases/${enc(caseId)}/evidence/${enc(docId)}/items/${enc(itemId)}/review`,
        { body: encodeReview(input), headers: { "Idempotency-Key": newIdempotencyKey("evidence") } },
      );
      return decodeEvidenceReviewResult(wire);
    },
    async renameCase(caseId, title) {
      return decodeCaseSummary(await client.request("PATCH", `/cases/${enc(caseId)}`, { body: { title } }));
    },
    async deleteCase(caseId) {
      await client.request("DELETE", `/cases/${enc(caseId)}`);
    },
    async deleteAccount() {
      return postDeleteAccount(client);
    },
    async exportMyData() {
      return fetchDataExport(client);
    },
    async withdrawAllConsents() {
      return postWithdrawAllConsents(client);
    },
    async createSupportTicket(input) {
      return postSupportTicket(client, input);
    },
    async listMySupportTickets() {
      return fetchMyTickets(client);
    },
    async listAdminSupportTickets() {
      return fetchAdminTickets(client);
    },
    async updateAdminSupportTicket(id, input) {
      await patchAdminTicket(client, id, input);
    },
    async registerPushDevice(token, locale) {
      await client.request("POST", "/me/push-devices", { body: { token, locale } });
    },
    async unregisterPushDevice(token) {
      await client.request("POST", "/me/push-devices/remove", { body: { token } });
    },
    async safetyCheck(input) {
      const body = { text: input.text, current_symptoms: input.currentSymptoms };
      return decodeSafetyCheck(await client.request("POST", "/cases/safety-check", { body }));
    },

    async getDocuments(caseId) {
      const wire = await orNull(client.request("GET", `/cases/${enc(caseId)}/documents`), ["CASE_NOT_FOUND"]);
      return wire === null ? [] : z.array(z.unknown()).parse(wire).map(decodeDocumentItem);
    },
    async uploadDocument(caseId, file) {
      if (!file.blob) throw new Error("uploadDocument needs the file itself when talking to the backend.");
      return uploadDocument(client, caseId, file.name, file.blob);
    },
    async removeDocument(caseId, docId) {
      await client.request("DELETE", `/cases/${enc(caseId)}/documents/${enc(docId)}`);
    },

    async startAnalysis(caseId) {
      // One fresh key per click: a retried request of the SAME click is the same run, never a second one.
      const wire = await client.request("POST", `/cases/${enc(caseId)}/analysis`, {
        headers: { "Idempotency-Key": newIdempotencyKey("analysis") },
      });
      return { runId: z.object({ run_id: z.string().min(1) }).parse(wire).run_id };
    },
    async resumeAnalysis(runId) {
      await client.request("POST", `/analysis/${enc(runId)}/resume`);
    },
    async getRun(runId) {
      const wire = await orNull(client.request("GET", `/analysis/${enc(runId)}`), ["RUN_NOT_FOUND"]);
      return wire === null ? null : decodeRun(wire);
    },

    getTimeline: (caseId) => readResult(results(caseId, "timeline"), decodeTimeline),
    getPerspectives: (caseId) => readResult(results(caseId, "perspectives"), decodePerspectives),
    getEvidence: (caseId) => readResult(results(caseId, "evidence"), decodeEvidence),
    getCrossReview: (caseId) => readResult(results(caseId, "cross-review"), decodeCrossReview),
    getSynthesis: (caseId) => readResult(results(caseId, "synthesis"), decodeSynthesis),
    getReport: (caseId) => readResult(results(caseId, "report"), decodeReport),
    getCaseReport: (caseId) => readResult(results(caseId, "case-report"), (wire) => wire as CaseReport),
    async startReanalysis(caseId, input) {
      const wire = await client.request("POST", `/cases/${enc(caseId)}/reanalysis`, {
        headers: { "Idempotency-Key": newIdempotencyKey("reanalysis") },
        body: { ...(input.note?.trim() ? { note: input.note.trim() } : {}), mode: input.mode },
      });
      const out = z.object({ run_id: z.string().min(1), mode: z.enum(["quick", "full"]) }).parse(wire);
      return { runId: out.run_id, mode: out.mode };
    },
    async listReportVersions(caseId) {
      const wire = await client.request("GET", `/cases/${enc(caseId)}/report-versions`);
      return z
        .array(z.object({ version: z.number(), run_id: z.string(), created_at: z.string().nullish(), mode: z.enum(["first", "quick", "full"]), note: z.string().nullish() }))
        .parse(wire)
        .map((v) => ({ version: v.version, runId: v.run_id, mode: v.mode, ...(v.created_at ? { createdAt: v.created_at } : {}), ...(v.note ? { note: v.note } : {}) }));
    },
    async getWhatChanged(runId) {
      const wire = await orNull(client.request("GET", `/analysis/${enc(runId)}/what-changed`), ["RUN_NOT_FOUND"]);
      return wire === null ? null : z.object({ lines: z.array(z.string()) }).parse(wire).lines;
    },
    async getAdminStatus() {
      try {
        await client.request("GET", "/admin/me");
        return true;
      } catch (e) {
        if (e instanceof ApiError) return false; // anyone who is not an administrator gets a plain 404
        throw e;
      }
    },
    async reportAdminError(input) {
      const wire = await client.request("POST", "/admin/error-reports", {
        body: { case_id: input.caseId ?? null, run_id: input.runId ?? null, section: input.section ?? null, mistake: input.mistake, note: input.note ?? null },
      });
      return z.object({ id: z.string() }).parse(wire);
    },
    async getAdminErrorStats(days) {
      return (await client.request("GET", `/admin/error-stats?days=${days}`)) as AdminErrorStats;
    },
    async listAdminErrorReports() {
      return (await client.request("GET", "/admin/error-reports")) as AdminErrorReport[];
    },
    async adminReanalyze(caseIds, mode) {
      const wire = await client.request("POST", "/admin/reanalysis", { body: { case_ids: caseIds, mode } });
      return z.record(z.string(), z.string()).parse(wire);
    },
    async getAdminAccuracy(days) {
      return (await client.request("GET", `/admin/accuracy?days=${days}`)) as AdminAccuracy;
    },
    async listAdminRegistries() {
      return (await client.request("GET", "/admin/registries")) as AdminRegistries;
    },
    async reviewAdminRegistryItem(registry, item, status, note) {
      await client.request("PUT", `/admin/registries/${enc(registry)}/${enc(item)}`, { body: { status, note: note ?? null } });
    },
    async getAdminSampleQueue(limit = 5) {
      return (await client.request("GET", `/admin/sample-queue?limit=${limit}`)) as SampleQueueItem[];
    },
    async rateAdminSample(input) {
      const wire = await client.request("POST", "/admin/sample-ratings", {
        body: { run_id: input.runId, case_id: input.caseId ?? null, rating: input.rating, comment: input.comment ?? null },
      });
      return z.object({ id: z.string() }).parse(wire);
    },
    async listAdminSampleRatings() {
      return (await client.request("GET", "/admin/sample-ratings")) as SampleRatingRow[];
    },
    async markAdminSampleRating(id, status, draftCase) {
      await client.request("POST", `/admin/sample-ratings/${enc(id)}/mark`, { body: { status, draft_case: draftCase ?? null } });
    },
    async logReportDownload(caseId, input) {
      await client.request("POST", `/cases/${enc(caseId)}/report-downloads`, {
        body: { ...(input.runId ? { run_id: input.runId } : {}), ...(input.version ? { version: input.version } : {}), kind: input.kind },
      });
    },
    async getAdminFullAnalysis(runId) {
      const wire = await client.request("GET", `/admin/runs/${enc(runId)}/full-analysis`);
      return z
        .object({ run_id: z.string(), artifacts: z.array(z.object({ kind: z.string(), key: z.string(), status: z.string(), payload: z.record(z.string(), z.unknown()) })) })
        .parse(wire);
    },
    async getRunCaseReport(runId) {
      const wire = await orNull(client.request("GET", `/analysis/${enc(runId)}/case-report`), ["RUN_NOT_FOUND"]);
      return wire === null ? null : (wire as CaseReport);
    },
    getQuestions: (caseId) => readResult(results(caseId, "questions"), decodeQuestions),
    async updateQuestion(caseId, questionId, patch) {
      // Only the person's own status and note; the AI's question is never changed.
      return decodeQuestion(
        await client.request("PATCH", `${results(caseId, "questions")}/${enc(questionId)}`, { body: patch }),
      );
    },
    getTrace: (caseId, itemId) => readResult(`${results(caseId, "trace")}/${enc(itemId)}`, decodeTrace),

    async getSecondOpinion(caseId) {
      const wire = await orNull(client.request("GET", `/cases/${enc(caseId)}/second-opinion`), ["CASE_NOT_FOUND"]);
      return wire === null ? { status: "none" as const } : decodeSecondOpinion(wire);
    },
    async submitSecondOpinion(caseId, file) {
      if (!file.blob) throw new Error("submitSecondOpinion needs the file itself when talking to the backend.");
      await uploadDocument(client, caseId, file.name, file.blob, "second-opinion");
      await client.request("POST", `/cases/${enc(caseId)}/second-opinion/analysis`, {
        headers: { "Idempotency-Key": newIdempotencyKey("second-opinion") },
      });
      return api.getSecondOpinion(caseId);
    },
    getComparison: (caseId) => readResult(results(caseId, "comparison"), decodeComparison),

    async createShareLink(caseId, input) {
      return decodeCreatedShareLink(
        await client.request("POST", `/cases/${enc(caseId)}/share-links`, { body: encodeCreateShareLinkInput(input) }),
      );
    },
    async listShareLinks(caseId) {
      const wire = await client.request("GET", `/cases/${enc(caseId)}/share-links`);
      return z.array(z.unknown()).parse(wire).map(decodeShareLinkSummary);
    },
    async revokeShareLink(caseId, linkId) {
      await client.request("DELETE", `/cases/${enc(caseId)}/share-links/${enc(linkId)}`);
    },
    async listShareFeedback(caseId) {
      const wire = await client.request("GET", `/cases/${enc(caseId)}/share-links/feedback`);
      return z.array(z.unknown()).parse(wire).map(decodeShareLinkFeedback);
    },
    async openSharedCase(token) {
      return decodeSharedCase(await client.request("GET", `/shared/${enc(token)}`));
    },
    async submitSharedCaseFeedback(token, input) {
      await client.request("POST", `/shared/${enc(token)}/feedback`, { body: encodeSubmitFeedbackInput(input) });
    },
    async listSharedCaseFacts(token) {
      return decodeCaseFacts(await client.request("GET", `/shared/${enc(token)}/facts`));
    },
    async answerSharedCaseFact(token, key, input) {
      await client.request("PUT", `/shared/${enc(token)}/facts/${enc(key)}`, { body: encodeFactAnswer(input) });
    },
    async confirmSharedCaseOverall(token) {
      await client.request("POST", `/shared/${enc(token)}/facts/overall`);
    },
    async getCaseFactReview(caseId) {
      return decodeFactReview(await client.request("GET", `/cases/${enc(caseId)}/share-links/fact-review`));
    },
    async getNearbyPartners(lat, lng, radiusKm) {
      const r = radiusKm !== undefined ? `&radius_km=${enc(String(radiusKm))}` : "";
      const wire = await client.request("GET", `/partners/nearby?lat=${enc(String(lat))}&lng=${enc(String(lng))}${r}`);
      const parsed = z.object({ partners: z.array(z.unknown()) }).parse(wire);
      return parsed.partners.map(decodeNearbyPartner);
    },
    async recordPartnerLead(partnerId, action) {
      await client.request("POST", `/partners/${enc(partnerId)}/lead`, { body: { action } });
    },
    async reportPartner(partnerId, reason) {
      await client.request("POST", `/partners/${enc(partnerId)}/report`, { body: { reason } });
    },
    async getMyClinics() {
      return decodeClinicList(await client.request("GET", "/clinic/me"));
    },
    async lookupClinic(code) {
      return decodeClinicLookup(await client.request("GET", `/clinic/lookup?code=${enc(code)}`));
    },
    async sendCaseToClinic(code, caseId, runId, label) {
      const body: Record<string, unknown> = { code, case_id: caseId, run_id: runId, consent: true };
      if (label && label.trim()) body.label = label.trim();
      await client.request("POST", "/clinic/send", { body });
    },
    async getClinicStats(partnerId) {
      return decodeClinicStats(await client.request("GET", `/clinic/${enc(partnerId)}/stats`));
    },
    async getClinicBilling(partnerId) {
      return decodeClinicBilling(await client.request("GET", `/clinic/${enc(partnerId)}/billing`));
    },
    async confirmClinicPlaySubscription(partnerId, productId, token) {
      const wire = await client.request("POST", `/clinic/${enc(partnerId)}/billing/play/confirm`, {
        body: { product_id: productId, purchase_token: token },
      });
      return PlayConfirmedWireSchema.parse(wire).subscription_status;
    },
    async getClinicInbox(partnerId) {
      return decodeInbox(await client.request("GET", `/clinic/${enc(partnerId)}/inbox`));
    },
    async openClinicInboxCase(partnerId, linkId) {
      return decodeSharedCase(await client.request("GET", `/clinic/${enc(partnerId)}/inbox/${enc(linkId)}`));
    },
    async requestAppointment(input) {
      const body: Record<string, unknown> = { code: input.code, date: input.date, slot: input.slot, consent: true };
      if (input.label && input.label.trim()) body.label = input.label.trim();
      if (input.caseId && input.runId) {
        body.case_id = input.caseId;
        body.run_id = input.runId;
      }
      return CreatedWireSchema.parse(await client.request("POST", "/appointments", { body })).id;
    },
    async getMyAppointments() {
      return decodeAppointments(await client.request("GET", "/appointments"));
    },
    async cancelAppointment(id) {
      await client.request("POST", `/appointments/${enc(id)}/cancel`);
    },
    async getClinicAppointments(partnerId) {
      return decodeClinicAppointments(await client.request("GET", `/clinic/${enc(partnerId)}/appointments`));
    },
    async decideClinicAppointment(partnerId, id, status, reply) {
      const body: Record<string, unknown> = { status };
      if (reply && reply.trim()) body.reply = reply.trim();
      await client.request("POST", `/clinic/${enc(partnerId)}/appointments/${enc(id)}/decision`, { body });
    },
    async markClinicAppointmentAttendance(partnerId, id, attendance) {
      await client.request("POST", `/clinic/${enc(partnerId)}/appointments/${enc(id)}/attendance`, { body: { attendance } });
    },
    async getClinicSchedule(partnerId) {
      return decodeSchedule(await client.request("GET", `/clinic/${enc(partnerId)}/schedule`));
    },
    async setClinicSchedule(partnerId, rows) {
      await client.request("PUT", `/clinic/${enc(partnerId)}/schedule`, { body: { rows } });
    },
    async getClinicOpenSlots(code) {
      return decodeOpenSlots(await client.request("GET", `/clinic/slots?code=${enc(code)}`));
    },
    async applyToRegisterClinic(input) {
      const body: Record<string, unknown> = { label: input.label, kind: input.kind, city: input.city, phone: input.phone };
      if (input.registrationNo && input.registrationNo.trim()) body.registration_no = input.registrationNo.trim();
      return CreatedWireSchema.parse(await client.request("POST", "/clinic/apply", { body })).id;
    },
    async adminListClinicApplications() {
      return decodeAdminApplications(await client.request("GET", "/admin/applications"));
    },
    async adminDecideClinicApplication(id, input) {
      const body: Record<string, unknown> = { approve: input.approve };
      if (input.approve) {
        if (input.code && input.code.trim()) body.code = input.code.trim().toUpperCase();
        if (input.lat !== undefined && input.lng !== undefined) {
          body.lat = input.lat;
          body.lng = input.lng;
        }
        if (input.phoneVerified) body.phone_verified = true;
      }
      const out = AdminDecidedWireSchema.parse(await client.request("POST", `/admin/applications/${enc(id)}/decision`, { body }));
      return out.partner_id ?? null;
    },
    async adminListPartners() {
      return decodeAdminPartners(await client.request("GET", "/admin/partners"));
    },
    async adminSetPartnerLocation(id, lat, lng) {
      await client.request("PUT", `/admin/partners/${enc(id)}/location`, { body: { lat, lng } });
    },
    async adminSetPartnerPhoneVerified(id, verified) {
      await client.request("PUT", `/admin/partners/${enc(id)}/phone-verified`, { body: { verified } });
    },
    async adminClearPartnerReports(id) {
      await client.request("DELETE", `/admin/partners/${enc(id)}/reports`);
    },
    async getMyClinicApplication() {
      return decodeApplication(await client.request("GET", "/clinic/application"));
    },
    async checkPartnerCode(code) {
      return decodeCodeChecked(await client.request("POST", "/partners/check", { body: { code } }));
    },
    async redeemPartnerCode(code) {
      return decodeCodeRedeemed(await client.request("POST", "/partners/redeem", { body: { code } }));
    },
  };
  return api;
}

const enc = encodeURIComponent;

/** 404 codes that mean "there is no finished analysis (or no such item) yet", not a failure. */
const RESULT_NOT_THERE = ["CASE_NOT_FOUND", "RUN_NOT_FOUND", "TRACE_ITEM_NOT_FOUND", "NOT_FOUND"];

/** An idempotency key: unique per user action, in the form the backend accepts (8-128 safe characters). */
function newIdempotencyKey(action: string): string {
  return `${action}-${crypto.randomUUID()}`;
}

/**
 * Secure upload, in three steps (backend ADR 0007): ask for a short-lived signed URL, send the file straight to
 * private storage (it never passes through the API), then ask the backend to validate it. The backend checks the
 * real file type, size and content hash; the browser-declared type is only a request.
 */
async function uploadDocument(
  client: HttpClient,
  caseId: string,
  name: string,
  blob: Blob,
  kind: "record" | "second-opinion" = "record",
): Promise<DocumentItem> {
  const mime = resolveUploadType(name, blob.type);
  if (!(ALLOWED_UPLOAD_TYPES as readonly string[]).includes(mime)) {
    throw new ApiError(0, "UNSUPPORTED_FILE_TYPE", t("apimsg.fileType"), "req_local");
  }
  if (mime !== blob.type) blob = new Blob([blob], { type: mime });
  if (blob.size === 0 || blob.size > MAX_UPLOAD_BYTES) {
    throw new ApiError(0, "FILE_SIZE_NOT_ALLOWED", t("apimsg.fileSize"), "req_local");
  }
  const slot = UploadUrlWireSchema.parse(
    await client.request(
      "POST",
      kind === "record" ? `/cases/${enc(caseId)}/documents/upload-url` : `/cases/${enc(caseId)}/second-opinion/upload-url`,
      { body: { name, type: kind === "record" ? guessDocumentType(name) : "consult", mime_type: mime, size_bytes: blob.size } },
    ),
  );

  // Same request shape the Supabase Storage client uses for a signed upload (multipart, file under the empty key).
  const form = new FormData();
  form.append("cacheControl", "3600");
  form.append("", blob);
  let put: Response;
  try {
    put = await fetch(slot.upload_url, { method: "PUT", body: form });
  } catch {
    throw new ApiError(0, "UPLOAD_FAILED", t("apimsg.fileSend"), "req_local");
  }
  if (!put.ok) throw new ApiError(put.status, "UPLOAD_FAILED", t("apimsg.fileSend"), "req_local");

  return decodeDocumentItem(
    await client.request("POST", `/cases/${enc(caseId)}/documents/${enc(slot.document_id)}/complete`),
  );
}

export async function fetchHealth(client: HttpClient): Promise<Health> {
  return HealthSchema.parse(await client.request("GET", "/health"));
}

/** The token getter is registered by the auth layer (see features/auth), so this module stays free of it. */
let tokenGetter: (() => Promise<string | null>) | undefined;
export function setAccessTokenGetter(getter: (() => Promise<string | null>) | undefined): void {
  tokenGetter = getter;
}

export function defaultHttpClient(): HttpClient {
  // Defence in depth: a preview or branch deploy must never reach the shared backend.
  if (!mayUseConfiguredServices()) throw new Error("The shared backend is not available from this preview build.");
  return createHttpClient({
    baseUrl: process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000",
    patient: true,
    getAccessToken: () => (tokenGetter ? tokenGetter() : Promise.resolve(null)),
  });
}
