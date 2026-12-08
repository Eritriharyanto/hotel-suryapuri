import { config } from "./config";

export interface SnapCallbacks {
  onSuccess?: (result: unknown) => void;
  onPending?: (result: unknown) => void;
  onError?: (result: unknown) => void;
  onClose?: () => void;
}
declare global {
  interface Window { snap?: { pay: (token: string, cb?: SnapCallbacks) => void } }
}

const SRC = {
  sandbox: "https://app.sandbox.midtrans.com/snap/snap.js",
  production: "https://app.midtrans.com/snap/snap.js",
} as const;

let loading: Promise<NonNullable<Window["snap"]>> | null = null;

/** Memuat snap.js dari Midtrans sekali saja. Hanya CLIENT key yang dipakai di browser. */
export function loadSnap(): Promise<NonNullable<Window["snap"]>> {
  if (window.snap) return Promise.resolve(window.snap);
  if (!config.midtransClientKey) return Promise.reject(new Error("NEXT_PUBLIC_MIDTRANS_CLIENT_KEY belum diisi."));
  if (!loading) {
    loading = new Promise((resolve, reject) => {
      const s = document.createElement("script");
      s.src = SRC[config.midtransEnv];
      s.async = true;
      s.setAttribute("data-client-key", config.midtransClientKey);
      s.onload = () => (window.snap ? resolve(window.snap) : reject(new Error("Snap tidak tersedia.")));
      s.onerror = () => { loading = null; s.remove(); reject(new Error("Gagal memuat jendela pembayaran. Periksa koneksi atau pemblokir iklan.")); };
      document.head.appendChild(s);
    });
  }
  return loading;
}
