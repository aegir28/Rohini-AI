"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { startAppGoogleSignIn, startGoogleSignIn, finishAppGoogleSignIn } from "@/features/auth/google-auth";
import type { AuthMode } from "@/features/auth/supabase";
import { effectiveAuthMode } from "@/lib/environment";
import { clearHealthDataOnDevice } from "@/lib/app/clear-local-data";
import { IS_APP } from "@/lib/case-paths";
import { setTokenGetter } from "../lib/http";
import { KEYS, local } from "../lib/storage";

/**
 * Sign-in is Google only. In mock mode (the default, and always in a non-production build) a simulated Google account
 * chooser stands in; in supabase mode the real Google flow runs through Supabase Auth. There is no email/password,
 * sign-up, code or reset flow anywhere.
 */
export interface SessionUser {
  email: string;
  name: string;
}
type Status = "loading" | "authed" | "anon";

interface AuthValue {
  status: Status;
  user: SessionUser | null;
  mode: AuthMode;
  /** supabase mode: leaves for Google. */
  signInWithGoogle: () => Promise<void>;
  /** mock mode: completes the simulated chooser. */
  mockSignIn: (account: SessionUser) => void;
  signOut: () => void;
}

const Ctx = createContext<AuthValue | null>(null);

const AUTH_MODE: AuthMode = effectiveAuthMode();
/**
 * The Supabase client (about 50 KB gzipped) is only needed when real sign-in is on, so it is loaded on demand: the default
 * (mock) build never downloads it, and a real build fetches it in parallel with the page instead of inside the first bundle.
 */
const loadSupabase = () => import("@/features/auth/supabase").then((m) => m.supabase());

export function AuthProvider({ children }: { children: React.ReactNode }) {
  return AUTH_MODE === "supabase" ? <SupabaseAuth>{children}</SupabaseAuth> : <MockAuth>{children}</MockAuth>;
}

function MockAuth({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<SessionUser | null>(null);
  const [status, setStatus] = useState<Status>("loading");
  useEffect(() => {
    try {
      const raw = local.get(KEYS.mockSession);
      const u = raw ? (JSON.parse(raw) as SessionUser) : null;
      setUser(u);
      setStatus(u ? "authed" : "anon");
    } catch {
      setStatus("anon");
    }
  }, []);
  const mockSignIn = useCallback((account: SessionUser) => {
    local.set(KEYS.mockSession, JSON.stringify(account));
    setUser(account);
    setStatus("authed");
  }, []);
  const signOut = useCallback(() => {
    clearHealthDataOnDevice();
    setUser(null);
    setStatus("anon");
  }, []);
  const signInWithGoogle = useCallback(async () => {
    throw new Error("Real Google sign-in needs NEXT_PUBLIC_AUTH_MODE=supabase.");
  }, []);
  const value = useMemo<AuthValue>(() => ({ status, user, mode: "mock", signInWithGoogle, mockSignIn, signOut }), [status, user, signInWithGoogle, mockSignIn, signOut]);
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

function SupabaseAuth({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<SessionUser | null>(null);
  const [status, setStatus] = useState<Status>("loading");

  useEffect(() => {
    let off = false;
    let unsubscribe: (() => void) | undefined;
    const apply = (session: { user: { email?: string; user_metadata?: Record<string, unknown> } } | null) => {
      if (!session) {
        setUser(null);
        setStatus("anon");
        return;
      }
      const meta = session.user.user_metadata ?? {};
      const name = typeof meta.full_name === "string" ? meta.full_name : typeof meta.name === "string" ? meta.name : "";
      setUser({ email: session.user.email ?? "", name });
      setStatus("authed");
    };
    void loadSupabase().then((sb) => {
      if (off) return;
      setTokenGetter(async () => (await sb.auth.getSession()).data.session?.access_token ?? null);
      void sb.auth.getSession().then(({ data }) => apply(data.session));
      const { data } = sb.auth.onAuthStateChange((event, session) => {
        if (event === "SIGNED_OUT") clearHealthDataOnDevice();
        // Never call Supabase from inside this callback (it can deadlock); defer.
        setTimeout(() => apply(session), 0);
      });
      unsubscribe = () => data.subscription.unsubscribe();
    }, () => {
      if (!off) apply(null); // misconfigured build: show the signed-out screen rather than an endless spinner
    });
    return () => {
      off = true;
      unsubscribe?.();
      setTokenGetter(undefined);
    };
  }, []);

  // The phone app is opened again by Google's return link (the Android shell hands it to the page).
  useEffect(() => {
    if (!IS_APP) return;
    const finish = () => {
      const w = window as unknown as { __rohiniAuthUrl?: string };
      const returned = w.__rohiniAuthUrl;
      if (!returned) return;
      w.__rohiniAuthUrl = undefined;
      void loadSupabase().then((sb) => finishAppGoogleSignIn(sb, returned));
    };
    finish();
    window.addEventListener("rohini-auth", finish);
    return () => window.removeEventListener("rohini-auth", finish);
  }, []);

  const signInWithGoogle = useCallback(async () => {
    if (IS_APP) {
      const url = await startAppGoogleSignIn(await loadSupabase());
      if (url) window.location.assign(url);
      return;
    }
    await startGoogleSignIn(await loadSupabase(), window.location.origin);
  }, []);
  const signOut = useCallback(() => {
    void loadSupabase().then((sb) => sb.auth.signOut());
    clearHealthDataOnDevice();
    setUser(null);
    setStatus("anon");
  }, []);
  const mockSignIn = useCallback(() => {
    throw new Error("The simulated account chooser is only available in mock mode.");
  }, []);
  const value = useMemo<AuthValue>(() => ({ status, user, mode: "supabase", signInWithGoogle, mockSignIn, signOut }), [status, user, signInWithGoogle, mockSignIn, signOut]);
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useAuth(): AuthValue {
  const v = useContext(Ctx);
  if (!v) throw new Error("useAuth must be used inside <AuthProvider>");
  return v;
}
