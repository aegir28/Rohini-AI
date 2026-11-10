/**
 * Light / Dark / System, saved per signed-in user on this device. `active` mirrors the signed-in user's choice so the
 * page can be painted in the right theme before the app loads (see the inline script in app/layout.tsx).
 */
export type Theme = "light" | "dark" | "system";
export const THEMES: { value: Theme; label: string }[] = [
  { value: "light", label: "Light" },
  { value: "dark", label: "Dark" },
  { value: "system", label: "System" },
];

/** Dark first: a person who has not chosen sees the dark theme. */
export const DEFAULT_THEME: Theme = "dark";
export const ACTIVE_KEY = "sevoai.theme.active";
const userKey = (user: string) => `sevoai.theme.user.${user.toLowerCase()}`;

export const isTheme = (v: unknown): v is Theme => v === "light" || v === "dark" || v === "system";

export function readTheme(user?: string | null): Theme {
  try {
    const stored = user ? window.localStorage.getItem(userKey(user)) : window.localStorage.getItem(ACTIVE_KEY);
    return isTheme(stored) ? stored : DEFAULT_THEME;
  } catch {
    return DEFAULT_THEME;
  }
}

export function saveTheme(user: string | null | undefined, theme: Theme) {
  try {
    if (user) window.localStorage.setItem(userKey(user), theme);
    window.localStorage.setItem(ACTIVE_KEY, theme);
  } catch {
    /* a preference only: it lasts for this page */
  }
}

/** Whether the page should be dark for this choice and this system setting. */
export const isDark = (theme: Theme, systemDark: boolean): boolean => (theme === "system" ? systemDark : theme === "dark");

export function applyTheme(theme: Theme) {
  const systemDark = window.matchMedia?.("(prefers-color-scheme: dark)").matches ?? false;
  const dark = isDark(theme, systemDark);
  const root = document.documentElement;
  root.classList.toggle("dark", dark);
  root.style.colorScheme = dark ? "dark" : "light";
  document.querySelector('meta[name="theme-color"]')?.setAttribute("content", dark ? "#0b1a19" : "#f6f8f7");
}

/** Runs before first paint. Kept as a string so the layout can inline it. */
export const NO_FLASH_SCRIPT = `(function(){try{var t=localStorage.getItem("${ACTIVE_KEY}");var d=t==="dark"||!t||(t==="system"&&window.matchMedia("(prefers-color-scheme: dark)").matches);if(d){document.documentElement.classList.add("dark");document.documentElement.style.colorScheme="dark"}}catch(e){}})();`;
