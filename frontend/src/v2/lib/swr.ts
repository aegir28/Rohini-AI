import { useEffect, useRef, useState } from "react";

/**
 * A small stale-while-revalidate cache for the patient's READS (the report list, a finished report).
 *
 * - Every key starts with the ACTIVE PROFILE id (see `key`), so one profile can never be served another's data; the
 *   server still checks the profile on every real request.
 * - It lives in memory only (never written to storage) and is emptied on sign-out (`clearCache`, called from
 *   `clearHealthDataOnDevice` and when the account signs out), on account deletion and when a profile is deleted.
 * - Writes that change what a read returns invalidate it (see `invalidationsFor` in api.ts).
 * - Live data (the progress feed, the follow-up chat) is deliberately NOT cached.
 * - A request is cancelled (AbortController) when the last screen waiting for it goes away.
 */
interface Entry {
  data: unknown;
  at: number;
}
interface Flight {
  promise: Promise<unknown>;
  ac: AbortController;
  users: number;
}
const store = new Map<string, Entry>();
const flights = new Map<string, Flight>();
let generation = 0;

/** `${profileId}|${part}|${part}`: the profile id is always the first part. */
export const key = (profileId: string, ...parts: string[]): string => [profileId, ...parts].join("|");

export function readCache<T>(k: string): { data: T; age: number } | undefined {
  const e = store.get(k);
  return e ? { data: e.data as T, age: Date.now() - e.at } : undefined;
}
/** Forget every entry whose key starts with `prefix` (e.g. `${profileId}|` for the whole profile). */
export function invalidate(prefix: string): void {
  for (const k of [...store.keys()]) if (k.startsWith(prefix)) store.delete(k);
  for (const k of [...flights.keys()]) if (k.startsWith(prefix)) flights.delete(k); // an answer already on its way predates the write: do not keep it
}
export function clearCache(): void {
  generation++;
  store.clear();
  flights.clear();
}

/** One request per key at a time, shared by everyone asking. `release` says "I no longer need it"; the last release cancels it. */
export function fetchCached<T>(k: string, fetcher: (signal: AbortSignal) => Promise<T>): { promise: Promise<T>; release: () => void } {
  let f = flights.get(k);
  if (!f) {
    const ac = new AbortController();
    const gen = generation;
    const flight: Flight = { ac, users: 0, promise: Promise.resolve() };
    flight.promise = fetcher(ac.signal).then(
      (data) => {
        const current = flights.get(k) === flight;
        if (current) flights.delete(k);
        if (current && gen === generation) store.set(k, { data, at: Date.now() });
        return data;
      },
      (e) => {
        if (flights.get(k) === flight) flights.delete(k);
        throw e;
      },
    );
    flights.set(k, flight);
    f = flight;
  }
  const flight = f;
  flight.users++;
  let released = false;
  return {
    promise: flight.promise as Promise<T>,
    release: () => {
      if (released) return;
      released = true;
      if (--flight.users === 0 && flights.get(k) === flight) {
        flights.delete(k);
        flight.ac.abort();
      }
    },
  };
}

const same = (a: unknown, b: unknown): boolean => {
  if (a === b) return true;
  try {
    return a !== null && b !== null && JSON.stringify(a) === JSON.stringify(b);
  } catch {
    return false;
  }
};

/** True while the page is in the foreground. Polling loops pause when it is false. */
export const pageVisible = (): boolean => typeof document === "undefined" || document.visibilityState !== "hidden";

export interface SwrOptions<T> {
  /** Younger than this and the cached value is used without asking again. Default 0: always revalidate on mount. */
  freshMs?: number;
  /** Poll while this returns a number of ms (given the latest data); stop when it returns null. Pauses in a background tab. */
  pollMs?: (data: T | null) => number | null;
  /** Ask again whenever this value changes (the key staying the same). */
  refetchOn?: unknown;
}

interface State<T> {
  k: string | null;
  data: T | null;
  error: unknown;
}

/**
 * `data` is the cached value at once (if any), then replaced by the fresh one. `error` is the failure, only while there is
 * nothing to show. Pass `null` as the key to do nothing.
 */
export function useSwr<T>(k: string | null, fetcher: (signal: AbortSignal) => Promise<T>, opts: SwrOptions<T> = {}) {
  const [state, setState] = useState<State<T>>(() => ({ k, data: (k ? readCache<T>(k)?.data : undefined) ?? null, error: null }));
  const fetchRef = useRef(fetcher);
  const optsRef = useRef(opts);
  useEffect(() => { fetchRef.current = fetcher; optsRef.current = opts; });

  // Key changed (another profile or case): start from that key's own cache, never from the previous key's data.
  if (state.k !== k) setState({ k, data: (k ? readCache<T>(k)?.data : undefined) ?? null, error: null });

  useEffect(() => {
    if (!k) return;
    let live = true;
    let timer: ReturnType<typeof setTimeout> | undefined;
    let release: (() => void) | undefined;
    let last: T | null = null;
    const schedule = (data: T | null) => {
      last = data;
      clearTimeout(timer);
      const ms = optsRef.current.pollMs?.(data) ?? null;
      if (ms !== null && live && pageVisible()) timer = setTimeout(() => void load(), ms);
    };
    const load = async () => {
      release?.();
      const flight = fetchCached(k, (signal) => fetchRef.current(signal));
      release = flight.release;
      try {
        const data = await flight.promise;
        if (!live) return;
        setState((s) => (s.k === k ? { k, data: same(s.data, data) ? s.data : data, error: null } : s)); // unchanged poll results keep their identity, so memoised rows do not re-render
        schedule(data);
      } catch (e) {
        if (!live) return;
        setState((s) => (s.k === k ? { ...s, error: s.data === null ? e : null } : s));
        schedule(null);
      }
    };
    const cached = readCache<T>(k);
    if (cached) setState((s) => (s.k === k ? { k, data: cached.data, error: null } : s));
    if (cached && cached.age < (optsRef.current.freshMs ?? 0)) schedule(cached.data);
    else void load();
    const onVisible = () => { if (pageVisible() && live && optsRef.current.pollMs?.(last) != null) void load(); };
    document.addEventListener("visibilitychange", onVisible);
    return () => { live = false; clearTimeout(timer); release?.(); document.removeEventListener("visibilitychange", onVisible); };
  }, [k, opts.refetchOn]);

  const mine = state.k === k;
  return { data: mine ? state.data : null, error: mine ? state.error : null, loading: !mine || (state.data === null && state.error === null) };
}
