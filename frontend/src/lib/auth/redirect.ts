/** Where a signed-in screen sends the visitor, or null when they may stay. */
export type AuthStatus = "loading" | "authed" | "anon";

export function guardRedirect(status: AuthStatus, _user: { consentedAt: string | null } | null): "/login" | null {
  void _user;
  if (status === "anon") return "/login";
  return null;
}
