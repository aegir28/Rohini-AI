import {
  friendlyAuthError,
  friendlySignUpError,
  GENERIC_SIGN_IN_ERROR,
  validateCredentials,
  validateSignUp,
  type AuthFailure,
  type CredentialErrors,
  type SignUpErrors,
} from "@/lib/auth/credentials";

/**
 * The two ways in, written against the smallest part of the Supabase client they use. The real client from
 * `supabase()` is passed in by the auth provider (one auth system, one client); tests pass a fake.
 */
export interface PasswordAuthClient {
  auth: {
    signInWithPassword(credentials: { email: string; password: string }): Promise<{ error: AuthFailure | null }>;
    resetPasswordForEmail?(email: string, options: { redirectTo: string }): Promise<{ error: AuthFailure | null }>;
    updateUser?(attributes: { password: string }): Promise<{ error: AuthFailure | null }>;
    signInWithOAuth(options: { provider: "google"; options: { redirectTo: string } }): Promise<unknown>;
    signUp(credentials: {
      email: string;
      password: string;
      options: { emailRedirectTo: string };
    }): Promise<{ data: { session: unknown | null }; error: AuthFailure | null }>;
  };
}

export type PasswordSignInResult =
  | { ok: true }
  | { ok: false; message: string; fields?: CredentialErrors };

export const PASSWORD_RESET_MESSAGE = "If an account exists for this email, we've sent a reset link.";

export async function requestPasswordReset(client: PasswordAuthClient, rawEmail: string, origin: string): Promise<string> {
  try {
    await client.auth.resetPasswordForEmail?.(rawEmail.trim(), { redirectTo: `${origin}/reset-password` });
  } catch {
    // Keep account existence private and give callers the same calm response.
  }
  return PASSWORD_RESET_MESSAGE;
}

export async function updatePassword(client: PasswordAuthClient, password: string): Promise<{ ok: true } | { ok: false; message: string }> {
  try {
    const { error } = (await client.auth.updateUser?.({ password })) ?? { error: { message: "Password update unavailable" } };
    return error ? { ok: false, message: "Link expired — request a new one" } : { ok: true };
  } catch {
    return { ok: false, message: "Link expired — request a new one" };
  }
}

/**
 * Email and password. Nothing is sent when the form is invalid. The password goes to Supabase Auth only: it is not
 * trimmed, stored, logged, or put in the result, and a failure is reduced to a fixed sentence.
 */
export async function signInWithEmailPassword(
  client: PasswordAuthClient,
  rawEmail: string,
  rawPassword: string,
): Promise<PasswordSignInResult> {
  const fields = validateCredentials(rawEmail, rawPassword);
  if (fields.email || fields.password) return { ok: false, message: "Please check the highlighted fields.", fields };
  try {
    const { error } = await client.auth.signInWithPassword({ email: rawEmail.trim(), password: rawPassword });
    if (error) return { ok: false, message: friendlyAuthError(error) };
    return { ok: true };
  } catch {
    return { ok: false, message: GENERIC_SIGN_IN_ERROR };
  }
}

/** Google, exactly as before: the provider's own consent screen, then back to /home. */
export async function startGoogleSignIn(client: PasswordAuthClient, origin: string): Promise<void> {
  await client.auth.signInWithOAuth({ provider: "google", options: { redirectTo: `${origin}/home` } });
}

export type SignUpResult =
  | { ok: true; needsConfirmation: boolean }
  | { ok: false; message: string; fields?: SignUpErrors };

/**
 * Create an account with email and password. The same rules as sign-in apply to the password's handling. Whether an
 * email must be confirmed first is decided by the project's settings: no session comes back until it is.
 */
export async function signUpWithEmailPassword(
  client: PasswordAuthClient,
  rawEmail: string,
  rawPassword: string,
  consented: boolean,
  origin: string,
): Promise<SignUpResult> {
  const fields = validateSignUp(rawEmail, rawPassword, consented);
  if (fields.email || fields.password || fields.consent) {
    return { ok: false, message: "Please check the highlighted fields.", fields };
  }
  try {
    const { data, error } = await client.auth.signUp({
      email: rawEmail.trim(),
      password: rawPassword,
      options: { emailRedirectTo: `${origin}/home` },
    });
    if (error) return { ok: false, message: friendlySignUpError(error) };
    return { ok: true, needsConfirmation: !data.session };
  } catch {
    return { ok: false, message: friendlySignUpError(null) };
  }
}
