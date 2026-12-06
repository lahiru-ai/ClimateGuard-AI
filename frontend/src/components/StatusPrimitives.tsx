"use client";

import React from "react";
import {
  AlertOctagon,
  AlertTriangle,
  CheckCircle2,
  HelpCircle,
  Info,
  ShieldAlert,
  Sparkles,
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
      className={`cg-animate-enter rounded-2xl border border-slate-200/80 bg-white p-5 shadow-card transition-shadow duration-200 hover:shadow-card-hover dark:border-slate-800/80 dark:bg-navy-900 ${className}`}
    >
      <div className="mb-4 flex flex-wrap items-start justify-between gap-2">
        <div>
          <h2 className="text-sm font-semibold tracking-tight text-forest-900 dark:text-slate-100">
            {title}
          </h2>
          {subtitle && (
            <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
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

export function RiskBadge({ category }: { category: string }) {
  const norm = category.toLowerCase();
  let cls =
    "bg-slate-100 text-slate-700 border-slate-300 dark:bg-slate-800 dark:text-slate-300 dark:border-slate-700";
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
    "bg-slate-100 text-slate-700 border-slate-300 dark:bg-slate-800 dark:text-slate-300 dark:border-slate-700";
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
    <div className="rounded-xl border border-dashed border-slate-300 bg-softbg/80 p-5 text-center dark:border-slate-700 dark:bg-navy-950/60">
      <div className="mx-auto mb-2.5 flex h-9 w-9 items-center justify-center rounded-full bg-forest-50 text-climate-600 dark:bg-forest-900/40 dark:text-skytech-400">
        <Info className="h-4 w-4" aria-hidden="true" />
      </div>
      <p className="text-xs font-semibold text-slate-800 dark:text-slate-200">
        {title}
      </p>
      <p className="mx-auto mt-1 max-w-md text-xs leading-relaxed text-slate-500 dark:text-slate-400">
        {message}
      </p>
      {action && <div className="mt-3">{action}</div>}
    </div>
  );
}

export function ApiErrorBanner({
  title = "Backend API Unavailable",
  message,
}: {
  title?: string;
  message: string;
}) {
  return (
    <div
      role="alert"
      className="flex items-start gap-3 rounded-2xl border border-rose-200 bg-rose-50/90 p-4 text-rose-900 shadow-sm dark:border-rose-900/70 dark:bg-rose-950/40 dark:text-rose-200"
    >
      <AlertTriangle
        className="mt-0.5 h-5 w-5 shrink-0 text-danger"
        aria-hidden="true"
      />
      <div className="text-xs leading-relaxed">
        <p className="font-semibold">{title}</p>
        <p className="mt-0.5 opacity-90">{message}</p>
      </div>
    </div>
  );
}

export function PrototypeDisclaimerBanner({ text }: { text?: string }) {
  return (
    <div className="flex items-start gap-3 rounded-2xl border border-amber-200/90 bg-amber-50/70 px-4 py-3 text-xs text-amber-950 dark:border-amber-900/60 dark:bg-amber-950/25 dark:text-amber-200">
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
