"use client";

import Link from "next/link";
import { useUiLang } from "@/features/family/language";
import { ta } from "@/i18n/app-text";
import { cn } from "@/lib/utils";

/**
 * "Sign in | Create account": one rounded control at the top of both screens. Each half is a link to its own page, so
 * the consent box, the Google rules and the email-code step on Create account all stay exactly as they are.
 */
export function AuthTabs({ current }: { current: "login" | "signup" }) {
  const lang = useUiLang();
  const tab = (href: string, id: "login" | "signup", label: string) => (
    <Link
      href={href}
      replace
      aria-current={current === id ? "page" : undefined}
      data-state={current === id ? "selected" : "idle"}
      className={cn(
        "flex min-h-12 flex-1 items-center justify-center rounded-full px-3 text-center text-base font-bold transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring",
        current === id ? "bg-primary text-primary-foreground" : "text-foreground hover:bg-card-raised",
      )}
    >
      {label}
    </Link>
  );
  return (
    <nav aria-label={ta("auth.tabs", {}, lang)} data-testid="auth-tabs" className="flex w-full gap-1 rounded-full border border-border-strong bg-card p-1">
      {tab("/login", "login", ta("auth.signInTab", {}, lang))}
      {tab("/signup", "signup", ta("auth.createTab", {}, lang))}
    </nav>
  );
}
