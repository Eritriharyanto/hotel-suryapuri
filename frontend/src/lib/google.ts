import { config } from "./config";

const KEY = "hotel_google_oauth";

function b64url(bytes: ArrayBuffer | Uint8Array): string {
  const arr = bytes instanceof Uint8Array ? bytes : new Uint8Array(bytes);
  let s = "";
  arr.forEach((b) => (s += String.fromCharCode(b)));
  return btoa(s).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}
const rand = (n: number) => b64url(crypto.getRandomValues(new Uint8Array(n)));

export const googleEnabled = () => Boolean(config.googleClientId && config.googleRedirectUri);

/** Authorization Code + PKCE. Client secret TIDAK ada di frontend: penukaran code dilakukan backend. */
export async function startGoogleLogin(next: string) {
  const verifier = rand(48); // 64 karakter
  const state = rand(16);
  const nonce = rand(16);
  const challenge = b64url(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(verifier)));
  sessionStorage.setItem(KEY, JSON.stringify({ verifier, state, nonce, next }));
  const q = new URLSearchParams({
    client_id: config.googleClientId, redirect_uri: config.googleRedirectUri, response_type: "code",
    scope: "openid email profile", code_challenge: challenge, code_challenge_method: "S256", state, nonce, prompt: "select_account",
  });
  window.location.assign(`https://accounts.google.com/o/oauth2/v2/auth?${q}`);
}

export function takeGoogleSession(): { verifier: string; state: string; nonce: string; next: string } | null {
  try {
    const raw = sessionStorage.getItem(KEY);
    sessionStorage.removeItem(KEY); // sekali pakai
    return raw ? JSON.parse(raw) : null;
  } catch { return null; }
}

/** Hanya path internal; mencegah open redirect lewat ?next= */
export function safeNext(next: string | null | undefined): string {
  return next && next.startsWith("/") && !next.startsWith("//") && !next.includes("\\") ? next : "/";
}
