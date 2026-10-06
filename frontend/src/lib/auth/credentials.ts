/**
 * Rules and wording for email-and-password sign-in. Pure functions with no browser or network access, so the
 * behaviour is testable and the same everywhere. A password is never trimmed, logged, stored or echoed.
 */

export interface CredentialErrors {
  email?: string;
  password?: string;
}

const EMAIL_SHAPE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
export const MAX_EMAIL_CHARS = 254;
export const MAX_PASSWORD_CHARS = 256;

/** Field errors for the sign-in form. An empty object means the form may be sent. */
export function validateCredentials(rawEmail: string, rawPassword: string): CredentialErrors {
  const errors: CredentialErrors = {};
  const email = rawEmail.trim();
  if (!email) errors.email = "Enter your email address.";
  else if (email.length > MAX_EMAIL_CHARS || !EMAIL_SHAPE.test(email)) errors.email = "That doesn’t look like an email address.";
  if (!rawPassword) errors.password = "Enter your password.";
  else if (rawPassword.length > MAX_PASSWORD_CHARS) errors.password = "That password is too long.";
  return errors;
}

/** The parts of a Supabase auth error this module reads. Anything else about the error is ignored. */
export interface AuthFailure {
  code?: string;
  status?: number;
  name?: string;
}

export const GENERIC_SIGN_IN_ERROR = "We couldn’t sign you in. Please try again.";

/**
 * One calm sentence for each failure. The wording never repeats what the provider said (it can echo the email
 * address) and never says which of the two fields was wrong, so an address cannot be probed.
 */
export function friendlyAuthError(failure: AuthFailure | null | undefined): string {
  if (!failure) return GENERIC_SIGN_IN_ERROR;
  const { code, status, name } = failure;
  if (code === "invalid_credentials") return "That email and password don’t match. Check them and try again.";
  if (code === "email_not_confirmed") return "This account hasn’t been confirmed yet. Ask the person who set it up to confirm it.";
  if (code === "over_request_rate_limit" || code === "over_email_send_rate_limit" || status === 429) {
    return "Too many attempts. Please wait a minute and try again.";
  }
  if (code === "email_provider_disabled" || code === "provider_disabled") {
    return "Email sign-in isn’t turned on for this site. Use Continue with Google instead.";
  }
  if (code === "user_banned") return "This account isn’t available.";
  if (name === "AuthRetryableFetchError" || status === 0 || (typeof status === "number" && status >= 500)) {
    return "We couldn’t reach the sign-in service. Please try again.";
  }
  if (code === "validation_failed" || status === 400 || status === 401 || status === 422) {
    return "That email and password don’t match. Check them and try again.";
  }
  return GENERIC_SIGN_IN_ERROR;
}
