import { ErrorEnvelopeSchema } from "@/domain/schemas";
import { setConnection } from "@/lib/connectivity";

export const API_PREFIX = "/api/v1";
export const REQUEST_ID_HEADER = "X-Request-ID";

/**
 * A failed API call. Carries the backend's error envelope (ADR 0002) when there was one, plus the
 * request ID so a person (or support) can quote it. `status` is 0 when no response arrived.
 */
export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
    readonly requestId: string,
    readonly details: Record<string, unknown> = {},
  ) {
    super(message);
    this.name = "ApiError";
  }
}

/** Thrown by `httpApi` methods whose backend endpoint does not exist yet. */
export class ApiNotAvailableError extends Error {
  constructor(readonly method: string) {
    super(`${method}() is not available from the backend yet.`);
    this.name = "ApiNotAvailableError";
  }
}

export interface HttpClientOptions {
  baseUrl: string;
  fetchImpl?: typeof fetch;
  newRequestId?: () => string;
  /**
   * The signed-in user's access token (a Supabase JWT), or null when signed out. It is a per-user, short-lived
   * credential that is meant for the browser; it is never a service key. It is sent only in the Authorization
   * header of calls to this API and is never logged.
   */
  getAccessToken?: () => Promise<string | null>;
  /**
   * Be patient with a sleeping backend or a missing network: a read (or a call that carries an Idempotency-Key, so a repeat
   * is safe) is retried for up to `totalMs` (default 90 s) while the connection state tells the person what is happening.
   * Calls that set their own `timeoutMs` keep their own retry logic. Off by default (tests); on in the real client.
   */
  patient?: boolean | { totalMs?: number; pauseMs?: (attempt: number) => number };
}

export interface RequestOptions {
  body?: unknown;
  signal?: AbortSignal;
  /** Extra request headers (for example `Idempotency-Key`). Never used for credentials. */
  headers?: Record<string, string>;
  /** Give up after this many milliseconds (ApiError status 0, code TIMEOUT). Default: wait as long as the browser does. */
  timeoutMs?: number;
}

export interface HttpClient {
  /** Returns the parsed JSON body (`undefined` for 204). Never validates the shape: callers decode. */
  request(method: string, path: string, options?: RequestOptions): Promise<unknown>;
  /** Like `request`, for a file response (the report PDF). Errors are the same `ApiError`s. */
  requestBlob(method: string, path: string, options?: RequestOptions): Promise<Blob>;
}

export function defaultRequestId(): string {
  return `req_${crypto.randomUUID().replaceAll("-", "")}`;
}

export function createHttpClient({ baseUrl, fetchImpl, newRequestId = defaultRequestId, getAccessToken, patient }: HttpClientOptions): HttpClient {
  const root = baseUrl.replace(/\/+$/, "");

  async function send(
    method: string,
    path: string,
    accept: string,
    { body, signal, headers: extra, timeoutMs }: RequestOptions,
  ): Promise<{ response: Response; requestId: string }> {
    const sentRequestId = newRequestId();
    const doFetch = fetchImpl ?? fetch;

    const token = getAccessToken ? await getAccessToken().catch(() => null) : null;

    let response: Response;
    const timer = timeoutMs ? new AbortController() : undefined;
    const clock = timer ? setTimeout(() => timer.abort(), timeoutMs) : undefined;
    const abort = timer && signal ? AbortSignal.any([timer.signal, signal]) : (timer?.signal ?? signal);
    try {
      response = await doFetch(`${root}${API_PREFIX}${path}`, {
        method,
        signal: abort,
        headers: {
          Accept: accept,
          [REQUEST_ID_HEADER]: sentRequestId,
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
          ...(body !== undefined ? { "Content-Type": "application/json" } : {}),
          ...extra,
        },
        body: body !== undefined ? JSON.stringify(body) : undefined,
      });
    } catch {
      if (timer?.signal.aborted) throw new ApiError(0, "TIMEOUT", "The service did not answer in time.", sentRequestId);
      throw new ApiError(0, "NETWORK_ERROR", "We could not reach Rohini AI just now. Please check your connection and try again.", sentRequestId);
    } finally {
      if (clock) clearTimeout(clock);
    }

    // Prefer the ID the server used; fall back to the one we sent.
    return { response, requestId: response.headers.get(REQUEST_ID_HEADER) ?? sentRequestId };
  }

  async function failure(response: Response, requestId: string): Promise<never> {
    let payload: unknown;
    try {
      payload = await response.json();
    } catch {
      throw new ApiError(response.status, "UNEXPECTED_RESPONSE", "The service sent an unreadable response.", requestId);
    }
    const envelope = ErrorEnvelopeSchema.safeParse(payload);
    if (envelope.success) {
      const { code, message, request_id, details } = envelope.data.error;
      throw new ApiError(response.status, code, message, request_id, details);
    }
    throw new ApiError(response.status, "UNEXPECTED_RESPONSE", "The service sent an unexpected error.", requestId);
  }

  const patience = patient === true ? {} : patient || null;
  const totalMs = patience?.totalMs ?? 90_000;
  const pauseMs = patience?.pauseMs ?? ((n: number) => Math.min(1000 * 2 ** n, 8000));
  const offline = () => typeof navigator !== "undefined" && navigator.onLine === false;
  const BUSY = new Set([502, 503, 504]);
  const waiting = new Set<symbol>();

  /** `send`, retried while the backend wakes or the network is away (see `HttpClientOptions.patient`). */
  async function sendPatiently(method: string, path: string, accept: string, options: RequestOptions) {
    const safeToRepeat = method === "GET" || method === "HEAD" || Boolean(options.headers?.["Idempotency-Key"]);
    if (!patience || options.timeoutMs !== undefined || options.signal?.aborted) return send(method, path, accept, options);
    const started = Date.now();
    const me = Symbol("call");
    try {
      for (let attempt = 0; ; attempt++) {
        if (offline()) {
          if (!safeToRepeat) throw new ApiError(0, "OFFLINE", "You are offline. Nothing was lost. Please try again when you are back online.", defaultRequestId());
          waiting.add(me);
          setConnection("offline");
          await new Promise<void>((resolve) => {
            const done = () => { window.removeEventListener("online", done); clearTimeout(timer); resolve(); };
            const timer = setTimeout(done, 5000);
            window.addEventListener("online", done, { once: true });
          });
          if (Date.now() - started >= totalMs) throw new ApiError(0, "OFFLINE", "You are offline. Nothing was lost. Please try again when you are back online.", defaultRequestId());
          continue;
        }
        let result: { response: Response; requestId: string } | undefined;
        let failure: ApiError | undefined;
        try {
          result = await send(method, path, accept, options);
        } catch (e) {
          if (!(e instanceof ApiError) || e.code !== "NETWORK_ERROR") throw e;
          failure = e;
        }
        const busy = result ? BUSY.has(result.response.status) : true;
        if (!busy) return result!;
        const wait = pauseMs(attempt);
        if (!safeToRepeat || Date.now() - started + wait >= totalMs) {
          if (result) return result;
          throw failure!;
        }
        waiting.add(me);
        setConnection("waking");
        await new Promise((r) => setTimeout(r, wait));
      }
    } finally {
      waiting.delete(me);
      if (waiting.size === 0) setConnection("ok");
    }
  }

  return {
    async request(method, path, options = {}) {
      const { response, requestId } = await sendPatiently(method, path, "application/json", options);
      if (response.status === 204) return undefined;
      if (!response.ok) return failure(response, requestId);
      try {
        return await response.json();
      } catch {
        throw new ApiError(response.status, "UNEXPECTED_RESPONSE", "The service sent an unreadable response.", requestId);
      }
    },
    async requestBlob(method, path, options = {}) {
      const { response, requestId } = await sendPatiently(method, path, "application/pdf", options);
      if (!response.ok) return failure(response, requestId);
      return response.blob();
    },
  };
}
