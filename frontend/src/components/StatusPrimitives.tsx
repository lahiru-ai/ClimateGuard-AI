"use client";

import React, { useEffect, useId, useRef, useState } from "react";
import {
  AlertOctagon,
  AlertTriangle,
  CheckCircle2,
  HelpCircle,
  Info,
  ShieldAlert,
  Sparkles,
  X,
} from "lucide-react";

export function SectionCard({
  title,
  subtitle,
  rightSlot,
  children,
  className = "",
}: {
  title: string;
  subtitle?: string;
  rightSlot?: React.ReactNode;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <section
      className={`cg-animate-enter rounded-2xl border border-slate-200/90 bg-white p-5 shadow-card transition-shadow duration-200 hover:shadow-card-hover dark:border-borderblue dark:bg-navy-800 ${className}`}
    >
      <div className="mb-4 flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0">
          <h2 className="text-sm font-semibold tracking-tight text-slate-900 dark:text-ink-primary">
            {title}
          </h2>
          {subtitle && (
            <p className="mt-0.5 text-xs leading-relaxed text-slate-500 dark:text-ink-secondary">
              {subtitle}
            </p>
          )}
        </div>
        {rightSlot}
      </div>
      {children}
    </section>
  );
}

export function PageIntroBanner({
  icon,
  eyebrow,
  title,
  description,
  actions,
}: {
  icon: React.ReactNode;
  eyebrow: string;
  title: string;
  description: string;
  actions?: React.ReactNode;
}) {
  return (
    <section className="cg-animate-enter relative overflow-hidden rounded-2xl border border-ocean-200/80 bg-gradient-to-br from-[#0B2239] via-[#0B1B2A] to-[#071421] p-5 text-white shadow-card dark:border-borderblue sm:p-6">
      <div
        className="pointer-events-none absolute -right-12 -top-12 h-48 w-48 rounded-full bg-ocean-500/20 blur-3xl"
        aria-hidden="true"
      />
      <div
        className="pointer-events-none absolute -bottom-16 left-1/3 h-40 w-40 rounded-full bg-skytech-400/15 blur-3xl"
        aria-hidden="true"
      />
      <div className="relative z-10 flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
        <div className="max-w-2xl space-y-2">
          <div className="inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/10 px-3 py-1 text-[11px] font-semibold tracking-wide text-skytech-300 backdrop-blur-sm">
            {icon}
            <span>{eyebrow}</span>
          </div>
          <h2 className="text-lg font-bold tracking-tight text-white sm:text-xl">
            {title}
          </h2>
          <p className="text-xs leading-relaxed text-slate-200 sm:text-sm">
            {description}
          </p>
        </div>
        {actions && <div className="flex flex-wrap items-center gap-2.5">{actions}</div>}
      </div>
    </section>
  );
}

export function SkeletonCard({
  lines = 3,
  className = "",
}: {
  lines?: number;
  className?: string;
}) {
  return (
    <div
      aria-busy="true"
      aria-label="Loading content"
      className={`animate-pulse rounded-2xl border border-slate-200/80 bg-white p-5 dark:border-slate-800/80 dark:bg-navy-800 ${className}`}
    >
      <div className="h-4 w-1/3 rounded-md bg-slate-200 dark:bg-navy-700" />
      <div className="mt-2 h-3 w-1/2 rounded-md bg-slate-100 dark:bg-navy-900" />
      <div className="mt-4 space-y-2.5">
        {Array.from({ length: lines }).map((_, idx) => (
          <div
            key={idx}
            className="h-3 rounded-md bg-slate-100 dark:bg-navy-900"
            style={{ width: `${92 - idx * 12}%` }}
          />
        ))}
      </div>
    </div>
  );
}

export function InfoToggletip({
  label,
  content,
}: {
  label: string;
  content: string;
}) {
  const [open, setOpen] = useState(false);
  const tipId = useId();
  const wrapRef = useRef<HTMLSpanElement>(null);

  useEffect(() => {
    if (!open) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") setOpen(false);
    };
    const onPointerDown = (e: PointerEvent) => {
      if (wrapRef.current && !wrapRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    document.addEventListener("keydown", onKeyDown);
    document.addEventListener("pointerdown", onPointerDown);
    return () => {
      document.removeEventListener("keydown", onKeyDown);
      document.removeEventListener("pointerdown", onPointerDown);
    };
  }, [open]);

  return (
    <span ref={wrapRef} className="relative inline-flex items-center">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        aria-expanded={open}
        aria-controls={tipId}
        aria-label={`More information about ${label}`}
        className="inline-flex h-5 w-5 items-center justify-center rounded-full text-slate-400 transition-colors hover:bg-slate-200/70 hover:text-slate-700 dark:text-ink-secondary dark:hover:bg-navy-700 dark:hover:text-white"
      >
        <HelpCircle className="h-3.5 w-3.5" aria-hidden="true" />
      </button>
      {open && (
        <span
          id={tipId}
          role="tooltip"
          className="absolute bottom-full left-1/2 z-50 mb-2 w-60 -translate-x-1/2 rounded-xl border border-slate-200 bg-white p-3 text-left text-[11px] font-normal leading-relaxed text-slate-700 shadow-xl dark:border-slate-700 dark:bg-navy-900 dark:text-ink-primary"
        >
          {content}
        </span>
      )}
    </span>
  );
}

export function ConfirmDialog({
  open,
  title,
  message,
  confirmLabel = "Confirm",
  cancelLabel = "Cancel",
  tone = "danger",
  onConfirm,
  onCancel,
}: {
  open: boolean;
  title: string;
  message: string;
  confirmLabel?: string;
  cancelLabel?: string;
  tone?: "danger" | "primary";
  onConfirm: () => void;
  onCancel: () => void;
}) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const titleId = useId();

  useEffect(() => {
    const dlg = dialogRef.current;
    if (!dlg) return;
    if (open && !dlg.open) {
      dlg.showModal();
    } else if (!open && dlg.open) {
      dlg.close();
    }
  }, [open]);

  return (
    <dialog
      ref={dialogRef}
      aria-labelledby={titleId}
      onCancel={(e) => {
        e.preventDefault();
        onCancel();
      }}
      className="cg-dialog w-full max-w-md rounded-2xl border border-slate-200 bg-white p-5 text-slate-900 shadow-2xl dark:border-slate-700 dark:bg-navy-800 dark:text-ink-primary"
    >
      <div className="flex items-start justify-between gap-3">
        <h3 id={titleId} className="text-sm font-bold tracking-tight">
          {title}
        </h3>
        <button
          type="button"
          onClick={onCancel}
          aria-label="Close dialog"
          className="inline-flex h-8 w-8 items-center justify-center rounded-lg text-slate-400 hover:bg-slate-100 hover:text-slate-700 dark:hover:bg-navy-700 dark:hover:text-white"
        >
          <X className="h-4 w-4" aria-hidden="true" />
        </button>
      </div>
      <p className="mt-2 text-xs leading-relaxed text-slate-600 dark:text-ink-secondary">
        {message}
      </p>
      <div className="mt-5 flex items-center justify-end gap-2.5">
        <button
          type="button"
          onClick={onCancel}
          className="min-h-[38px] rounded-xl border border-slate-300 bg-white px-4 py-1.5 text-xs font-semibold text-slate-700 transition-colors hover:bg-slate-50 dark:border-slate-700 dark:bg-navy-900 dark:text-ink-primary dark:hover:bg-navy-700"
        >
          {cancelLabel}
        </button>
        <button
          type="button"
          onClick={onConfirm}
          className={`min-h-[38px] rounded-xl px-4 py-1.5 text-xs font-semibold text-white transition-colors ${
            tone === "danger"
              ? "bg-danger hover:bg-rose-600"
              : "bg-climate-500 hover:bg-climate-600"
          }`}
        >
          {confirmLabel}
        </button>
      </div>
    </dialog>
  );
}

export function RiskBadge({ category }: { category: string }) {
  const norm = category.toLowerCase();
  let cls =
    "bg-slate-100 text-slate-700 border-slate-300 dark:bg-navy-900 dark:text-ink-secondary dark:border-slate-700";
  let Icon = HelpCircle;

  if (norm === "low") {
    cls =
      "bg-emerald-50 text-emerald-800 border-emerald-200 dark:bg-emerald-950/50 dark:text-emerald-300 dark:border-emerald-800";
    Icon = CheckCircle2;
  } else if (norm === "moderate") {
    cls =
      "bg-sky-50 text-sky-800 border-sky-200 dark:bg-sky-950/50 dark:text-sky-300 dark:border-sky-800";
    Icon = Info;
  } else if (norm === "elevated") {
    cls =
      "bg-amber-50 text-amber-900 border-amber-300 dark:bg-amber-950/50 dark:text-amber-300 dark:border-amber-800";
    Icon = AlertTriangle;
  } else if (norm === "high") {
    cls =
      "bg-rose-50 text-rose-800 border-rose-300 dark:bg-rose-950/50 dark:text-rose-300 dark:border-rose-800";
    Icon = AlertOctagon;
  }

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-semibold ${cls}`}
    >
      <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      <span>{category}</span>
    </span>
  );
}

export function EvidenceBadge({ quality }: { quality: string }) {
  const norm = quality.toLowerCase();
  let cls =
    "bg-slate-100 text-slate-700 border-slate-300 dark:bg-navy-900 dark:text-ink-secondary dark:border-slate-700";
  let Icon = Info;

  if (norm === "high") {
    cls =
      "bg-emerald-50 text-emerald-800 border-emerald-200 dark:bg-emerald-950/50 dark:text-emerald-300 dark:border-emerald-800";
    Icon = CheckCircle2;
  } else if (norm === "moderate") {
    cls =
      "bg-sky-50 text-sky-800 border-sky-200 dark:bg-sky-950/50 dark:text-sky-300 dark:border-sky-800";
    Icon = Sparkles;
  } else if (norm === "low") {
    cls =
      "bg-amber-50 text-amber-900 border-amber-300 dark:bg-amber-950/50 dark:text-amber-300 dark:border-amber-800";
    Icon = AlertTriangle;
  }

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium ${cls}`}
    >
      <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      <span>Evidence: {quality}</span>
    </span>
  );
}

export function EmptyStateCard({
  title,
  message,
  action,
}: {
  title: string;
  message: string;
  action?: React.ReactNode;
}) {
  return (
    <div className="rounded-2xl border border-dashed border-slate-300 bg-softbg/90 p-6 text-center dark:border-slate-700 dark:bg-navy-900/70">
      <div className="mx-auto mb-3 flex h-11 w-11 items-center justify-center rounded-2xl bg-forest-50 text-climate-600 shadow-sm dark:bg-climate-500/15 dark:text-skytech-400">
        <Info className="h-5 w-5" aria-hidden="true" />
      </div>
      <p className="text-sm font-semibold text-slate-800 dark:text-ink-primary">
        {title}
      </p>
      <p className="mx-auto mt-1.5 max-w-md text-xs leading-relaxed text-slate-500 dark:text-ink-secondary">
        {message}
      </p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

export function ApiErrorBanner({
  title = "Backend API Unavailable",
  message,
  onRetry,
}: {
  title?: string;
  message: string;
  onRetry?: () => void;
}) {
  return (
    <div
      role="alert"
      className="flex flex-wrap items-start justify-between gap-3 rounded-2xl border border-rose-200 bg-rose-50/90 p-4 text-rose-900 shadow-sm dark:border-rose-900/70 dark:bg-rose-950/40 dark:text-rose-200"
    >
      <div className="flex items-start gap-3">
        <AlertTriangle
          className="mt-0.5 h-5 w-5 shrink-0 text-danger"
          aria-hidden="true"
        />
        <div className="text-xs leading-relaxed">
          <p className="font-semibold">{title}</p>
          <p className="mt-0.5 opacity-90">{message}</p>
        </div>
      </div>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="min-h-[34px] rounded-xl border border-rose-300 bg-white px-3 py-1 text-xs font-semibold text-rose-700 transition-colors hover:bg-rose-100 dark:border-rose-800 dark:bg-rose-900/50 dark:text-rose-100 dark:hover:bg-rose-800/60"
        >
          Retry
        </button>
      )}
    </div>
  );
}

export function PrototypeDisclaimerBanner({ text }: { text?: string }) {
  return (
    <div className="flex items-start gap-3 rounded-2xl border border-amber-200/90 bg-amber-50/80 px-4 py-2.5 text-xs text-amber-950 dark:border-amber-900/60 dark:bg-amber-950/25 dark:text-amber-200">
      <ShieldAlert
        className="mt-0.5 h-4 w-4 shrink-0 text-warn"
        aria-hidden="true"
      />
      <div className="leading-relaxed">
        <span className="font-semibold">Research Prototype Notice: </span>
        <span>
          {text ||
            "ClimateGuard AI provides experimental computational estimates only. It does NOT replace official warnings or evacuation directives from Sri Lanka's Disaster Management Centre (DMC), National Building Research Organisation (NBRO), or Department of Meteorology."}
        </span>
      </div>
    </div>
  );
}
