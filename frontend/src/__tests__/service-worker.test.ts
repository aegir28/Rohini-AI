import { readFileSync } from "node:fs";
import { join } from "node:path";
import vm from "node:vm";
import { describe, expect, it } from "vitest";

const ORIGIN = "https://app.example.test";
const SOURCE = readFileSync(join(__dirname, "../../public/sw.js"), "utf-8");

type Listener = (event: unknown) => void;

/** Runs public/sw.js against a fake worker scope and records everything it stores. */
function boot() {
  const listeners: Record<string, Listener> = {};
  const stored: string[] = [];
  const cache = { add: async (r: Request) => void stored.push(r.url), put: async (r: Request) => void stored.push(r.url) };
  const scope = {
    location: { origin: ORIGIN },
    addEventListener: (type: string, fn: Listener) => (listeners[type] = fn),
    skipWaiting: () => Promise.resolve(),
    clients: { claim: () => Promise.resolve() },
  };
  const sandbox = {
    self: scope,
    URL,
    // A worker resolves relative addresses against its own origin; Node's Request does not.
    Request: class extends Request {
      constructor(input: string, init?: RequestInit) {
        super(new URL(input, ORIGIN).href, init);
      }
    },
    Promise,
    caches: { open: async () => cache, match: async () => undefined, keys: async () => [], delete: async () => true },
    // A same-origin network answer; `type` is "default" on a hand-built Response, so set it as a browser would.
    fetch: async () => Object.defineProperty(new Response("ok", { status: 200 }), "type", { value: "basic" }),
  };
  vm.runInNewContext(SOURCE, sandbox);
  return {
    stored,
    install: async () => {
      let done: Promise<unknown> = Promise.resolve();
      listeners.install({ waitUntil: (p: Promise<unknown>) => (done = p) });
      await done;
    },
    /** Returns whether the worker took the request over, after any cache write has settled. */
    fetchEvent: async (request: Request) => {
      let handled: Promise<unknown> | null = null;
      listeners.fetch({ request, respondWith: (p: Promise<unknown>) => (handled = p) });
      if (handled) await handled;
      await new Promise((r) => setTimeout(r, 0));
      return handled !== null;
    },
  };
}

describe("service worker caches the shell only", () => {
  it("stores static files and the offline page", async () => {
    const sw = boot();
    await sw.install();
    await sw.fetchEvent(new Request(`${ORIGIN}/_next/static/chunks/app.js`));
    await sw.fetchEvent(new Request(`${ORIGIN}/brand/icon-192.png`));
    expect(sw.stored).toEqual([`${ORIGIN}/offline`, `${ORIGIN}/_next/static/chunks/app.js`, `${ORIGIN}/brand/icon-192.png`]);
  });

  it("never caches an authenticated request, even on a static path", async () => {
    const sw = boot();
    await sw.install();
    const before = sw.stored.length;
    expect(await sw.fetchEvent(new Request(`${ORIGIN}/_next/static/x.js`, { headers: { Authorization: "Bearer synthetic-token" } }))).toBe(false);
    expect(await sw.fetchEvent(new Request(`${ORIGIN}/brand/icon-192.png`, { credentials: "include" }))).toBe(false);
    expect(sw.stored.length).toBe(before);
  });

  it("never stores API calls, reports, cases, documents, pages, other origins or non-GET requests", async () => {
    const sw = boot();
    await sw.install();
    const before = sw.stored.length;
    const never = [
      new Request(`${ORIGIN}/api/cases/1`),
      new Request(`${ORIGIN}/v1/reports/abc`),
      new Request(`${ORIGIN}/cases/1/documents/2.pdf`),
      new Request(`${ORIGIN}/dashboard`),
      new Request(`https://api.example.test/_next/static/x.js`),
      new Request(`${ORIGIN}/_next/static/x.js?token=synthetic`),
      new Request(`${ORIGIN}/brand/icon-192.png`, { method: "POST", body: "x" }),
    ];
    for (const r of never) expect(await sw.fetchEvent(r)).toBe(false);
    expect(sw.stored.length).toBe(before);
  });
});
