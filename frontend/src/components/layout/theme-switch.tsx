"use client";

import { useEffect, useState } from "react";
import { Monitor, Moon, Sun } from "lucide-react";
import { useAuth } from "@/features/auth/auth-context";
import { useUiLang } from "@/features/family/language";
import { ta } from "@/i18n/app-text";
import { applyTheme, DEFAULT_THEME, readTheme, saveTheme, THEMES, type Theme } from "@/features/settings/theme";
import { cn } from "@/lib/utils";

const ICON = { light: Sun, dark: Moon, system: Monitor } as const;

/** Light / Dark / System. The choice is saved for the signed-in user and applied at once. */
export function ThemeSwitch() {
  const { user } = useAuth();
  const lang = useUiLang();
  const key = user?.email ?? null;
  const [theme, setTheme] = useState<Theme>(DEFAULT_THEME);

  useEffect(() => {
    const t = readTheme(key);
    setTheme(t);
    applyTheme(t);
  }, [key]);

  // "System" follows the device while the page is open.
  useEffect(() => {
    if (theme !== "system") return;
    const mq = window.matchMedia("(prefers-color-scheme: dark)");
    const on = () => applyTheme("system");
    mq.addEventListener("change", on);
    return () => mq.removeEventListener("change", on);
  }, [theme]);

  const choose = (t: Theme) => {
    setTheme(t);
    saveTheme(key, t);
    applyTheme(t);
  };

  return (
    <div role="radiogroup" aria-label={ta("set.theme", {}, lang)} data-testid="theme-switch" className="inline-flex rounded-full border p-0.5">
      {THEMES.map(({ value }) => {
        const Icon = ICON[value];
        const label = ta(`set.${value}`, {}, lang);
        const on = theme === value;
        return (
          <button
            key={value}
            type="button"
            role="radio"
            aria-checked={on}
            aria-label={label}
            title={label}
            onClick={() => choose(value)}
            className={cn(
              "inline-flex size-11 [html[data-target=app]_&]:size-12 items-center justify-center rounded-full text-muted-foreground transition-colors focus-visible:outline-2 focus-visible:outline-ring",
              on ? "bg-primary text-primary-foreground" : "hover:bg-secondary hover:text-foreground",
            )}
          >
            <Icon aria-hidden className="size-4" />
          </button>
        );
      })}
    </div>
  );
}
