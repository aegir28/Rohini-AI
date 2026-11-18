"use client";

import { useCallback, useEffect, useState } from "react";
import { useAuth } from "@/features/auth/auth-context";
import { useIsAdmin } from "@/features/case/hooks";
import { useMyClinics } from "@/features/clinic/hooks";
import { useMyClinicApplication } from "@/features/appointments/hooks";
import { availableModes, MODE_EVENT, needsChoice, pickMode, readStoredMode, writeStoredMode, type Mode } from "./role";

export interface RoleState {
  mode: Mode;
  modes: Mode[];
  setMode: (m: Mode) => void;
  /** A new account that has not yet said how it will use the app. */
  needsChoice: boolean;
  /** True until the facts that decide the role (clinics, application, admin) have all arrived. */
  loading: boolean;
}

/** The signed-in account's roles and current view. Everything role-specific in the app reads this one hook. */
export function useRole(): RoleState {
  const clinics = useMyClinics();
  const application = useMyClinicApplication();
  const admin = useIsAdmin();
  const account = useAuth().user?.email ?? "";
  const [stored, setStored] = useState<Mode | null>(null);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    const read = () => setStored(readStoredMode(account));
    read();
    setReady(true);
    window.addEventListener(MODE_EVENT, read);
    return () => window.removeEventListener(MODE_EVENT, read);
  }, [account]);

  const facts = {
    clinicCount: clinics.data?.length ?? 0,
    hasApplication: application.data != null,
    isAdmin: admin.data === true,
  };
  const modes = availableModes(facts);
  const mode = pickMode(modes, stored, facts);
  const loading = !ready || (clinics.status === "loading" && !clinics.data) || (application.status === "loading" && application.data === undefined);
  const setMode = useCallback((m: Mode) => writeStoredMode(m, account), [account]);
  return { mode, modes, setMode, needsChoice: !loading && needsChoice(modes, stored), loading };
}
