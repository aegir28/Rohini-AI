import { describe, expect, it } from "vitest";
import { GATE_PATH, nextGate, redirectFor, type GateInput } from "@/v2/lib/gates";

const base: GateInput = { auth: "authed", consentNeeded: false, tutorialDone: true, profileChosen: true, profilesLoaded: true };

describe("onboarding gates run in order: sign-in, consent, tutorial, profiles, app", () => {
  it("sends a signed-out visitor to sign-in, whatever else is true", () => {
    expect(nextGate({ ...base, auth: "anon" })).toBe("welcome");
    expect(nextGate({ ...base, auth: "anon", consentNeeded: true, tutorialDone: false, profileChosen: false })).toBe("welcome");
  });

  it("waits while anything it needs is still loading", () => {
    expect(nextGate({ ...base, auth: "loading" })).toBe("loading");
    expect(nextGate({ ...base, consentNeeded: null })).toBe("loading");
    expect(nextGate({ ...base, tutorialDone: null })).toBe("loading");
    expect(nextGate({ ...base, profilesLoaded: false })).toBe("loading");
  });

  it("asks for consent before the tutorial, and the tutorial before the profile picker", () => {
    expect(nextGate({ ...base, consentNeeded: true, tutorialDone: false, profileChosen: false })).toBe("consent");
    expect(nextGate({ ...base, tutorialDone: false, profileChosen: false })).toBe("tutorial");
    expect(nextGate({ ...base, profileChosen: false })).toBe("profiles");
    expect(nextGate(base)).toBeNull();
  });

  it("asks for consent again only when the server says the version moved on", () => {
    expect(nextGate({ ...base, consentNeeded: true })).toBe("consent");
    expect(nextGate({ ...base, consentNeeded: false })).toBeNull();
  });

  it("the tutorial is shown once: a finished tutorial never comes back, a profile is always chosen after sign-in", () => {
    expect(nextGate({ ...base, tutorialDone: true, profileChosen: false })).toBe("profiles");
  });
});

describe("pages never let anyone skip a step", () => {
  it("app pages go to whichever gate is still owed", () => {
    expect(redirectFor("app", "welcome")).toBe("/welcome");
    expect(redirectFor("app", "consent")).toBe(GATE_PATH.consent);
    expect(redirectFor("app", "tutorial")).toBe("/tutorial");
    expect(redirectFor("app", "profiles")).toBe("/profiles");
    expect(redirectFor("app", null)).toBeNull();
  });

  it("onboarding pages cannot be opened early", () => {
    expect(redirectFor("tutorial", "consent")).toBe("/consent");
    expect(redirectFor("profiles", "tutorial")).toBe("/tutorial");
    expect(redirectFor("consent", "welcome")).toBe("/welcome");
  });

  it("a finished step forwards the visitor, except the profile picker, which stays reachable to switch profile", () => {
    expect(redirectFor("welcome", null)).toBe("/new");
    expect(redirectFor("consent", null)).toBe("/new");
    expect(redirectFor("tutorial", null)).toBe("/new");
    expect(redirectFor("profiles", null)).toBeNull();
    expect(redirectFor("welcome", "profiles")).toBe("/profiles");
  });

  it("stays put while loading, and on the page that is the current gate", () => {
    expect(redirectFor("app", "loading")).toBeNull();
    expect(redirectFor("consent", "consent")).toBeNull();
    expect(redirectFor("welcome", "welcome")).toBeNull();
  });
});
