"use client";

import { clearHealthDataOnDevice } from "@/lib/app/clear-local-data";
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { defaultHttpClient, setAccessTokenGetter } from "@/lib/api/http";
import { IS_APP } from "@/lib/case-paths";
import { postConsent } from "@/lib/api/http/me";
import { isDefinite, loadMe } from "./load-me";
import { CONSENT_VERSION, PENDING_CONSENT_KEY } from "./consent";
import {
  signInWithEmailPassword,
  resendSignUpCode,
  signUpWithEmailPassword,
  verifySignUpCode,
  type CodeResult,
  type PasswordSignInResult,
  type SignUpResult,
} from "./password-auth";
import { finishAppGoogleSignIn, startAppGoogleSignIn, startGoogleSignIn } from "./google-auth";
import { AUTH_MODE, supabase, type AuthMode } from "./supabase";
import { t } from "@/i18n";

/**
 * Mock authentication. The product will use Google sign-in (OAuth) with no
 * separate Rohini AI password. This mock mirrors that flow: a simulated
 * account chooser, then a required consent step. The fake session lives in
 * localStorage. Nothing here is secure: it is a prototype.
 */

export interface SessionUser {
  email: string;
  displayName: string;
  /** Null until the person has accepted the prototype / consent notice. */
  consentedAt: string | null;
  patientAgeYears: number | null;
  patientAgeMonths: number | null;
  patientAgeGroup: string | null;
  patientSex: string | null;
}

type AuthStatus = "loading" | "authed" | "anon";
/** While "loading": "starting" = the backend is waking up (show the calm message), "failed" = it did not answer in time. */
export type Wakeup = "idle" | "starting" | "failed";

interface AuthContextValue {
  status: AuthStatus;
  user: SessionUser | null;
  /** Sign in with the (simulated) Google account. Pass `consent` when it was just given. */
  signIn: (account: { email: string; displayName: string }, consent?: boolean) => void;
  /** Real Google sign-in (supabase mode): redirects to Google. `consent` = ticked before leaving. */
  signInWithGoogle: (options?: { consent?: boolean }) => Promise<void>;
  /**
   * Email and password (supabase mode only). Resolves with a fixed, safe message on failure; it never throws and
   * never returns the password or the provider's own error text.
   */
  signInWithPassword: (email: string, password: string) => Promise<PasswordSignInResult>;
  /**
   * Create an account with email and password (supabase mode only). `consent` is the ticked prototype notice; it is
   * recorded once the person is signed in. Like sign-in, it never throws and never returns secrets.
   */
  signUpWithPassword: (email: string, password: string, consent: boolean) => Promise<SignUpResult>;
  /** Confirm a new account with the 6-digit code from the email. On success the person is signed in. */
  confirmSignUpCode: (email: string, code: string) => Promise<CodeResult>;
  /** Send another confirmation code. */
  resendSignUpCode: (email: string) => Promise<CodeResult>;
  acceptConsent: () => void;
  signOut: () => void;
  wakeup: Wakeup;
  /** Try loading the profile again after a "failed" wake-up. */
  retry: () => void;
  mode: AuthMode;
}

const SESSION_KEY = "advisorai.session.v2";

const AuthContext = createContext<AuthContextValue | null>(null);

function readSession(): SessionUser | null {
  try {
    const raw = window.localStorage.getItem(SESSION_KEY);
    return raw ? (JSON.parse(raw) as SessionUser) : null;
  } catch {
    return null;
  }
}

function writeSession(user: SessionUser | null) {
  try {
    if (user) window.localStorage.setItem(SESSION_KEY, JSON.stringify(user));
    else window.localStorage.removeItem(SESSION_KEY);
  } catch {
    /* storage unavailable: the session lasts for this page only */
  }
}

export function AuthProvider({ children }: { children: React.ReactNode }) {
  return AUTH_MODE === "supabase" ? <SupabaseAuthProvider>{children}</SupabaseAuthProvider> : <MockAuthProvider>{children}</MockAuthProvider>;
}

function SupabaseAuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<SessionUser | null>(null);
  const [status, setStatus] = useState<AuthStatus>("loading");
  const [wakeup, setWakeup] = useState<Wakeup>("idle");
  const lastSession = useRef<Parameters<typeof refresh>[0]>(null);

  const refresh = useCallback(async (session: { user: { email?: string; user_metadata?: Record<string, unknown> } } | null) => {
    lastSession.current = session;
    if (!session) {
      setUser(null);
      setWakeup("idle");
      setStatus("anon");
      return;
    }
    try {
      const client = defaultHttpClient();
      let me = await loadMe(client, () => setWakeup("starting"));
      setWakeup("idle");
      // Consent ticked on the sign-up screen before the redirect is recorded now, once, with the user's token.
      if (!me.consentedAt && window.sessionStorage.getItem(PENDING_CONSENT_KEY) === "1") {
        me = await postConsent(client, CONSENT_VERSION);
      }
      window.sessionStorage.removeItem(PENDING_CONSENT_KEY);
      const meta = session.user.user_metadata ?? {};
      const fallbackName = typeof meta.full_name === "string" ? meta.full_name : typeof meta.name === "string" ? meta.name : "";
      setUser({ email: session.user.email ?? "", displayName: me.displayName ?? fallbackName, consentedAt: me.consentedAt, patientAgeYears: me.patientAgeYears, patientAgeMonths: me.patientAgeMonths, patientAgeGroup: me.patientAgeGroup, patientSex: me.patientSex });
      setStatus("authed");
    } catch (error) {
      if (isDefinite(error)) {
        // The backend refused the token: treat as signed out rather than half signed in.
        setUser(null);
        setWakeup("idle");
        setStatus("anon");
      } else {
        // Asleep or slow beyond the wait: stay on the calm screen with a "Try again" button (never an endless skeleton).
        setWakeup("failed");
      }
    }
  }, []);

  const retry = useCallback(() => {
    setWakeup("starting");
    void refresh(lastSession.current);
  }, [refresh]);

  useEffect(() => {
    const sb = supabase();
    setAccessTokenGetter(async () => (await sb.auth.getSession()).data.session?.access_token ?? null);
    void sb.auth.getSession().then(({ data }) => refresh(data.session));
    const { data } = sb.auth.onAuthStateChange((_event, session) => {
      if (_event === "SIGNED_OUT") clearHealthDataOnDevice();
      // Never call Supabase from inside this callback (it can deadlock); defer.
      setTimeout(() => void refresh(session), 0);
    });
    return () => {
      data.subscription.unsubscribe();
      setAccessTokenGetter(undefined);
    };
  }, [refresh]);

  const signInWithGoogle = useCallback<AuthContextValue["signInWithGoogle"]>(async (options) => {
    if (options?.consent) window.sessionStorage.setItem(PENDING_CONSENT_KEY, "1");
    if (IS_APP) {
      // Opens Google's page in the phone's browser; the app is opened again with the result (see the effect below).
      const url = await startAppGoogleSignIn(supabase());
      if (url) window.location.assign(url);
      return;
    }
    await startGoogleSignIn(supabase(), window.location.origin);
  }, []);

  // The phone app is opened again by Google's return link (MainActivity passes it to the page as window.__rohiniAuthUrl).
  useEffect(() => {
    if (!IS_APP) return;
    const finish = () => {
      const returned = (window as unknown as { __rohiniAuthUrl?: string }).__rohiniAuthUrl;
      if (!returned) return;
      (window as unknown as { __rohiniAuthUrl?: string }).__rohiniAuthUrl = undefined;
      void finishAppGoogleSignIn(supabase(), returned);
    };
    finish();
    window.addEventListener("rohini-auth", finish);
    return () => window.removeEventListener("rohini-auth", finish);
  }, []);

  const signInWithPassword = useCallback<AuthContextValue["signInWithPassword"]>(
    (email, password) => signInWithEmailPassword(supabase(), email, password),
    [],
  );

  const signUpWithPassword = useCallback<AuthContextValue["signUpWithPassword"]>(async (email, password, consent) => {
    // Set before the call: with confirmation switched off the session arrives immediately.
    if (consent) window.sessionStorage.setItem(PENDING_CONSENT_KEY, "1");
    const result = await signUpWithEmailPassword(supabase(), email, password, consent);
    if (!result.ok) window.sessionStorage.removeItem(PENDING_CONSENT_KEY);
    return result;
  }, []);

  const confirmSignUpCode = useCallback<AuthContextValue["confirmSignUpCode"]>((email, code) => verifySignUpCode(supabase(), email, code), []);
  const resendCode = useCallback<AuthContextValue["resendSignUpCode"]>((email) => resendSignUpCode(supabase(), email), []);

  const acceptConsent = useCallback(() => {
    void postConsent(defaultHttpClient(), CONSENT_VERSION).then((me) => {
      setUser((current) => (current ? { ...current, consentedAt: me.consentedAt } : current));
    });
  }, []);

  const signOut = useCallback(() => {
    void supabase().auth.signOut();
    clearHealthDataOnDevice();
    setUser(null);
    setStatus("anon");
  }, []);

  const signIn = useCallback<AuthContextValue["signIn"]>(() => {
    throw new Error("The account chooser is only available in mock auth mode.");
  }, []);

  const value = useMemo(
    () => ({ status, user, signIn, signInWithGoogle, signInWithPassword, signUpWithPassword, confirmSignUpCode, resendSignUpCode: resendCode, acceptConsent, signOut, wakeup, retry, mode: "supabase" as const }),
    [status, user, signIn, signInWithGoogle, signInWithPassword, signUpWithPassword, confirmSignUpCode, resendCode, acceptConsent, signOut, wakeup, retry],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

function MockAuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<SessionUser | null>(null);
  const [status, setStatus] = useState<AuthStatus>("loading");

  useEffect(() => {
    const existing = readSession();
    setUser(existing);
    setStatus(existing ? "authed" : "anon");
  }, []);

  const signIn = useCallback<AuthContextValue["signIn"]>((account, consent) => {
    const previous = readSession();
    const next: SessionUser = {
      ...account,
      consentedAt: consent ? new Date().toISOString() : (previous?.email === account.email ? previous.consentedAt : null),
      patientAgeYears: previous?.email === account.email ? previous.patientAgeYears : null,
      patientAgeMonths: previous?.email === account.email ? previous.patientAgeMonths : null,
      patientAgeGroup: previous?.email === account.email ? previous.patientAgeGroup : null,
      patientSex: previous?.email === account.email ? previous.patientSex : null,
    };
    writeSession(next);
    setUser(next);
    setStatus("authed");
  }, []);

  const acceptConsent = useCallback(() => {
    setUser((current) => {
      if (!current) return current;
      const next = { ...current, consentedAt: new Date().toISOString() };
      writeSession(next);
      return next;
    });
  }, []);

  const signOut = useCallback(() => {
    writeSession(null);
    clearHealthDataOnDevice();
    setUser(null);
    setStatus("anon");
  }, []);

  const signInWithGoogle = useCallback<AuthContextValue["signInWithGoogle"]>(async () => {
    throw new Error("Real Google sign-in needs NEXT_PUBLIC_AUTH_MODE=supabase.");
  }, []);

  // The mock has no credential store, so it can never accept a password.
  const signInWithPassword = useCallback<AuthContextValue["signInWithPassword"]>(
    async () => ({ ok: false, message: t("auth.previewSignIn") }),
    [],
  );

  const signUpWithPassword = useCallback<AuthContextValue["signUpWithPassword"]>(
    async () => ({ ok: false, message: t("auth.previewSignUp") }),
    [],
  );

  const confirmSignUpCode = useCallback<AuthContextValue["confirmSignUpCode"]>(
    async () => ({ ok: false, message: t("auth.previewConfirm") }),
    [],
  );

  const resendSignUpCode = useCallback<AuthContextValue["resendSignUpCode"]>(
    async () => ({ ok: false, message: t("auth.previewConfirm") }),
    [],
  );

  const value = useMemo(
    () => ({ status, user, signIn, signInWithGoogle, signInWithPassword, signUpWithPassword, confirmSignUpCode, resendSignUpCode, acceptConsent, signOut, wakeup: "idle" as const, retry: () => {}, mode: "mock" as const }),
    [status, user, signIn, signInWithGoogle, signInWithPassword, signUpWithPassword, confirmSignUpCode, resendSignUpCode, acceptConsent, signOut],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside <AuthProvider>");
  return ctx;
}
