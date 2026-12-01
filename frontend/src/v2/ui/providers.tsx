"use client";

import { MotionConfig } from "framer-motion";
import { useEffect, type ReactNode } from "react";
import { applyTheme, readTheme } from "@/features/settings/theme";
import { AuthProvider } from "../auth/auth";
import { captureSimFromUrl } from "../lib/sim";
import { AccountProvider } from "../state/account";
import { ToastProvider } from "./kit";

/** Everything the screens share: motion (reduced motion respected), the theme, sign-in, the account and toasts. */
export function Providers({ children }: { children: ReactNode }) {
  useEffect(() => {
    captureSimFromUrl();
    applyTheme(readTheme());
    const mq = window.matchMedia?.("(prefers-color-scheme: dark)");
    const onChange = () => readTheme() === "system" && applyTheme("system");
    mq?.addEventListener?.("change", onChange);
    return () => mq?.removeEventListener?.("change", onChange);
  }, []);
  return (
    <MotionConfig reducedMotion="user">
      <AuthProvider>
        <AccountProvider>
          <ToastProvider>{children}</ToastProvider>
        </AccountProvider>
      </AuthProvider>
    </MotionConfig>
  );
}
