import {
  CODE_LENGTH,
  CODE_PROBLEM,
  friendlyAuthError,
  friendlyCodeError,
  friendlySignUpError,
  GENERIC_SIGN_IN_ERROR,
  MIN_NEW_PASSWORD_CHARS,
  normalizeCode,
  validateCredentials,
  validateNewPassword,
  validateSignUp,
  type AuthFailure,
  type CredentialErrors,
  type SignUpErrors,
} from "@/lib/auth/credentials";

/**
 * Everything the e-mail flows use, written against the smallest part of the Supabase client they need. The real client
 * from `supabase()` is passed in by the auth provider (one auth system, one client); tests pass a fake. No call here
 * sends a return address: the person types the code from their email into the app, so no website is ever opened.
 */
export interface PasswordAuthClient {
  auth: {
    signInWithPassword(credentials: { email: string; password: string }): Promise<{ error: AuthFailure | null }>;
    resetPasswordForEmail?(email: string): Promise<{ error: AuthFailure | null }>;
    updateUser?(attributes: { password: string }): Promise<{ error: AuthFailure | null }>;
    verifyOtp?(params: { email: string; token: string; type: "signup" | "recovery" }): Promise<{ error: AuthFailure | null }>;
    resend?(params: { type: "signup"; email: string }): Promise<{ error: AuthFailure | null }>;
    signUp(credentials: { email: string; password: string }): Promise<{ data: { session: unknown | null }; error: AuthFailure | null }>;
  };
}

export type PasswordSignInResult =
  | { ok: true }
  | { ok: false; message: string; fields?: CredentialErrors };

export const PASSWORD_RESET_MESSAGE = "If an account exists for this email, we’ve sent a 6-digit code.";
export const CODE_SENT_MESSAGE = "We’ve sent a new code. It can take a minute to arrive.";
const RESET_FAILED = "We couldn’t update your password. Please start again with a new code.";

export type CodeResult = { ok: true } | { ok: false; message: string };

/** Ask for a reset code. The answer is the same whether or not the address has an account. */
export async function requestPasswordReset(client: PasswordAuthClient, rawEmail: string): Promise<string> {
  try {
    await client.auth.resetPasswordForEmail?.(rawEmail.trim());
  } catch {
    // Keep account existence private and give callers the same calm response.
  }
  return PASSWORD_RESET_MESSAGE;
}

async function verifyCode(client: PasswordAuthClient, rawEmail: string, rawCode: string, type: "signup" | "recovery"): Promise<CodeResult> {
  const token = normalizeCode(rawCode);
  if (token.length !== CODE_LENGTH) return { ok: false, message: CODE_PROBLEM };
  try {
    const { error } = (await client.auth.verifyOtp?.({ email: rawEmail.trim(), token, type })) ?? { error: {} as AuthFailure };
    return error ? { ok: false, message: friendlyCodeError(error) } : { ok: true };
  } catch {
    return { ok: false, message: friendlyCodeError(null) };
  }
}

/** Confirm a new account with the 6-digit code. On success the person is signed in. */
export const verifySignUpCode = (client: PasswordAuthClient, email: string, code: string) => verifyCode(client, email, code, "signup");

/** Check a reset code. On success the person holds a short session that lets them choose a new password. */
export const verifyRecoveryCode = (client: PasswordAuthClient, email: string, code: string) => verifyCode(client, email, code, "recovery");

/** Another confirmation code for a new account. */
export async function resendSignUpCode(client: PasswordAuthClient, rawEmail: string): Promise<CodeResult> {
  try {
    const { error } = (await client.auth.resend?.({ type: "signup", email: rawEmail.trim() })) ?? { error: {} as AuthFailure };
    return error ? { ok: false, message: friendlyCodeError(error) } : { ok: true };
  } catch {
    return { ok: false, message: friendlyCodeError(null) };
  }
}

/** Set the new password after a verified reset code (12 or more characters). */
export async function updatePassword(client: PasswordAuthClient, password: string): Promise<CodeResult> {
  if (password.length < MIN_NEW_PASSWORD_CHARS) return { ok: false, message: validateNewPassword(password, password) ?? RESET_FAILED };
  try {
    const { error } = (await client.auth.updateUser?.({ password })) ?? { error: {} as AuthFailure };
    if (!error) return { ok: true };
    return { ok: false, message: error.code === "same_password" ? "Please choose a password you haven’t used before." : RESET_FAILED };
  } catch {
    return { ok: false, message: RESET_FAILED };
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

export type SignUpResult =
  | { ok: true; needsConfirmation: boolean }
  | { ok: false; message: string; fields?: SignUpErrors };

/**
 * Create an account with email and password. The same rules as sign-in apply to the password's handling. Whether an
 * email must be confirmed first is decided by the project's settings: no session comes back until it is. The
 * confirmation is a 6-digit code typed into the app, so no return address is sent.
 */
export async function signUpWithEmailPassword(
  client: PasswordAuthClient,
  rawEmail: string,
  rawPassword: string,
  consented: boolean,
): Promise<SignUpResult> {
  const fields = validateSignUp(rawEmail, rawPassword, consented);
  if (fields.email || fields.password || fields.consent) {
    return { ok: false, message: "Please check the highlighted fields.", fields };
  }
  try {
    const { data, error } = await client.auth.signUp({ email: rawEmail.trim(), password: rawPassword });
    if (error) return { ok: false, message: friendlySignUpError(error) };
    return { ok: true, needsConfirmation: !data.session };
  } catch {
    return { ok: false, message: friendlySignUpError(null) };
  }
}
