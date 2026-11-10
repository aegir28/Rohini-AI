/**
 * The phone app's way to ask for "your summary is ready" notices. The Android shell (PushNotifications.java, exposed to the
 * page as `window.RohiniPush`) does the asking and holds Firebase; this file only sends it requests and waits for its
 * answers. It decides nothing about who gets a notice: only the server does, after a review has ended.
 *
 * Each request has an id; the shell answers by calling `window.__rohiniPushReply(id, json)`. The shell exists only in the
 * Android app, so everywhere else `available()` is false and nothing is sent.
 */
export type PushOutcome =
  | { status: "ok"; token: string }
  | { status: "denied" } // the person said no to Android's dialog (or it was turned off in the phone's settings)
  | { status: "unavailable" } // this build has no Firebase set up
  | { status: "error" };

interface NativePush {
  request(id: string, method: string, argsJson: string): void;
}
interface PushWindow {
  RohiniPush?: NativePush;
  __rohiniPushReply?: (id: string, json: string) => void;
}

const waiting = new Map<string, (value: unknown) => void>();
let counter = 0;

function native(): NativePush | undefined {
  return typeof window === "undefined" ? undefined : (window as unknown as PushWindow).RohiniPush;
}

function install(): void {
  const w = window as unknown as PushWindow;
  w.__rohiniPushReply = (id, json) => {
    const done = waiting.get(id);
    if (!done) return;
    waiting.delete(id);
    try {
      done(JSON.parse(json));
    } catch {
      done(undefined);
    }
  };
}

/** Sends one request; resolves with the parsed answer, or undefined if the shell is missing, slow or answers badly. */
function ask(method: string, timeoutMs: number | null): Promise<unknown> {
  const shell = native();
  if (!shell) return Promise.resolve(undefined);
  install();
  const id = `push-${++counter}`;
  return new Promise((resolve) => {
    let timer: ReturnType<typeof setTimeout> | undefined;
    const done = (value: unknown) => {
      if (timer) clearTimeout(timer);
      waiting.delete(id);
      resolve(value);
    };
    waiting.set(id, done);
    // Android's permission dialog waits for a person, so "enable" has no timeout; the quiet calls do.
    if (timeoutMs !== null) timer = setTimeout(() => done(undefined), timeoutMs);
    try {
      shell.request(id, method, "{}");
    } catch {
      done(undefined);
    }
  });
}

function outcome(value: unknown): PushOutcome {
  const v = value as { status?: string; token?: unknown } | undefined;
  if (v?.status === "ok" && typeof v.token === "string" && v.token) return { status: "ok", token: v.token };
  if (v?.status === "denied") return { status: "denied" };
  if (v?.status === "unavailable") return { status: "unavailable" };
  return { status: "error" };
}

export const nativePush = {
  available: (): boolean => native() !== undefined,
  /** Asks the person once (Android 13+), then returns this phone's token. */
  enable: async (): Promise<PushOutcome> => outcome(await ask("enable", null)),
  /** Silent: the token only if permission is already given. Never shows a dialog. */
  token: async (): Promise<PushOutcome> => outcome(await ask("token", 10_000)),
  /** Forgets this phone's token on the Firebase side. */
  disable: async (): Promise<boolean> => ((await ask("disable", 10_000)) as { status?: string } | undefined)?.status === "ok",
};
