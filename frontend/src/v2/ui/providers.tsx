"use client";

import { LazyMotion, MotionConfig } from "framer-motion";
import { useEffect, type ReactNode } from "react";
import { applyTheme, readTheme } from "@/features/settings/theme";
import { AuthProvider } from "../auth/auth";
import { captureSimFromUrl } from "../lib/sim";
import { AccountProvider } from "../state/account";
import { ToastProvider } from "./kit";

/** The animation engine loads after first paint (domAnimation: animate, exit, whileTap, springs; no drag or layout). */
const loadMotion = () => import("./motion-features").then((r) => r.default);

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
      <LazyMotion features={loadMotion}>
        <AuthProvider>
          <AccountProvider>
            <ToastProvider>{children}</ToastProvider>
          </AccountProvider>
        </AuthProvider>
      </LazyMotion>
    </MotionConfig>
  );
}
