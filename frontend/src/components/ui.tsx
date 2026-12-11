"use client";

import Link from "next/link";
import { forwardRef, useEffect, useId, useRef } from "react";
import type {
  ButtonHTMLAttributes,
  InputHTMLAttributes,
  ReactNode,
  SelectHTMLAttributes,
  TextareaHTMLAttributes,
} from "react";
import type { PaymentStatus, ReservationStatus } from "@/lib/types";

type Variant = "primary" | "ink" | "quiet" | "danger";
const base =
  "inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-full px-5 py-2.5 font-semibold transition-colors disabled:cursor-not-allowed disabled:opacity-55 select-none";
const variants: Record<Variant, string> = {
  primary: "bg-saffron text-ink-deep hover:bg-[#f5be57]",
  ink: "bg-ink text-white hover:bg-ink-deep",
  quiet: "bg-transparent text-ink ring-1 ring-inset ring-mist hover:bg-white",
  danger: "bg-danger text-white hover:bg-[#962b30]",
};

export function Button({
  variant = "primary",
  loading,
  children,
  className = "",
  ...rest
}: ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: Variant;
  loading?: boolean;
}) {
  return (
    <button
      {...rest}
      disabled={rest.disabled || loading}
      aria-busy={loading || undefined}
      className={`${base} ${variants[variant]} ${className}`}
    >
      {loading && <Spinner small />}
      {children}
    </button>
  );
}

export function LinkButton({
  href,
  variant = "primary",
  children,
  className = "",
}: {
  href: string;
  variant?: Variant;
  children: ReactNode;
  className?: string;
}) {
  return (
    <Link href={href} className={`${base} ${variants[variant]} ${className}`}>
      {children}
    </Link>
  );
}

export function Spinner({ small }: { small?: boolean }) {
  const s = small ? "h-4 w-4" : "h-6 w-6";
  return (
    <span
      role='status'
      aria-label='Memuat'
      className={`${s} inline-block animate-spin rounded-full border-2 border-current border-t-transparent`}
    />
  );
}

export function PageLoading({ label = "Memuat…" }: { label?: string }) {
  return (
    <div className='flex items-center justify-center gap-3 py-24 text-slate'>
      <Spinner /> <span>{label}</span>
    </div>
  );
}

const fieldBase =
  "w-full rounded-lg bg-white px-3.5 py-2.5 text-ink ring-1 ring-inset ring-mist placeholder:text-slate/70 focus:ring-2 focus:ring-ink disabled:bg-paper";

export function Field({
  label,
  error,
  hint,
  children,
}: {
  label: string;
  error?: string;
  hint?: string;
  children: (props: {
    id: string;
    "aria-invalid"?: boolean;
    "aria-describedby"?: string;
  }) => ReactNode;
}) {
  const id = useId();
  const msgId = `${id}-msg`;
  return (
    <div className='space-y-1.5'>
      <label htmlFor={id} className='block text-sm font-semibold'>
        {label}
      </label>
      {children({
        id,
        "aria-invalid": error ? true : undefined,
        "aria-describedby": error || hint ? msgId : undefined,
      })}
      {(error || hint) && (
        <p
          id={msgId}
          className={`text-sm ${error ? "text-danger" : "text-slate"}`}
        >
          {error ?? hint}
        </p>
      )}
    </div>
  );
}

export const Input = forwardRef<
  HTMLInputElement,
  InputHTMLAttributes<HTMLInputElement>
>(function Input({ className = "", ...p }, ref) {
  return <input ref={ref} {...p} className={`${fieldBase} ${className}`} />;
});
export function Select({
  className = "",
  ...p
}: SelectHTMLAttributes<HTMLSelectElement>) {
  return <select {...p} className={`${fieldBase} ${className}`} />;
}
export function Textarea({
  className = "",
  ...p
}: TextareaHTMLAttributes<HTMLTextAreaElement>) {
  return <textarea {...p} className={`${fieldBase} ${className}`} />;
}

type Tone = "error" | "success" | "info" | "warn";
const tones: Record<Tone, string> = {
  error: "bg-danger-soft text-[#7d1f24]",
  success: "bg-ok-soft text-[#124b34]",
  info: "bg-white text-ink ring-1 ring-inset ring-mist",
  warn: "bg-warn-soft text-[#6b4a07]",
};
export function Notice({
  tone = "info",
  title,
  children,
}: {
  tone?: Tone;
  title?: string;
  children?: ReactNode;
}) {
  return (
    <div
      role={tone === "error" ? "alert" : "status"}
      className={`rounded-md px-4 py-3 text-[0.95rem] ${tones[tone]}`}
    >
      {title && <p className='font-semibold'>{title}</p>}
      {children && <div className={title ? "mt-0.5" : ""}>{children}</div>}
    </div>
  );
}

const reservationLabels: Record<ReservationStatus, [string, string]> = {
  waiting_payment: ["Menunggu pembayaran", "bg-warn-soft text-[#6b4a07]"],
  confirmed: ["Terkonfirmasi", "bg-ok-soft text-[#124b34]"],
  checked_in: ["Sedang menginap", "bg-ok-soft text-[#124b34]"],
  checked_out: ["Selesai menginap", "bg-mist text-ink"],
  cancelled: ["Dibatalkan", "bg-danger-soft text-[#7d1f24]"],
  expired: ["Waktu bayar habis", "bg-mist text-slate"],
  no_show: ["Tidak datang", "bg-mist text-slate"],
};
export function ReservationBadge({ status }: { status: ReservationStatus }) {
  const [text, cls] = reservationLabels[status] ?? [status, "bg-mist"];
  return (
    <span
      className={`inline-block rounded-full px-3 py-1 text-sm font-semibold ${cls}`}
    >
      {text}
    </span>
  );
}

export const paymentLabels: Record<PaymentStatus, string> = {
  pending: "Menunggu pembayaran",
  paid: "Lunas",
  failed: "Gagal",
  expired: "Kedaluwarsa",
  refunded: "Dikembalikan",
};

export function Container({
  children,
  className = "",
}: {
  children: ReactNode;
  className?: string;
}) {
  return (
    <div className={`mx-auto w-full max-w-6xl px-5 sm:px-8 ${className}`}>
      {children}
    </div>
  );
}

export function Empty({
  title,
  children,
  action,
}: {
  title: string;
  children?: ReactNode;
  action?: ReactNode;
}) {
  return (
    <div className='rounded-lg border border-dashed border-mist px-6 py-14 text-center'>
      <p className='font-display text-xl font-bold'>{title}</p>
      {children && (
        <p className='mx-auto mt-2 max-w-md text-slate'>{children}</p>
      )}
      {action && <div className='mt-5'>{action}</div>}
    </div>
  );
}

export function Modal({
  open,
  onClose,
  title,
  children,
}: {
  open: boolean;
  onClose: () => void;
  title: string;
  children: ReactNode;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const d = ref.current;
    if (!d) return;
    if (open && !d.open) d.showModal();
    if (!open && d.open) d.close();
  }, [open]);
  return (
    <dialog
      ref={ref}
      onClose={onClose}
      onClick={(e) => {
        if (e.target === ref.current) onClose();
      }}
      className='m-auto w-[min(92vw,34rem)] rounded-lg p-0 backdrop:bg-ink-deep/60'
    >
      {open && (
        <div className='space-y-4 p-6'>
          <h2 className='text-2xl'>{title}</h2>
          {children}
        </div>
      )}
    </dialog>
  );
}

const roomTones: Record<string, [string, string]> = {
  available: ["Tersedia", "bg-ok-soft text-[#124b34]"],
  occupied: ["Terisi", "bg-ink text-white"],
  cleaning: ["Dibersihkan", "bg-saffron text-ink-deep"],
  unavailable: ["Tidak tersedia", "bg-danger-soft text-[#7d1f24]"],
};
export const roomStatusLabel = (s: string) => roomTones[s]?.[0] ?? s;
export function RoomChip({ status }: { status: string }) {
  const [text, cls] = roomTones[status] ?? [status, "bg-mist"];
  return (
    <span
      className={`inline-block rounded-full px-2.5 py-0.5 text-sm font-semibold ${cls}`}
    >
      {text}
    </span>
  );
}
