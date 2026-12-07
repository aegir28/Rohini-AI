"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { AUTH_MODE, supabase } from "@/features/auth/supabase";
import { setAccessTokenGetter } from "@/lib/api/http";
import { useAuth } from "@/v2/auth/auth";
import "@/v2/styles.css";

/**
 * Operator-only pages (accuracy review, error reports, support requests, clinic applications). They are not linked from
 * anywhere in the patient app: each one also asks the server whether the signed-in person is an administrator.
 * They keep using the long-standing API client, so it is given the same access token the patient app uses.
 */
export default function OpsLayout({ children }: { children: React.ReactNode }) {
  const { status } = useAuth();
  const router = useRouter();
  useEffect(() => {
    if (AUTH_MODE !== "supabase") return;
    setAccessTokenGetter(async () => (await supabase().auth.getSession()).data.session?.access_token ?? null);
    return () => setAccessTokenGetter(undefined);
  }, []);
  useEffect(() => {
    if (status === "anon") router.replace("/welcome");
  }, [status, router]);
  if (status !== "authed") return <main id="main" className="mx-auto max-w-2xl p-6 text-muted-foreground">Loading…</main>;
  return <>{children}</>;
}
