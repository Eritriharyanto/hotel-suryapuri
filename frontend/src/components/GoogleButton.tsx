"use client";

import { useState } from "react";
import { googleEnabled, startGoogleLogin } from "@/lib/google";
import { Button } from "./ui";

export function GoogleButton({ next }: { next: string }) {
  const [busy, setBusy] = useState(false);
  if (!googleEnabled()) return null;
  return (
    <>
      <div className="flex items-center gap-3 text-sm text-slate"><span className="h-px flex-1 bg-mist" />atau<span className="h-px flex-1 bg-mist" /></div>
      <Button type="button" variant="quiet" className="w-full" loading={busy} onClick={() => { setBusy(true); void startGoogleLogin(next); }}>
        Lanjutkan dengan Google
      </Button>
    </>
  );
}
