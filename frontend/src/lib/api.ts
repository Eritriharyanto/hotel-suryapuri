import { config } from "./config";

export class ApiError extends Error {
  status: number;
  code: string;
  details: unknown;
  constructor(status: number, code: string, message: string, details: unknown = null) {
    super(message);
    this.status = status;
    this.code = code;
    this.details = details;
  }
  /** Pesan per-field dari validation_error: { field: "pesan pertama" } */
  get fields(): Record<string, string> {
    const out: Record<string, string> = {};
    if (this.code === "validation_error" && this.details && typeof this.details === "object") {
      for (const [k, v] of Object.entries(this.details as Record<string, unknown>)) {
        const first = Array.isArray(v) ? v[0] : v;
        if (typeof first === "string") out[k] = first;
      }
    }
    return out;
  }
}

type Method = "GET" | "POST" | "PATCH" | "PUT" | "DELETE";
interface Options {
  method?: Method;
  body?: unknown;
  query?: Record<string, string | number | boolean | undefined | null>;
  headers?: Record<string, string>;
  signal?: AbortSignal;
}

const SAFE = new Set(["GET", "HEAD", "OPTIONS"]);
let csrfToken: string | null = null;
let csrfInflight: Promise<string> | null = null;
let refreshInflight: Promise<boolean> | null = null;

async function fetchCsrf(): Promise<string> {
  if (!csrfInflight) {
    csrfInflight = fetch(`${config.apiUrl}/auth/csrf/`, { credentials: "include" })
      .then((r) => r.json())
      .then((j: { csrfToken: string }) => (csrfToken = j.csrfToken))
      .finally(() => { csrfInflight = null; });
  }
  return csrfInflight;
}

function buildUrl(path: string, query?: Options["query"]) {
  const url = new URL(`${config.apiUrl}${path}`);
  for (const [k, v] of Object.entries(query ?? {})) if (v !== undefined && v !== null && v !== "") url.searchParams.set(k, String(v));
  return url.toString();
}

async function send(path: string, opts: Options): Promise<Response> {
  const method = opts.method ?? "GET";
  const headers: Record<string, string> = { Accept: "application/json", ...opts.headers };
  const isForm = typeof FormData !== "undefined" && opts.body instanceof FormData;
  if (opts.body !== undefined && !isForm) headers["Content-Type"] = "application/json";  // FormData: browser mengisi boundary sendiri
  if (!SAFE.has(method)) headers["X-CSRFToken"] = csrfToken ?? (await fetchCsrf());
  try {
    return await fetch(buildUrl(path, opts.query), {
      method, headers, credentials: "include", signal: opts.signal,
      body: opts.body === undefined ? undefined : isForm ? (opts.body as FormData) : JSON.stringify(opts.body),
    });
  } catch (e) {
    if (e instanceof DOMException && e.name === "AbortError") throw e;
    throw new ApiError(0, "network_error", "Tidak dapat terhubung ke server. Periksa koneksi internet Anda.");
  }
}

async function refreshSession(): Promise<boolean> {
  if (!refreshInflight) {
    refreshInflight = (async () => {
      const r = await send("/auth/refresh/", { method: "POST" });
      return r.ok;
    })().finally(() => { refreshInflight = null; });
  }
  return refreshInflight;
}

export const AUTH_EXPIRED_EVENT = "hotel:auth-expired";
const NO_REFRESH = ["/auth/login/", "/auth/register/", "/auth/refresh/", "/auth/logout/", "/auth/google/", "/auth/csrf/",
  "/auth/forgot-password/", "/auth/reset-password/", "/auth/verify-email/"];

export async function api<T = unknown>(path: string, opts: Options = {}): Promise<T> {
  let res = await send(path, opts);

  if (res.status === 403 && !SAFE.has(opts.method ?? "GET")) {
    const peek = await res.clone().json().catch(() => null);
    if (peek?.message?.toString().includes("CSRF")) {  // token kedaluwarsa/rotasi: ambil baru, coba sekali lagi
      csrfToken = null;
      res = await send(path, opts);
    }
  }
  if (res.status === 401 && !NO_REFRESH.includes(path)) {
    if (await refreshSession()) res = await send(path, opts);
    else if (typeof window !== "undefined") window.dispatchEvent(new Event(AUTH_EXPIRED_EVENT));
  }

  if (res.status === 204) return undefined as T;
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    throw new ApiError(res.status, data?.code ?? "error", data?.message ?? "Terjadi kesalahan. Coba lagi.", data?.details ?? null);
  }
  return data as T;
}

export function newIdempotencyKey(): string {
  return crypto.randomUUID();
}
