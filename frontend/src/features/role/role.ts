/**
 * Who is using the app, and which view they are in. One login can hold more than one role, as on every two-sided app:
 *   patient  - everyone. Cases, the Health Book, family, nearby care, appointments they asked for.
 *   partner  - an account that belongs to a clinic, hospital, lab or doctor, or has applied to. The clinic's own screens.
 *   admin    - the owner of Rohini AI. Approves clinics and watches the service. Decided by the server, never by the app.
 * The view is chosen by who the account is; a person with several roles can switch, and the app remembers the last one.
 */
export type Mode = "patient" | "partner" | "admin";

const KEY = "rohini.mode.v1";
export const MODE_EVENT = "rohini-mode";

/** The choice is remembered per account, so two people sharing one phone never inherit each other's view. */
const keyFor = (account: string): string => `${KEY}:${account.trim().toLowerCase()}`;

export function readStoredMode(account: string): Mode | null {
  try {
    const v = window.localStorage.getItem(keyFor(account));
    return v === "patient" || v === "partner" || v === "admin" ? v : null;
  } catch {
    return null;
  }
}

export function writeStoredMode(mode: Mode, account: string): void {
  try {
    window.localStorage.setItem(keyFor(account), mode);
  } catch {
    /* storage blocked: the view just is not remembered */
  }
  window.dispatchEvent(new Event(MODE_EVENT));
}

export interface RoleFacts {
  clinicCount: number;
  hasApplication: boolean;
  isAdmin: boolean;
}

/** The views this account can be in. Everyone is a patient; the others come from the account itself. */
export function availableModes(f: RoleFacts): Mode[] {
  const modes: Mode[] = ["patient"];
  if (f.clinicCount > 0 || f.hasApplication) modes.push("partner");
  if (f.isAdmin) modes.push("admin");
  return modes;
}

/**
 * The view to show. The last one the person used wins when it is still available. Someone who said they are a clinic
 * or doctor stays in the clinic view even before their application exists, because that view is where they register.
 * Otherwise a clinic member lands in their clinic, and everyone else is a patient.
 */
export function pickMode(available: Mode[], stored: Mode | null, f: RoleFacts): Mode {
  if (stored === "partner") return "partner";
  if (stored && available.includes(stored)) return stored;
  if (f.clinicCount > 0) return "partner";
  return "patient";
}

/** Whether this person still has to say how they will use the app (a new account that is nobody's partner or admin). */
export function needsChoice(available: Mode[], stored: Mode | null): boolean {
  return stored === null && available.length === 1;
}

/** Where each view starts. */
export const HOME: Record<Mode, string> = { patient: "/home", partner: "/clinic", admin: "/admin/partners" };
