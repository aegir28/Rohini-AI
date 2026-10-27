/** The one call Google sign-in needs, kept apart from the e-mail client so the e-mail code never carries a return address. */
export interface GoogleAuthClient {
  auth: { signInWithOAuth(options: { provider: "google"; options: { redirectTo: string } }): Promise<unknown> };
}

/**
 * Google sign-in for the website build only. The phone app hides it (Google blocks sign-in inside an embedded
 * browser) until native Google sign-in exists, and nothing in the app calls this. It is the one place a return
 * address is sent, and it is not used by the e-mail sign-up, confirmation or reset flows.
 */
export async function startGoogleSignIn(client: GoogleAuthClient, origin: string): Promise<void> {
  await client.auth.signInWithOAuth({ provider: "google", options: { redirectTo: `${origin}/home` } });
}
