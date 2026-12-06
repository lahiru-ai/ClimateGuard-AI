"use client";

import React, { useEffect, useState } from "react";
import { HelpCircle } from "lucide-react";

/**
 * AnimatedWeatherIcon renders lightweight, reduced-motion-safe SVG weather graphics
 * matched to Open-Meteo / WMO weather condition strings.
 */
export function AnimatedWeatherIcon({
  condition,
  className = "h-10 w-10",
}: {
  condition?: string | null;
  className?: string;
}) {
  const c = (condition || "").toLowerCase();

  if (c.includes("thunder") || c.includes("storm")) {
    return (
      <svg
        viewBox="0 0 48 48"
        className={className}
        aria-hidden="true"
        fill="none"
      >
        <path
          d="M14 29h20a7 7 0 0 0 1-13.9A10 10 0 0 0 15.8 13 7.5 7.5 0 0 0 14 29Z"
          className="cg-cloud-drift fill-slate-400/30 stroke-slate-300"
          strokeWidth="2.2"
          strokeLinejoin="round"
        />
        <path
          d="M25 27l-4 7h5l-3 8 8-10h-5l3-5Z"
          className="cg-lightning fill-amber-400 stroke-amber-300"
          strokeWidth="1.2"
          strokeLinejoin="round"
        />
      </svg>
    );
  }

  if (c.includes("rain") || c.includes("drizzle") || c.includes("shower")) {
    return (
      <svg
        viewBox="0 0 48 48"
        className={className}
        aria-hidden="true"
        fill="none"
      >
        <path
          d="M14 27h20a7 7 0 0 0 1-13.9A10 10 0 0 0 15.8 11 7.5 7.5 0 0 0 14 27Z"
          className="cg-cloud-drift fill-sky-400/20 stroke-skytech-500"
          strokeWidth="2.2"
          strokeLinejoin="round"
        />
        <line
          x1="17"
          y1="31"
          x2="15"
          y2="37"
          className="cg-rain-drop-1 stroke-skytech-400"
          strokeWidth="2.2"
          strokeLinecap="round"
        />
        <line
          x1="24"
          y1="31"
          x2="22"
          y2="38"
          className="cg-rain-drop-2 stroke-skytech-500"
          strokeWidth="2.2"
          strokeLinecap="round"
        />
        <line
          x1="31"
          y1="31"
          x2="29"
          y2="37"
          className="cg-rain-drop-3 stroke-skytech-400"
          strokeWidth="2.2"
          strokeLinecap="round"
        />
      </svg>
    );
  }

  if (c.includes("snow") || c.includes("ice") || c.includes("sleet")) {
    return (
      <svg
        viewBox="0 0 48 48"
        className={className}
        aria-hidden="true"
        fill="none"
      >
        <path
          d="M14 27h20a7 7 0 0 0 1-13.9A10 10 0 0 0 15.8 11 7.5 7.5 0 0 0 14 27Z"
          className="cg-cloud-drift fill-slate-200/30 stroke-slate-300"
          strokeWidth="2.2"
        />
        <circle cx="18" cy="34" r="1.8" className="cg-snow-flake fill-sky-200" />
        <circle cx="25" cy="36" r="1.8" className="cg-snow-flake fill-sky-100" />
        <circle cx="31" cy="33" r="1.8" className="cg-snow-flake fill-sky-200" />
      </svg>
    );
  }

  if (c.includes("cloud") || c.includes("overcast") || c.includes("fog") || c.includes("mist")) {
    return (
      <svg
        viewBox="0 0 48 48"
        className={className}
        aria-hidden="true"
        fill="none"
      >
        <circle
          cx="18"
          cy="18"
          r="6"
          className="fill-amber-400/80"
        />
        <path
          d="M15 32h19a6.5 6.5 0 0 0 1-12.9A9.5 9.5 0 0 0 16.8 17 7 7 0 0 0 15 32Z"
          className="cg-cloud-drift fill-slate-400/25 stroke-slate-400 dark:stroke-slate-300"
          strokeWidth="2.2"
          strokeLinejoin="round"
        />
      </svg>
    );
  }

  // Default: Clear / Sunny with rotating rays
  return (
    <svg
      viewBox="0 0 48 48"
      className={className}
      aria-hidden="true"
      fill="none"
    >
      <g className="cg-sun-spin stroke-amber-400" strokeWidth="2.2" strokeLinecap="round">
        <line x1="24" y1="5" x2="24" y2="9" />
        <line x1="24" y1="39" x2="24" y2="43" />
        <line x1="5" y1="24" x2="9" y2="24" />
        <line x1="39" y1="24" x2="43" y2="24" />
        <line x1="10.6" y1="10.6" x2="13.4" y2="13.4" />
        <line x1="34.6" y1="34.6" x2="37.4" y2="37.4" />
        <line x1="37.4" y1="10.6" x2="34.6" y2="13.4" />
        <line x1="13.4" y1="34.6" x2="10.6" y2="37.4" />
      </g>
      <circle
        cx="24"
        cy="24"
        r="8.5"
        className="fill-amber-400/90 stroke-amber-500"
        strokeWidth="1.5"
      />
    </svg>
  );
}

/**
 * AnimatedNumber smoothly interpolates numeric metrics on mount/update,
 * jumping straight to the target value when prefers-reduced-motion is set.
 */
export function AnimatedNumber({
  value,
  decimals = 1,
  suffix = "",
  prefix = "",
}: {
  value: number;
  decimals?: number;
  suffix?: string;
  prefix?: string;
}) {
  const [display, setDisplay] = useState<number>(value);

  useEffect(() => {
    if (
      typeof window !== "undefined" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches
    ) {
      setDisplay(value);
      return;
    }

    let rafId = 0;
    const duration = 500;
    const start = performance.now();
    const initial = 0;

    const step = (now: number) => {
      const t = Math.min(1, (now - start) / duration);
      const eased = 1 - Math.pow(1 - t, 3);
      setDisplay(initial + (value - initial) * eased);
      if (t < 1) {
        rafId = requestAnimationFrame(step);
      }
    };

    rafId = requestAnimationFrame(step);
    return () => cancelAnimationFrame(rafId);
  }, [value]);

  return (
    <span className="tabular-nums">
      {prefix}
      {display.toFixed(decimals)}
      {suffix}
    </span>
  );
}

/**
 * Accessible InfoTooltip for explaining technical climate terms (e.g. TWI, NBRO, NWP).
 */
export function InfoTooltip({
  label,
  description,
}: {
  label: string;
  description: string;
}) {
  const [open, setOpen] = useState(false);

  return (
    <span className="relative inline-flex items-center">
      <button
        type="button"
        onClick={() => setOpen((p) => !p)}
        onBlur={() => setOpen(false)}
        aria-expanded={open}
        aria-label={`Explain ${label}`}
        className="inline-flex h-5 w-5 items-center justify-center rounded-full text-slate-400 transition-colors hover:bg-slate-200/70 hover:text-forest-900 dark:hover:bg-slate-800 dark:hover:text-skytech-400"
      >
        <HelpCircle className="h-3.5 w-3.5" aria-hidden="true" />
      </button>
      {open && (
        <span
          role="tooltip"
          className="absolute bottom-full left-1/2 z-40 mb-2 w-64 -translate-x-1/2 rounded-xl border border-slate-200 bg-white p-3 text-left text-xs font-normal leading-relaxed text-slate-700 shadow-xl dark:border-slate-700 dark:bg-navy-800 dark:text-slate-200"
        >
          <span className="mb-1 block font-semibold text-forest-900 dark:text-skytech-400">
            {label}
          </span>
          {description}
        </span>
      )}
    </span>
  );
}

/**
 * SafeEnvironmentalImage renders an optimized lazy-loaded image with aspect-ratio
 * reservation (preventing CLS) and a graceful gradient fallback if loading fails.
 */
export function SafeEnvironmentalImage({
  src,
  alt,
  className = "",
  decorative = false,
}: {
  src: string;
  alt: string;
  className?: string;
  decorative?: boolean;
}) {
  const [failed, setFailed] = useState(false);

  if (failed) {
    return (
      <div
        aria-hidden={decorative}
        className={`bg-gradient-to-br from-forest-900 via-forest-800 to-navy-900 ${className}`}
      />
    );
  }

  return (
    <img
      src={src}
      alt={decorative ? "" : alt}
      aria-hidden={decorative || undefined}
      loading="lazy"
      decoding="async"
      onError={() => setFailed(true)}
      className={className}
    />
  );
}
