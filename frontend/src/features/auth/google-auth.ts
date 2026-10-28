/** The calls Google sign-in needs, kept apart from the e-mail client so the e-mail code never carries a return address. */
export interface GoogleAuthClient {
  auth: {
    signInWithOAuth(options: {
      provider: "google";
      options: { redirectTo: string; skipBrowserRedirect?: boolean };
    }): Promise<{ data?: { url?: string | null } | null; error?: unknown }>;
    exchangeCodeForSession(code: string): Promise<{ error?: unknown }>;
  };
}

/** Where Google sign-in returns to in the phone app: a link only this app opens (see AndroidManifest.xml). */
export const APP_AUTH_REDIRECT = "ai.rohini.app://auth/callback";

/** Website: sign in with Google in the same browser tab. */
export async function startGoogleSignIn(client: GoogleAuthClient, origin: string): Promise<void> {
  await client.auth.signInWithOAuth({ provider: "google", options: { redirectTo: `${origin}/home` } });
}

/**
 * Phone app: Google refuses to sign anyone in inside an embedded web view, so the sign-in page opens in the phone's own
 * browser (the app hands any outside address to it), and Google then returns to the app through APP_AUTH_REDIRECT.
 * Returns the address to open, or null when it could not be made.
 */
export async function startAppGoogleSignIn(client: GoogleAuthClient): Promise<string | null> {
  const { data, error } = await client.auth.signInWithOAuth({
    provider: "google",
    options: { redirectTo: APP_AUTH_REDIRECT, skipBrowserRedirect: true },
  });
  return error || !data?.url ? null : data.url;
}

/** Finishes the app sign-in from the address Google sent back. True when a session was made. */
export async function finishAppGoogleSignIn(client: GoogleAuthClient, returned: string): Promise<boolean> {
  let code: string | null = null;
  try {
    code = new URL(returned).searchParams.get("code");
  } catch {
    return false;
  }
  if (!code) return false;
  const { error } = await client.auth.exchangeCodeForSession(code);
  return !error;
}
