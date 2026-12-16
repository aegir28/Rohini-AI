import { PatientApiError, type PatientApi, type PickedFile } from "./api";
import { ANALYSIS_FAILED_FALLBACK, MAX_PROFILES, MOCK_ACCOUNT, QUESTION_LIMIT, STAGE_CODES } from "./constants";
import { makeMockReport, mockAnswer, mockDeclined, mockUrgentReply, SEED_TITLE_BY_VARIANT, type MockReportBody } from "./mock-content";
import { screenUrgent, urgentReply } from "./urgent";
import { hueFor } from "./hue";
import { readSim, type Sim } from "./sim";
import { CONSENT_SCOPE_LABEL, type ConsentStatus, type FollowUpMessage, type Profile, type ProgressEvent, type ReportStatus } from "./schemas";

/**
 * The in-browser demo backend (NEXT_PUBLIC_API_MODE=mock, the default; always used by non-production builds). It keeps its
 * state in localStorage and behaves like the server: it counts credits and follow-up questions itself, refuses a sixth
 * profile, stores progress EVENTS (so a reload resumes), and only ever returns the patient-safe shapes.
 * Everything in it is synthetic. To see the unhappy paths add `?sim=slow|network|partial|fail` before pressing Send.
 */
export const CONSENT_VERSION = "C-2026.12";
export const POLICY_VERSION = "2026-12";
const KEY = "rhmock.v2";

interface MockCase {
  id: string;
  profileId: string;
  title: string;
  story: string;
  files: { name: string; size: number; kind: "pdf" | "image" }[];
  createdAt: string;
  startedAt: number;
  status: ReportStatus;
  sim: Sim;
  events: ProgressEvent[];
  notice: "partial" | null;
  reconnected: boolean;
  refunded: boolean;
  report: (MockReportBody & { generatedAt: string }) | null;
}
interface Thread { asked: number; topic?: string; messages: FollowUpMessage[] }
interface Store {
  consent: ConsentStatus["history"];
  tutorialCompletedAt: string | null;
  profiles: Profile[];
  credits: number;
  ledger: { delta: number; reason: string; createdAt: string }[];
  cases: MockCase[];
  threads: Record<string, Thread>;
  uploads: Record<string, { profileId: string; name: string; size: number; kind: "pdf" | "image" }>;
  idem: Record<string, string>;
}

const iso = (ms = Date.now()) => new Date(ms).toISOString();
const rid = (p: string) => `${p}-${Math.random().toString(36).slice(2, 9)}`;
const INTERVAL: Record<Sim, number> = { normal: 2000, slow: 6500, network: 2000, partial: 2000, fail: 2000 };

function seed(): Store {
  const owner: Profile = { id: "p-owner", name: MOCK_ACCOUNT.name, age: 42, sex: "Female", owner: true, hue: hueFor("p-owner") };
  const ago = (d: number) => Date.now() - d * 86_400_000;
  const mk = (id: string, v: "cardio" | "thyroid", days: number, story: string, files: number): MockCase => {
    const body = makeMockReport(story, files, false);
    const evs: ProgressEvent[] = STAGE_CODES.map((s, i) => ({ seq: i + 1, stage: s, at: iso(ago(days) + i * 2000) }));
    return {
      id, profileId: owner.id, title: SEED_TITLE_BY_VARIANT[v], story, files: Array.from({ length: files }, (_, i) => ({ name: `sample-${i + 1}.pdf`, size: 300_000, kind: "pdf" as const })),
      createdAt: iso(ago(days)), startedAt: ago(days), status: "ready", sim: "normal", events: evs, notice: null, reconnected: true, refunded: false, report: { ...body, title: SEED_TITLE_BY_VARIANT[v], generatedAt: iso(ago(days) + 12_000) },
    };
  };
  const c1 = mk("c-demo-1", "cardio", 3, "For about six weeks I get a tight feeling in my chest when I climb stairs. It settles if I rest for a few minutes.", 3);
  const c2 = mk("c-demo-2", "thyroid", 40, "Feeling tired for months. I want to understand my new thyroid numbers.", 1);
  const msg = (role: "user" | "assistant", text: string, d: number): FollowUpMessage => ({ id: rid("m"), role, text, urgent: false, createdAt: iso(ago(d)), ref: null });
  return {
    consent: [],
    tutorialCompletedAt: null,
    profiles: [owner],
    credits: 1,
    ledger: [{ delta: 1, reason: "signup", createdAt: iso(ago(45)) }],
    cases: [c1, c2],
    threads: {
      "c-demo-2": { asked: 2, topic: "report", messages: [msg("user", "Is my TSH normal?", 40), msg("assistant", "Your TSH of 3.2 mIU/L is inside the usual range (0.4 to 4.0) and has been stable across your last four tests. A TSH in the usual range makes the thyroid a less likely explanation, but it cannot rule out other causes. Please ask your doctor.", 40), msg("user", "What else could cause tiredness?", 40), msg("assistant", "Common contributors include low haemoglobin or iron, poor sleep, low vitamin D or B12, and stress. Your records only include thyroid markers, so I cannot narrow it down.", 40)] },
    },
    uploads: {},
    idem: {},
  };
}

let mem: Store | null = null;
function store(): Store {
  if (mem) return mem;
  try {
    const raw = typeof window !== "undefined" ? window.localStorage.getItem(KEY) : null;
    if (raw) mem = { ...seed(), ...(JSON.parse(raw) as Partial<Store>) };
  } catch {
    mem = null;
  }
  return (mem ??= seed());
}
function save() {
  try {
    if (typeof window !== "undefined") window.localStorage.setItem(KEY, JSON.stringify(store()));
  } catch {
    /* storage unavailable: the demo keeps working in memory for this page */
  }
}
/** Test and demo helper: forget everything. */
export function resetMockPatientData(): void {
  mem = null;
  try {
    window.localStorage.removeItem(KEY);
  } catch {
    /* ignore */
  }
}

function consentView(): ConsentStatus {
  const last = store().consent[0];
  return {
    current: { version: CONSENT_VERSION, policyVersion: POLICY_VERSION },
    accepted: last ? { version: last.version, acceptedAt: last.acceptedAt } : null,
    needsConsent: last?.version !== CONSENT_VERSION,
    history: store().consent.map((c) => ({ ...c })),
  };
}

/** The server checks the active profile (`X-Profile-Id`) before anything else: missing -> 400, not the caller's -> 403. */
function assertProfile(profileId: string): void {
  if (!profileId) throw new PatientApiError(400, "PROFILE_REQUIRED", "Choose which profile you are using and try again.");
  if (!store().profiles.some((p) => p.id === profileId)) throw new PatientApiError(403, "PROFILE_NOT_ALLOWED", "That profile cannot be used.");
}

function mustCase(profileId: string, caseId: string): MockCase {
  assertProfile(profileId);
  const c = store().cases.find((x) => x.id === caseId && x.profileId === profileId);
  if (!c) throw new PatientApiError(404, "NOT_FOUND", "We couldn't find that.");
  return c;
}

/** The server's job: it moves on by the clock and stores each event once, so a reload or a second device sees the same feed. */
function advance(c: MockCase, manual?: boolean) {
  if (c.status !== "processing") return;
  if (c.sim === "network" && !c.reconnected && c.events.length >= 2) {
    if (!manual) throw new PatientApiError(0, "NETWORK_ERROR", "We couldn't reach Rohini. Check your connection.");
    c.reconnected = true;
  }
  const step = INTERVAL[c.sim];
  const target = Math.min(STAGE_CODES.length - 1, Math.floor((Date.now() - c.startedAt) / step));
  for (let k = c.events.length; k <= target; k++) {
    if (c.sim === "fail" && k === 3) {
      c.status = "failed";
      if (!c.refunded) {
        c.refunded = true;
        store().credits += 1;
        store().ledger.unshift({ delta: 1, reason: "refund", createdAt: iso() });
      }
      save();
      return;
    }
    c.events.push({ seq: k + 1, stage: STAGE_CODES[k], at: iso(c.startedAt + k * step) });
    if (c.sim === "partial" && k === 2) c.notice = "partial";
  }
  if (c.events.length === STAGE_CODES.length) {
    c.report = { ...makeMockReport(c.story, c.files.length, c.notice === "partial"), generatedAt: iso() };
    c.title = c.report.title;
    c.status = c.notice === "partial" ? "partial" : "ready";
    store().threads[c.id] ??= { asked: 0, messages: [] };
  }
  save();
}

export function createMockPatientApi(opts: { fast?: boolean } = {}): PatientApi {
  const wait = (ms: number) => (opts.fast ? Promise.resolve() : new Promise<void>((r) => setTimeout(r, ms)));
  const failedOnce = new Set<string>();

  return {
    async getConsent() {
      await wait(80);
      return consentView();
    },
    async acceptConsent(version, policyVersion) {
      await wait(150);
      if (version !== CONSENT_VERSION || policyVersion !== POLICY_VERSION) throw new PatientApiError(409, "CONSENT_VERSION_MISMATCH", "The agreement was updated. Please read it again.");
      const at = iso();
      store().consent = [{ id: rid("cr"), version: CONSENT_VERSION, policyVersion: POLICY_VERSION, scope: CONSENT_SCOPE_LABEL, acceptedAt: at }, ...store().consent];
      save();
      return consentView();
    },
    async getOnboarding() {
      await wait(60);
      return { tutorialCompletedAt: store().tutorialCompletedAt };
    },
    async completeTutorial() {
      await wait(60);
      store().tutorialCompletedAt ??= iso();
      save();
      return { tutorialCompletedAt: store().tutorialCompletedAt };
    },

    async listProfiles() {
      await wait(80);
      return store().profiles.map((p) => ({ ...p }));
    },
    async createProfile(input) {
      await wait(150);
      const s = store();
      if (s.profiles.length >= MAX_PROFILES) throw new PatientApiError(409, "PERSON_LIMIT_REACHED", "An account holds five profiles in total.");
      const id = rid("p");
      const p: Profile = { id, name: input.name.trim(), age: input.age, sex: input.sex, owner: false, hue: hueFor(id) };
      s.profiles.push(p);
      save();
      return { ...p };
    },
    async updateProfile(id, patch) {
      await wait(120);
      const p = store().profiles.find((x) => x.id === id);
      if (!p) throw new PatientApiError(404, "NOT_FOUND", "We couldn't find that.");
      if (patch.name !== undefined) p.name = patch.name.trim();
      if (patch.age !== undefined) p.age = patch.age;
      if (patch.sex) p.sex = patch.sex;
      save();
      return { ...p };
    },
    async deleteProfile(id) {
      await wait(150);
      const s = store();
      const p = s.profiles.find((x) => x.id === id);
      if (!p) throw new PatientApiError(404, "NOT_FOUND", "We couldn't find that.");
      if (p.owner) throw new PatientApiError(403, "OWNER_PROFILE_PROTECTED", "Your own profile can't be deleted here.");
      const gone = new Set(s.cases.filter((c) => c.profileId === id).map((c) => c.id));
      s.profiles = s.profiles.filter((x) => x.id !== id);
      s.cases = s.cases.filter((c) => c.profileId !== id);
      gone.forEach((cid) => delete s.threads[cid]);
      save();
    },

    async getCredits() {
      await wait(80);
      const s = store();
      return {
        balance: s.credits,
        // Payments stay off until the server enables them.
        canBuy: false,
        packs: [
          { id: "single", credits: 1, label: "Single", priceRupees: 99 },
          { id: "family", credits: 3, label: "Family", priceRupees: 499 },
          { id: "care", credits: 10, label: "Care", priceRupees: 1399 },
        ],
        recent: s.ledger.slice(0, 20),
      };
    },

    async uploadFile(profileId, file: PickedFile, onProgress) {
      const s = store();
      assertProfile(profileId);
      const ticks = [12, 30, 55, 80, 100];
      for (const t of ticks) {
        await wait(170);
        if (file.failsOnce && !failedOnce.has(file.name) && t >= 55) {
          failedOnce.add(file.name);
          throw new PatientApiError(0, "UPLOAD_FAILED", "That file didn't upload. Please try again.");
        }
        onProgress(t);
      }
      const id = rid("u");
      const kind = file.type === "application/pdf" || /\.pdf$/i.test(file.name) ? "pdf" : "image";
      s.uploads[id] = { profileId, name: file.name, size: file.size, kind };
      save();
      return { id, name: file.name, sizeBytes: file.size, kind };
    },
    async discardUpload(profileId, uploadId) {
      const s = store();
      if (s.uploads[uploadId]?.profileId === profileId) delete s.uploads[uploadId];
      save();
    },
    async submitCase({ profileId, story, uploadIds, idempotencyKey }) {
      await wait(250);
      const s = store();
      const seen = s.idem[idempotencyKey];
      if (seen) return { caseId: seen };
      assertProfile(profileId);
      const files = uploadIds.map((id) => s.uploads[id]).filter((u) => u && u.profileId === profileId);
      // The server's rule: an emergency in the story stops the case, whatever else is true (credits, agreement, pause).
      const urgent = story.trim() ? screenUrgent(story) : null;
      if (urgent?.firm) throw new PatientApiError(422, "URGENT_HELP_NEEDED", urgentReply(urgent.category));
      if (!story.trim() && files.length === 0) throw new PatientApiError(422, "EMPTY_CASE", "Tell us what's happening, or attach a document.");
      if (s.credits < 1) throw new PatientApiError(402, "INSUFFICIENT_CREDITS", "You are out of reports.");
      s.credits -= 1;
      s.ledger.unshift({ delta: -1, reason: "analysis", createdAt: iso() });
      const id = rid("c");
      const first = story.trim().split(/[.!?\n]/)[0].slice(0, 60) || "Your records";
      const sim = readSim();
      const c: MockCase = {
        id, profileId, title: first, story: story.trim(), files: files.map((f) => ({ name: f.name, size: f.size, kind: f.kind })), createdAt: iso(), startedAt: Date.now(),
        status: "processing", sim, events: [{ seq: 1, stage: "received", at: iso() }], notice: null, reconnected: false, refunded: false, report: null,
      };
      s.cases.unshift(c);
      uploadIds.forEach((u) => delete s.uploads[u]);
      s.idem[idempotencyKey] = id;
      save();
      return { caseId: id };
    },
    async retryCase(profileId, caseId) {
      await wait(200);
      const c = mustCase(profileId, caseId);
      if (c.status !== "failed") return;
      const s = store();
      if (s.credits < 1) throw new PatientApiError(402, "INSUFFICIENT_CREDITS", "You are out of reports.");
      s.credits -= 1;
      s.ledger.unshift({ delta: -1, reason: "analysis", createdAt: iso() });
      Object.assign(c, { status: "processing", sim: "normal", startedAt: Date.now(), events: [{ seq: 1, stage: "received", at: iso() }], notice: null, reconnected: true, refunded: false });
      save();
    },

    async listReports(profileId) {
      await wait(100);
      assertProfile(profileId);
      return store()
        .cases.filter((c) => c.profileId === profileId)
        .map((c) => {
          advanceSafe(c);
          const th = store().threads[c.id];
          return { caseId: c.id, profileId: c.profileId, title: c.title, status: c.status, createdAt: c.createdAt, fileCount: c.files.length, questionsLeft: c.report ? QUESTION_LIMIT - (th?.asked ?? 0) : null };
        });
    },
    async getProgress(profileId, caseId, o) {
      await wait(60);
      const c = mustCase(profileId, caseId);
      advance(c, o?.manual);
      const state = c.status === "processing" ? "running" : c.status === "failed" ? "failed" : c.notice === "partial" ? "partial" : "complete";
      return { caseId: c.id, state, events: c.events.map((e) => ({ ...e })), notice: c.notice, percent: null, failureMessage: state === "failed" ? ANALYSIS_FAILED_FALLBACK : null };
    },
    async getReport(profileId, caseId) {
      await wait(100);
      const c = mustCase(profileId, caseId);
      advanceSafe(c);
      if (!c.report) throw new PatientApiError(409, "NOT_READY", "This report isn't ready yet.");
      const th = store().threads[c.id];
      const r = c.report;
      return { caseId: c.id, profileId: c.profileId, title: r.title, generatedAt: r.generatedAt, summary: r.summary.map((l) => (typeof l === "string" ? { text: l, flag: null, source: null } : { text: l.text, flag: null, source: l.source })), questionsCurrentDoctor: r.questionsCurrentDoctor, questionsSecondOpinion: r.questionsSecondOpinion, partialNote: r.partialNote, partial: !!r.partialNote, urgency: null, questionsLeft: QUESTION_LIMIT - (th?.asked ?? 0), questionLimit: QUESTION_LIMIT };
    },
    async getFollowUp(profileId, caseId) {
      await wait(80);
      const c = mustCase(profileId, caseId);
      const th = store().threads[c.id] ?? { asked: 0, messages: [] };
      return { messages: th.messages.map((m) => ({ ...m })), remaining: Math.max(0, QUESTION_LIMIT - th.asked), limit: QUESTION_LIMIT };
    },
    async askFollowUp(profileId, caseId, text) {
      await wait(450);
      const c = mustCase(profileId, caseId);
      if (!c.report) throw new PatientApiError(409, "NOT_READY", "This report isn't ready yet.");
      const th = (store().threads[c.id] ??= { asked: 0, messages: [] });
      const now = iso();
      const left = () => Math.max(0, QUESTION_LIMIT - th.asked);
      const reply = (t: string, urgent: boolean, ref: string | null = null): FollowUpMessage => ({ id: rid("m"), role: "assistant", text: t, urgent, createdAt: iso(), ref });
      const q: FollowUpMessage = { id: rid("m"), role: "user", text: text.trim(), urgent: false, createdAt: now, ref: null };
      const finish = (added: FollowUpMessage[]) => {
        th.messages.push(...added);
        save();
        return { added, remaining: left(), limit: QUESTION_LIMIT };
      };
      // Same order as the server: an emergency is answered FIRST, whatever else is true (even with no questions left),
      // and it is never counted. Thoughts of self-harm get the urgent text and the helpline, nothing else.
      const urgent = mockUrgentReply(text);
      const first = urgent ? [q, reply(urgent.text, true)] : [q];
      if (urgent?.selfHarm) return finish(first);
      const declined = mockDeclined(text);
      if (declined) return finish([...first, reply(declined, false)]);
      if (th.asked >= QUESTION_LIMIT) {
        const limitMsg = reply("You have used all the questions for this report.", false);
        if (urgent) return finish([...first, limitMsg]);
        return { added: [limitMsg], remaining: 0, limit: QUESTION_LIMIT };
      }
      // The question is counted on the server before the answer is produced, so it can't be undone from the screen.
      th.asked += 1;
      const ans = mockAnswer(text, th.topic);
      th.topic = ans.topic;
      return finish([...first, reply(ans.text, !!ans.urgent, ans.ref ?? null)]);
    },

    async exportMyData() {
      await wait(300);
      const s = store();
      return {
        profiles: s.profiles.length, reports: s.cases.length, generatedAt: iso(),
        data: { profiles: s.profiles.map((p) => ({ name: p.name, age: p.age, sex: p.sex })), reports: s.cases.map((c) => ({ profile: s.profiles.find((p) => p.id === c.profileId)?.name, title: c.title, createdAt: c.createdAt, report: c.report })), consent: s.consent },
      };
    },
    async deleteMyAccount() {
      await wait(300);
      resetMockPatientData();
    },
  };

  function advanceSafe(c: MockCase) {
    try {
      advance(c);
    } catch {
      /* listing never fails because of a simulated outage */
    }
  }
}
