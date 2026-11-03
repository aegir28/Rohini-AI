import { tr, t } from "@/i18n";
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
  if (!email) errors.email = t("authmsg.enterEmail");
  else if (email.length > MAX_EMAIL_CHARS || !EMAIL_SHAPE.test(email)) errors.email = t("authmsg.notEmail");
  if (!rawPassword) errors.password = t("authmsg.enterPassword");
  else if (rawPassword.length > MAX_PASSWORD_CHARS) errors.password = t("authmsg.tooLong");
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
export const WRONG_CREDENTIALS = "Email or password is incorrect.";

export function friendlyAuthError(failure: AuthFailure | null | undefined): string {
  if (!failure) return tr(GENERIC_SIGN_IN_ERROR);
  const { code, status, name } = failure;
  if (code === "invalid_credentials") return tr(WRONG_CREDENTIALS);
  if (code === "email_not_confirmed") return t("authmsg.confirmFirst");
  if (code === "over_request_rate_limit" || code === "over_email_send_rate_limit" || status === 429) {
    return t("authmsg.tooMany");
  }
  if (code === "email_provider_disabled" || code === "provider_disabled") {
    return t("authmsg.emailOff");
  }
  if (code === "user_banned") return t("authmsg.banned");
  if (name === "AuthRetryableFetchError" || status === 0 || (typeof status === "number" && status >= 500)) {
    return t("authmsg.starting");
  }
  if (code === "validation_failed" || status === 400 || status === 401 || status === 422) {
    return tr(WRONG_CREDENTIALS);
  }
  return tr(GENERIC_SIGN_IN_ERROR);
}

export const MIN_NEW_PASSWORD_CHARS = 12;

/** The e-mailed code is 6 digits (the Supabase default). */
export const CODE_LENGTH = 6;
/** Seconds to wait before another code can be asked for. */
export const RESEND_WAIT_SECONDS = 60;

/** What was typed, reduced to digits only (people paste "123 456" or "123-456"). */
export function normalizeCode(raw: string): string {
  return raw.replace(/\D/g, "").slice(0, CODE_LENGTH);
}

export const CODE_PROBLEM = `Enter the ${CODE_LENGTH}-digit code from your email.`;

/** Calm sentences for the code screens. They never name error codes or repeat the provider's text. */
export function friendlyCodeError(failure: AuthFailure | null | undefined): string {
  const code = failure?.code;
  const status = failure?.status;
  if (code === "over_request_rate_limit" || code === "over_email_send_rate_limit" || status === 429) {
    return t("authmsg.tooManyTries");
  }
  if (failure?.name === "AuthRetryableFetchError" || status === 0 || (typeof status === "number" && status >= 500)) {
    return t("authmsg.unreachable");
  }
  return t("authmsg.badCode");
}

export const NEW_PASSWORD_MISMATCH = "The two passwords don’t match.";

/** Problem with a new password chosen after a reset, or null when it is fine. */
export function validateNewPassword(password: string, confirm: string): string | null {
  if (password.length < MIN_NEW_PASSWORD_CHARS) return t("authmsg.pwShort", { n: MIN_NEW_PASSWORD_CHARS });
  if (password.length > MAX_PASSWORD_CHARS) return t("authmsg.tooLong");
  if (password !== confirm) return tr(NEW_PASSWORD_MISMATCH);
  return null;
}

export interface SignUpErrors extends CredentialErrors {
  consent?: string;
}

/** Field errors for creating an account: the sign-in rules, a longer password, and the consent box. */
export function validateSignUp(rawEmail: string, rawPassword: string, consented: boolean): SignUpErrors {
  const errors: SignUpErrors = validateCredentials(rawEmail, rawPassword);
  if (!errors.password && rawPassword.length < MIN_NEW_PASSWORD_CHARS) {
    errors.password = t("authmsg.pwShort", { n: MIN_NEW_PASSWORD_CHARS });
  }
  if (!consented) errors.consent = t("authmsg.tick");
  return errors;
}

/**
 * Sentences for a failed sign-up. They never say whether an address already has an account, and never repeat the
 * provider's text.
 */
export function friendlySignUpError(failure: AuthFailure | null | undefined): string {
  const code = failure?.code;
  const status = failure?.status;
  if (code === "weak_password") return t("authmsg.pwStronger", { n: MIN_NEW_PASSWORD_CHARS });
  if (code === "signup_disabled") return t("authmsg.signupOff");
  if (code === "email_provider_disabled" || code === "provider_disabled") {
    return t("authmsg.emailSignupOff");
  }
  if (code === "over_request_rate_limit" || code === "over_email_send_rate_limit" || status === 429) {
    return t("authmsg.tooMany");
  }
  if (failure?.name === "AuthRetryableFetchError" || status === 0 || (typeof status === "number" && status >= 500)) {
    return t("authmsg.starting");
  }
  return t("authmsg.createFailed");
}
