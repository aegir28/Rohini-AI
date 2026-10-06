/** Where a signed-in screen sends the visitor, or null when they may stay. */
export type AuthStatus = "loading" | "authed" | "anon";

export function guardRedirect(status: AuthStatus, user: { consentedAt: string | null } | null): "/login" | "/welcome" | null {
  if (status === "anon") return "/login";
  if (status === "authed" && user && !user.consentedAt) return "/welcome";
  return null;
}
