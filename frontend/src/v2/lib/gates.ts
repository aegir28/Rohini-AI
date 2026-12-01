/**
 * The onboarding gates, in the only order they may happen:
 *   sign in  ->  one-time consent (versioned)  ->  4-screen tutorial (once)  ->  "Who's using Rohini?"  ->  the app.
 * `nextGate` is a pure function so the order can be tested without a browser.
 */
export type Gate = "welcome" | "consent" | "tutorial" | "profiles";
export type GateResult = Gate | "loading" | null;

export interface GateInput {
  auth: "loading" | "authed" | "anon";
  /** null while still being read from the server. */
  consentNeeded: boolean | null;
  tutorialDone: boolean | null;
  /** A profile was picked in this session and still exists. */
  profileChosen: boolean;
  /** The profile list has been read. */
  profilesLoaded: boolean;
}

export function nextGate(s: GateInput): GateResult {
  if (s.auth === "loading") return "loading";
  if (s.auth === "anon") return "welcome";
  if (s.consentNeeded === null) return "loading";
  if (s.consentNeeded) return "consent";
  if (s.tutorialDone === null) return "loading";
  if (!s.tutorialDone) return "tutorial";
  if (!s.profilesLoaded) return "loading";
  if (!s.profileChosen) return "profiles";
  return null;
}

export const GATE_PATH: Record<Gate, string> = { welcome: "/welcome", consent: "/consent", tutorial: "/tutorial", profiles: "/profiles" };
const ORDER: Gate[] = ["welcome", "consent", "tutorial", "profiles"];

/**
 * Where a page that belongs to onboarding step `page` (or to the app, `null`) should send the visitor given the gate they
 * are actually at. Null means: stay. A page never lets someone skip ahead; one that has been completed forwards them.
 */
export function redirectFor(page: Gate | "app", gate: GateResult): string | null {
  if (gate === "loading") return null;
  if (gate === null) return page === "app" || page === "profiles" ? null : "/new";
  if (page === "app") return GATE_PATH[gate];
  if (page === gate) return null;
  // Sign-in screen is the only page open to everyone who is not signed in.
  return GATE_PATH[gate];
}

export const gateIndex = (g: Gate): number => ORDER.indexOf(g);
