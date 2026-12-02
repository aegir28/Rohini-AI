"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { useAuth } from "../auth/auth";
import { patientApi } from "../lib/api";
import { clearCache } from "../lib/swr";
import { nextGate, type GateResult } from "../lib/gates";
import { KEYS, local, session } from "../lib/storage";
import type { ConsentStatus, CreditsInfo, Profile } from "../lib/schemas";

/**
 * Everything the app knows about the signed-in account: consent, tutorial, profiles, the ACTIVE profile and the credit balance.
 * The active profile is the one chosen on "Who's using Rohini?"; screens pass its id to every case, report and follow-up call.
 */
interface AccountValue {
  gate: GateResult;
  consent: ConsentStatus | null;
  tutorialDone: boolean | null;
  profiles: Profile[];
  active: Profile | null;
  credits: CreditsInfo | null;
  error: string | null;
  acceptConsent: () => Promise<void>;
  completeTutorial: () => Promise<void>;
  choose: (id: string) => void;
  reloadProfiles: () => Promise<Profile[]>;
  reloadCredits: () => Promise<CreditsInfo | null>;
  reloadConsent: () => Promise<void>;
  retry: () => void;
}

const Ctx = createContext<AccountValue | null>(null);

export function AccountProvider({ children }: { children: React.ReactNode }) {
  const { status, user } = useAuth();
  const [consent, setConsent] = useState<ConsentStatus | null>(null);
  const [tutorialDone, setTutorialDone] = useState<boolean | null>(null);
  const [profiles, setProfiles] = useState<Profile[]>([]);
  const [profilesLoaded, setProfilesLoaded] = useState(false);
  const [credits, setCredits] = useState<CreditsInfo | null>(null);
  const [chosenId, setChosenId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);
  const email = user?.email ?? null;
  const activeRef = useRef<string | null>(null);

  // (Re)load the account whenever the person signs in; forget everything when they sign out.
  useEffect(() => {
    if (status !== "authed") {
      clearCache(); // a signed-out (or expired) session must not leave one person's reports in memory for the next
      setConsent(null);
      setTutorialDone(null);
      setProfiles([]);
      setProfilesLoaded(false);
      setCredits(null);
      setChosenId(null);
      activeRef.current = null;
      return;
    }
    let live = true;
    setError(null);
    (async () => {
      try {
        const [c, o, p, cr] = await Promise.all([patientApi.getConsent(), patientApi.getOnboarding(), patientApi.listProfiles(), patientApi.getCredits()]);
        if (!live) return;
        setConsent(c);
        setTutorialDone(!!o.tutorialCompletedAt);
        setProfiles(p);
        setProfilesLoaded(true);
        setCredits(cr);
        const remembered = session.get(KEYS.chosen) === "1" ? local.get(KEYS.activeProfile) : null;
        const id = remembered && p.some((x) => x.id === remembered) ? remembered : null;
        activeRef.current = id;
        setChosenId(id);
      } catch {
        if (live) setError("We couldn't load your account. Check your connection and try again.");
      }
    })();
    return () => {
      live = false;
    };
  }, [status, email, attempt]);

  const reloadProfiles = useCallback(async () => {
    const p = await patientApi.listProfiles();
    setProfiles(p);
    setProfilesLoaded(true);
    if (activeRef.current && !p.some((x) => x.id === activeRef.current)) {
      activeRef.current = null;
      setChosenId(null);
      session.remove(KEYS.chosen);
    }
    return p;
  }, []);
  const reloadCredits = useCallback(async () => {
    try {
      const c = await patientApi.getCredits();
      setCredits(c);
      return c;
    } catch {
      return null;
    }
  }, []);
  const reloadConsent = useCallback(async () => setConsent(await patientApi.getConsent()), []);
  const acceptConsent = useCallback(async () => {
    const cur = consent ?? (await patientApi.getConsent());
    setConsent(await patientApi.acceptConsent(cur.current.version, cur.current.policyVersion));
  }, [consent]);
  const completeTutorial = useCallback(async () => {
    await patientApi.completeTutorial();
    setTutorialDone(true);
  }, []);
  const choose = useCallback((id: string) => {
    activeRef.current = id;
    setChosenId(id);
    local.set(KEYS.activeProfile, id);
    session.set(KEYS.chosen, "1");
  }, []);

  const active = useMemo(() => profiles.find((p) => p.id === chosenId) ?? null, [profiles, chosenId]);
  const gate = nextGate({
    auth: status,
    consentNeeded: status === "authed" ? (consent ? consent.needsConsent : null) : null,
    tutorialDone: status === "authed" ? tutorialDone : null,
    profileChosen: !!active,
    profilesLoaded,
  });

  const value = useMemo<AccountValue>(
    () => ({ gate, consent, tutorialDone, profiles, active, credits, error, acceptConsent, completeTutorial, choose, reloadProfiles, reloadCredits, reloadConsent, retry: () => setAttempt((n) => n + 1) }),
    [gate, consent, tutorialDone, profiles, active, credits, error, acceptConsent, completeTutorial, choose, reloadProfiles, reloadCredits, reloadConsent],
  );
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useAccount(): AccountValue {
  const v = useContext(Ctx);
  if (!v) throw new Error("useAccount must be used inside <AccountProvider>");
  return v;
}

/** The active profile, or throws: only used on screens that sit behind the gates. */
export function useActiveProfile(): Profile {
  const { active } = useAccount();
  if (!active) throw new Error("No active profile");
  return active;
}
