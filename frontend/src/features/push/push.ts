import { api } from "@/lib/api";
import type { Lang } from "@/domain/case-report";
import { readNotify, saveNotify } from "@/features/settings/notify";
import { nativePush } from "./native-push-bridge";

/**
 * Push is OFF unless the app is built with NEXT_PUBLIC_PUSH=1. It needs a backend and database that have the push
 * endpoints and table; a build for a backend without them must not show the switch, ask for permission or call
 * them. Read at call time so tests can turn it on.
 */
export const pushEnabled = (): boolean => process.env.NEXT_PUBLIC_PUSH === "1";

/** Why turning notices on did not work. "ok" means this phone is registered. */
export type EnableResult = "ok" | "denied" | "unavailable" | "error";

/** Only the Android app can show a notice; elsewhere there is nothing to turn on. */
export const pushSupported = (): boolean => pushEnabled() && nativePush.available();

/**
 * Turn "your summary is ready" on for this account on this phone: ask Android once, then tell the server which phone to
 * notify. The choice is saved only when it worked, or when the person said no (so they are not asked again).
 */
export async function enablePush(user: string, lang: Lang): Promise<EnableResult> {
  if (!pushEnabled()) return "unavailable";
  const got = await nativePush.enable();
  if (got.status === "denied") {
    saveNotify(user, "off");
    return "denied";
  }
  if (got.status !== "ok") return got.status;
  try {
    await api.registerPushDevice(got.token, lang);
  } catch {
    return "error"; // the server did not take it: nothing is saved, so it is tried again next time
  }
  saveNotify(user, "on");
  return "ok";
}

/** Turn it off: the server stops notifying this phone, and Firebase forgets its token. Saved even if the network fails. */
export async function disablePush(user: string): Promise<void> {
  if (!pushEnabled()) return;
  saveNotify(user, "off");
  await forgetThisPhone();
}

/** Sign-out: this phone must stop getting the signed-out person's notices. The choice itself is kept for next sign-in. */
export async function forgetThisPhone(): Promise<void> {
  if (!pushEnabled()) return; // nothing was ever registered, and the server has no push endpoints to call
  const got = await nativePush.token(); // silent: no dialog
  if (got.status === "ok") {
    try {
      await api.unregisterPushDevice(got.token);
    } catch {
      /* the server drops a token Firebase says is dead; a network failure here is not worth blocking sign-out */
    }
  }
  await nativePush.disable();
}

/** App start for a signed-in person who turned notices on: keep the server's copy of this phone's token current. Silent. */
export async function refreshPush(user: string, lang: Lang): Promise<void> {
  if (!pushSupported() || readNotify(user) !== "on") return;
  const got = await nativePush.token();
  if (got.status !== "ok") return;
  try {
    await api.registerPushDevice(got.token, lang);
  } catch {
    /* tried again at the next start */
  }
}

/** When the person starts their first review, ask once whether to tell them when it is ready. Never asks twice. */
export async function offerPushAfterFirstReview(user: string, lang: Lang): Promise<void> {
  if (!pushSupported() || readNotify(user) !== "unset") return;
  await enablePush(user, lang);
}
