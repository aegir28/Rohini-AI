// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const api = vi.hoisted(() => ({ registerPushDevice: vi.fn(), unregisterPushDevice: vi.fn() }));
vi.mock("@/lib/api", () => ({ api }));

import { nativePush } from "@/features/push/native-push-bridge";
import { disablePush, enablePush, forgetThisPhone, offerPushAfterFirstReview, pushSupported, refreshPush } from "@/features/push/push";
import { readNotify, saveNotify } from "@/features/settings/notify";

type Answer = Record<string, unknown> | undefined;
const USER = "ravi@example.com";

/** A fake Android shell: answers each method from `answers`, and records what the page asked. */
function shell(answers: Partial<Record<"enable" | "token" | "disable", Answer>>) {
  const asked: string[] = [];
  (window as unknown as { RohiniPush: unknown }).RohiniPush = {
    request: (id: string, method: string) => {
      asked.push(method);
      const answer = answers[method as "enable"];
      if (answer === undefined) return; // never answers
      queueMicrotask(() => (window as unknown as { __rohiniPushReply: (i: string, j: string) => void }).__rohiniPushReply(id, JSON.stringify(answer)));
    },
  };
  return asked;
}

beforeEach(() => {
  vi.stubEnv("NEXT_PUBLIC_PUSH", "1");
  api.registerPushDevice.mockReset().mockResolvedValue(undefined);
  api.unregisterPushDevice.mockReset().mockResolvedValue(undefined);
});
afterEach(() => {
  vi.unstubAllEnvs();
  delete (window as unknown as { RohiniPush?: unknown }).RohiniPush;
  window.localStorage.clear();
  vi.useRealTimers();
});

describe("the native bridge", () => {
  it("is not available outside the Android app, and asks nothing there", async () => {
    expect(nativePush.available()).toBe(false);
    expect(await nativePush.enable()).toEqual({ status: "error" });
  });

  it("turns the shell's answers into outcomes", async () => {
    shell({ enable: { status: "ok", token: "tok-1" } });
    expect(await nativePush.enable()).toEqual({ status: "ok", token: "tok-1" });
    shell({ enable: { status: "denied" } });
    expect(await nativePush.enable()).toEqual({ status: "denied" });
    shell({ enable: { status: "unavailable" } });
    expect(await nativePush.enable()).toEqual({ status: "unavailable" });
    shell({ enable: { status: "ok" } }); // ok with no token is not ok
    expect(await nativePush.enable()).toEqual({ status: "error" });
  });

  it("gives up on a silent request the shell never answers", async () => {
    vi.useFakeTimers();
    shell({});
    const pending = nativePush.token();
    await vi.advanceTimersByTimeAsync(10_001);
    expect(await pending).toEqual({ status: "error" });
  });
});

describe("turning notifications on", () => {
  it("registers this phone with the server in the person's language, then saves the choice", async () => {
    shell({ enable: { status: "ok", token: "tok-1" } });
    expect(await enablePush(USER, "hi")).toBe("ok");
    expect(api.registerPushDevice).toHaveBeenCalledWith("tok-1", "hi");
    expect(readNotify(USER)).toBe("on");
  });

  it("remembers a no, so the person is not asked again, and registers nothing", async () => {
    shell({ enable: { status: "denied" } });
    expect(await enablePush(USER, "en")).toBe("denied");
    expect(api.registerPushDevice).not.toHaveBeenCalled();
    expect(readNotify(USER)).toBe("off");
  });

  it("saves nothing when this build has no Firebase", async () => {
    shell({ enable: { status: "unavailable" } });
    expect(await enablePush(USER, "en")).toBe("unavailable");
    expect(readNotify(USER)).toBe("unset");
  });

  it("saves nothing when the server did not take the phone, so it is tried again", async () => {
    shell({ enable: { status: "ok", token: "tok-1" } });
    api.registerPushDevice.mockRejectedValue(new Error("503"));
    expect(await enablePush(USER, "en")).toBe("error");
    expect(readNotify(USER)).toBe("unset");
  });
});

describe("turning notifications off and signing out", () => {
  it("tells the server to stop and Firebase to forget the token, silently", async () => {
    const asked = shell({ token: { status: "ok", token: "tok-1" }, disable: { status: "ok" } });
    saveNotify(USER, "on");
    await disablePush(USER);
    expect(api.unregisterPushDevice).toHaveBeenCalledWith("tok-1");
    expect(asked).toEqual(["token", "disable"]); // never "enable": no dialog
    expect(readNotify(USER)).toBe("off");
  });

  it("is saved as off even when the network fails", async () => {
    shell({ token: { status: "ok", token: "tok-1" }, disable: { status: "ok" } });
    api.unregisterPushDevice.mockRejectedValue(new Error("offline"));
    await disablePush(USER);
    expect(readNotify(USER)).toBe("off");
  });

  it("sign-out stops this phone's notices but keeps the person's choice for next time", async () => {
    shell({ token: { status: "ok", token: "tok-1" }, disable: { status: "ok" } });
    saveNotify(USER, "on");
    await forgetThisPhone();
    expect(api.unregisterPushDevice).toHaveBeenCalledWith("tok-1");
    expect(readNotify(USER)).toBe("on");
  });
});

describe("at app start and at the first review", () => {
  it("refreshes the token only for someone who turned notifications on", async () => {
    shell({ token: { status: "ok", token: "tok-2" } });
    await refreshPush(USER, "en");
    expect(api.registerPushDevice).not.toHaveBeenCalled(); // never asked
    saveNotify(USER, "off");
    await refreshPush(USER, "en");
    expect(api.registerPushDevice).not.toHaveBeenCalled();
    saveNotify(USER, "on");
    await refreshPush(USER, "hinglish");
    expect(api.registerPushDevice).toHaveBeenCalledWith("tok-2", "hinglish");
  });

  it("does not register when Android has not given permission", async () => {
    shell({ token: { status: "denied" } });
    saveNotify(USER, "on");
    await refreshPush(USER, "en");
    expect(api.registerPushDevice).not.toHaveBeenCalled();
  });

  it("asks once at the first review, and never again", async () => {
    const asked = shell({ enable: { status: "ok", token: "tok-1" } });
    await offerPushAfterFirstReview(USER, "en");
    await offerPushAfterFirstReview(USER, "en");
    expect(asked).toEqual(["enable"]);
  });

  it("does nothing on the website", async () => {
    await offerPushAfterFirstReview(USER, "en");
    await refreshPush(USER, "en");
    expect(api.registerPushDevice).not.toHaveBeenCalled();
  });
});

describe("when push is not built in (the default)", () => {
  beforeEach(() => vi.stubEnv("NEXT_PUBLIC_PUSH", ""));

  it("shows no switch, asks nothing, and calls the server never", async () => {
    const asked = shell({ enable: { status: "ok", token: "tok-1" }, token: { status: "ok", token: "tok-1" }, disable: { status: "ok" } });
    expect(pushSupported()).toBe(false);
    expect(await enablePush(USER, "en")).toBe("unavailable");
    await offerPushAfterFirstReview(USER, "en");
    saveNotify(USER, "on");
    await refreshPush(USER, "en");
    await forgetThisPhone();
    await disablePush(USER);
    expect(asked).toEqual([]); // the phone shell was never asked, so no permission dialog
    expect(api.registerPushDevice).not.toHaveBeenCalled();
    expect(api.unregisterPushDevice).not.toHaveBeenCalled();
  });
});
