// ROHINI AI 2.0 — DESIGN PREVIEW. Prototype-only types. Everything here is fictional and local.

export type Sex = "Female" | "Male" | "Other";
export type Theme = "dark" | "light";
export type SimMode = "normal" | "slow" | "network" | "partial" | "fail";
export type BuyOutcome = "success" | "pending" | "failure";

export interface Profile {
  id: string;
  name: string;
  age: number;
  sex: Sex;
  hue: number; // avatar hue
  owner?: boolean;
}

export type FindingKind = "document" | "patient" | "calculated" | "interpretation";

export interface Finding {
  id: string;
  title: string;
  level: "important" | "notable" | "normal";
  plain: string;
  detail: string;
  kind: FindingKind;
  source: { doc: string; page: number; quote?: string };
}

export interface Lab {
  name: string;
  value: number;
  unit: string;
  ref: string;
  flag: "high" | "low" | "ok";
  history: number[]; // oldest -> newest
  dates: string[];
}

export interface Doc {
  id: string;
  name: string;
  pages: number;
  type: string;
  quality: "clear" | "partly-unclear";
}

export interface Report {
  title: string;
  summary: string[];
  findings: Finding[];
  meaning: string[];
  uncertain: string[];
  changes: { label: string; before: string; after: string; note: string }[];
  questions: string[];
  questionsSecond: string[];
  nextSteps: string[];
  timeline: { date: string; label: string; kind: FindingKind }[];
  labs: Lab[];
  meds: { name: string; note: string }[];
  docs: Doc[];
  contradictions: string[];
  missing: string[];
  areas: string[];
  partialNote?: string;
  generatedAt: number;
}

export interface Attachment {
  id: string;
  name: string;
  size: string;
  kind: "pdf" | "image";
  state: "uploading" | "done" | "error";
  progress: number;
  failedOnce?: boolean;
}

export interface Case {
  id: string;
  profileId: string;
  title: string;
  createdAt: number;
  story: string;
  files: { name: string; size: string; kind: "pdf" | "image" }[];
  status: "processing" | "ready" | "failed";
  report?: Report;
}

export interface Job {
  caseId: string;
  stage: number; // 0..5 (5 = done)
  state: "running" | "stalled" | "partial" | "failed" | "done";
  events: { stage: number; ts: number; label: string }[];
  mode: SimMode;
  lastTick: number;
  warned?: boolean;
}

export interface ChatMsg {
  id: string;
  role: "user" | "rohini";
  text: string;
  ts: number;
  ref?: string; // what the answer refers back to (shown as a chip)
  urgent?: boolean;
}

export interface FollowUp {
  asked: number;
  msgs: ChatMsg[];
  topic?: string;
}

export interface Txn {
  id: string;
  ts: number;
  label: string;
  amount: string;
  credits: number;
  status: "completed" | "pending" | "failed" | "refunded";
}

export interface Notice {
  id: string;
  ts: number;
  title: string;
  body: string;
  read: boolean;
  route?: string;
}

export interface ConsentRecord {
  id: string;
  version: string;
  policy: string;
  ts: number;
  scope: string;
}

export interface AppState {
  signedIn: boolean;
  consent: ConsentRecord[];
  tutorialDone: boolean;
  theme: Theme;
  lang: "English" | "हिन्दी";
  profiles: Profile[];
  activeId: string | null;
  profileChosen: boolean; // chosen in this "session"
  cases: Case[];
  jobs: Record<string, Job>;
  fu: Record<string, FollowUp>;
  credits: number;
  txns: Txn[];
  notices: Notice[];
  sim: SimMode;
  buyOutcome: BuyOutcome;
  prefs: { push: boolean; email: boolean; reminders: boolean; reportReady: boolean };
  draft: { text: string; files: Attachment[] };
  toast: { id: number; text: string } | null;
}
