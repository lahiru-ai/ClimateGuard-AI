"use client";

import React, { memo, useEffect, useRef, useState } from "react";
import { CloudOff } from "lucide-react";
import {
  getWeatherAnimationSpec,
  type WeatherConditionKey,
} from "@/lib/weather-condition-mapper";

export type WeatherAnimationSize = "xs" | "sm" | "md" | "lg" | "xl" | number;
export type WeatherAnimationVariant = "auto" | "lottie" | "css";

export interface WeatherAnimationProps {
  condition?: string | null;
  weatherCode?: number | null;
  temperature?: number | null;
  size?: WeatherAnimationSize;
  animated?: boolean;
  variant?: WeatherAnimationVariant;
  className?: string;
}

const SIZE_PX: Record<Exclude<WeatherAnimationSize, number>, number> = {
  xs: 20,
  sm: 28,
  md: 40,
  lg: 56,
  xl: 72,
};

// Module-level cache prevents duplicate network fetches for identical Lottie assets
const lottieJsonCache = new Map<string, Promise<unknown>>();

function fetchLottieJson(assetPath: string): Promise<unknown> {
  const existing = lottieJsonCache.get(assetPath);
  if (existing) return existing;

  const promise = fetch(assetPath)
    .then((res) => {
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      return res.json();
    })
    .catch(() => {
      lottieJsonCache.delete(assetPath);
      return null;
    });

  lottieJsonCache.set(assetPath, promise);
  return promise;
}

function CssWeatherFallback({
  conditionKey,
  animated,
  px,
}: {
  conditionKey: WeatherConditionKey;
  animated: boolean;
  px: number;
}) {
  const anim = animated;

  switch (conditionKey) {
    case "clear_sky":
    case "mainly_clear":
      return (
        <svg viewBox="0 0 48 48" width={px} height={px} aria-hidden="true" fill="none">
          <g
            className={anim ? "cg-sun-spin" : undefined}
            stroke="#F4A340"
            strokeWidth="2.4"
            strokeLinecap="round"
          >
            <line x1="24" y1="5" x2="24" y2="10" />
            <line x1="24" y1="38" x2="24" y2="43" />
            <line x1="5" y1="24" x2="10" y2="24" />
            <line x1="38" y1="24" x2="43" y2="24" />
            {conditionKey === "clear_sky" && (
              <>
                <line x1="10.6" y1="10.6" x2="14" y2="14" />
                <line x1="34" y1="34" x2="37.4" y2="37.4" />
                <line x1="37.4" y1="10.6" x2="34" y2="14" />
                <line x1="14" y1="34" x2="10.6" y2="37.4" />
              </>
            )}
          </g>
          <circle
            cx="24"
            cy="24"
            r="9"
            fill="#FBBF24"
            stroke="#F4A340"
            strokeWidth="1.5"
          />
        </svg>
      );

    case "partly_cloudy":
      return (
        <svg viewBox="0 0 48 48" width={px} height={px} aria-hidden="true" fill="none">
          <circle cx="17" cy="17" r="6.5" fill="#FBBF24" />
          <path
            d="M15 33h19a6.5 6.5 0 0 0 1-12.9A9.5 9.5 0 0 0 16.8 18 7 7 0 0 0 15 33Z"
            className={anim ? "cg-cloud-drift" : undefined}
            fill="rgba(203, 213, 225, 0.85)"
            stroke="#94A3B8"
            strokeWidth="2"
            strokeLinejoin="round"
          />
        </svg>
      );

    case "cloudy":
    case "overcast": {
      const isOvercast = conditionKey === "overcast";
      return (
        <svg viewBox="0 0 48 48" width={px} height={px} aria-hidden="true" fill="none">
          {isOvercast && (
            <path
              d="M11 23h16a5 5 0 0 0 .8-9.9A7.5 7.5 0 0 0 12.6 11a5.5 5.5 0 0 0-1.6 12Z"
              className={anim ? "cg-cloud-drift" : undefined}
              fill="rgba(100, 116, 139, 0.7)"
              stroke="#475569"
              strokeWidth="1.6"
            />
          )}
          <path
            d="M14 33h20a6.5 6.5 0 0 0 1-12.9A9.5 9.5 0 0 0 16.8 18 7 7 0 0 0 14 33Z"
            className={anim ? "cg-cloud-drift" : undefined}
            fill={isOvercast ? "rgba(71, 85, 105, 0.85)" : "rgba(148, 163, 184, 0.55)"}
            stroke={isOvercast ? "#64748B" : "#94A3B8"}
            strokeWidth="2"
            strokeLinejoin="round"
          />
        </svg>
      );
    }

    case "light_drizzle":
    case "drizzle":
    case "light_rain":
    case "moderate_rain":
    case "heavy_rain": {
      const isHeavy = conditionKey === "heavy_rain" || conditionKey === "moderate_rain";
      return (
        <svg viewBox="0 0 48 48" width={px} height={px} aria-hidden="true" fill="none">
          <path
            d="M14 27h20a7 7 0 0 0 1-13.9A10 10 0 0 0 15.8 11 7.5 7.5 0 0 0 14 27Z"
            className={anim ? "cg-cloud-drift" : undefined}
            fill="rgba(59, 130, 246, 0.25)"
            stroke="#55B9E8"
            strokeWidth="2.2"
            strokeLinejoin="round"
          />
          <line
            x1="17"
            y1="31"
            x2="15"
            y2={isHeavy ? "39" : "36"}
            className={anim ? "cg-rain-drop-1" : undefined}
            stroke="#38BDF8"
            strokeWidth="2.2"
            strokeLinecap="round"
          />
          <line
            x1="24"
            y1="31"
            x2="22"
            y2={isHeavy ? "40" : "37"}
            className={anim ? "cg-rain-drop-2" : undefined}
            stroke="#3B82F6"
            strokeWidth="2.2"
            strokeLinecap="round"
          />
          <line
            x1="31"
            y1="31"
            x2="29"
            y2={isHeavy ? "39" : "36"}
            className={anim ? "cg-rain-drop-3" : undefined}
            stroke="#38BDF8"
            strokeWidth="2.2"
            strokeLinecap="round"
          />
          {isHeavy && (
            <line
              x1="20.5"
              y1="33"
              x2="18.5"
              y2="41"
              className={anim ? "cg-rain-drop-2" : undefined}
              stroke="#55B9E8"
              strokeWidth="2"
              strokeLinecap="round"
            />
          )}
        </svg>
      );
    }

    case "thunderstorm":
    case "thunderstorm_rain":
      return (
        <svg viewBox="0 0 48 48" width={px} height={px} aria-hidden="true" fill="none">
          <path
            d="M14 27h20a7 7 0 0 0 1-13.9A10 10 0 0 0 15.8 11 7.5 7.5 0 0 0 14 27Z"
            className={anim ? "cg-cloud-drift" : undefined}
            fill="rgba(76, 29, 149, 0.45)"
            stroke="#38BDF8"
            strokeWidth="2"
            strokeLinejoin="round"
          />
          <path
            d="M25 27l-4 7h5l-3 8 8-10h-5l3-5Z"
            className={anim ? "cg-lightning" : undefined}
            fill="#FBBF24"
            stroke="#FDE68A"
            strokeWidth="1"
            strokeLinejoin="round"
          />
          {conditionKey === "thunderstorm_rain" && (
            <>
              <line
                x1="16"
                y1="31"
                x2="14"
                y2="37"
                className={anim ? "cg-rain-drop-1" : undefined}
                stroke="#38BDF8"
                strokeWidth="2"
                strokeLinecap="round"
              />
              <line
                x1="33"
                y1="31"
                x2="31"
                y2="37"
                className={anim ? "cg-rain-drop-2" : undefined}
                stroke="#38BDF8"
                strokeWidth="2"
                strokeLinecap="round"
              />
            </>
          )}
        </svg>
      );

    case "light_snow":
    case "snow":
    case "heavy_snow":
      return (
        <svg viewBox="0 0 48 48" width={px} height={px} aria-hidden="true" fill="none">
          <path
            d="M14 27h20a7 7 0 0 0 1-13.9A10 10 0 0 0 15.8 11 7.5 7.5 0 0 0 14 27Z"
            className={anim ? "cg-cloud-drift" : undefined}
            fill="rgba(226, 232, 240, 0.45)"
            stroke="#BAE6FD"
            strokeWidth="2"
          />
          <circle cx="18" cy="34" r="2" className={anim ? "cg-snow-flake" : undefined} fill="#BAE6FD" />
          <circle cx="25" cy="36" r="2" className={anim ? "cg-snow-flake" : undefined} fill="#F8FAFC" />
          <circle cx="31" cy="33" r="2" className={anim ? "cg-snow-flake" : undefined} fill="#BAE6FD" />
        </svg>
      );

    case "fog":
    case "mist":
    case "haze":
      return (
        <svg viewBox="0 0 48 48" width={px} height={px} aria-hidden="true" fill="none">
          <line
            x1="10"
            y1="17"
            x2="34"
            y2="17"
            className={anim ? "cg-cloud-drift" : undefined}
            stroke="#9CA3AF"
            strokeWidth="2.8"
            strokeLinecap="round"
          />
          <line
            x1="14"
            y1="24"
            x2="38"
            y2="24"
            className={anim ? "cg-cloud-drift" : undefined}
            stroke="#CBD5E1"
            strokeWidth="2.8"
            strokeLinecap="round"
          />
          <line
            x1="10"
            y1="31"
            x2="32"
            y2="31"
            className={anim ? "cg-cloud-drift" : undefined}
            stroke="#9CA3AF"
            strokeWidth="2.8"
            strokeLinecap="round"
          />
        </svg>
      );

    case "windy":
      return (
        <svg viewBox="0 0 48 48" width={px} height={px} aria-hidden="true" fill="none">
          <path
            d="M8 19h22a4 4 0 1 0-4-4"
            className={anim ? "cg-wind-line" : undefined}
            stroke="#55B9E8"
            strokeWidth="2.4"
            strokeLinecap="round"
          />
          <path
            d="M10 26h26a4 4 0 1 1-4 4"
            className={anim ? "cg-wind-line" : undefined}
            stroke="#94A3B8"
            strokeWidth="2.4"
            strokeLinecap="round"
          />
          <path
            d="M12 33h14"
            className={anim ? "cg-wind-line" : undefined}
            stroke="#2E9D70"
            strokeWidth="2.2"
            strokeLinecap="round"
          />
        </svg>
      );

    case "dust":
      return (
        <svg viewBox="0 0 48 48" width={px} height={px} aria-hidden="true" fill="none">
          <path
            d="M8 24h22"
            className={anim ? "cg-wind-line" : undefined}
            stroke="#F4A340"
            strokeWidth="2.2"
            strokeLinecap="round"
          />
          <circle cx="16" cy="17" r="2" className={anim ? "cg-dust-dot" : undefined} fill="#F4A340" />
          <circle cx="28" cy="19" r="1.8" className={anim ? "cg-dust-dot" : undefined} fill="#D97706" />
          <circle cx="22" cy="31" r="2" className={anim ? "cg-dust-dot" : undefined} fill="#FCD34D" />
          <circle cx="34" cy="29" r="1.8" className={anim ? "cg-dust-dot" : undefined} fill="#F4A340" />
        </svg>
      );

    default:
      return (
        <CloudOff
          style={{ width: px * 0.75, height: px * 0.75 }}
          className="text-slate-400"
          aria-hidden="true"
        />
      );
  }
}

export const WeatherAnimation = memo(function WeatherAnimation({
  condition,
  weatherCode,
  temperature,
  size = "md",
  animated = true,
  variant = "auto",
  className = "",
}: WeatherAnimationProps) {
  const px = typeof size === "number" ? size : SIZE_PX[size];
  const spec = getWeatherAnimationSpec(condition, weatherCode);
  const containerRef = useRef<HTMLDivElement>(null);
  const [lottieReady, setLottieReady] = useState(false);
  const [lottieFailed, setLottieFailed] = useState(false);

  const shouldUseLottie =
    animated &&
    variant !== "css" &&
    Boolean(spec.lottieAsset) &&
    (variant === "lottie" || px >= 24);

  useEffect(() => {
    if (!shouldUseLottie || !spec.lottieAsset || !containerRef.current) {
      setLottieReady(false);
      return;
    }

    if (
      typeof window !== "undefined" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches
    ) {
      setLottieReady(false);
      return;
    }

    let cancelled = false;
    let animInstance: {
      destroy: () => void;
      play: () => void;
      pause: () => void;
    } | null = null;
    let observer: IntersectionObserver | null = null;

    setLottieReady(false);
    setLottieFailed(false);

    Promise.all([import("lottie-web"), fetchLottieJson(spec.lottieAsset)])
      .then(([lottieMod, json]) => {
        if (cancelled || !containerRef.current || !json) {
          if (!json && !cancelled) setLottieFailed(true);
          return;
        }
        const lottie = lottieMod.default;
        containerRef.current.innerHTML = "";
        const anim = lottie.loadAnimation({
          container: containerRef.current,
          renderer: "svg",
          loop: true,
          autoplay: true,
          animationData: json,
        });
        animInstance = anim;
        setLottieReady(true);

        if (typeof IntersectionObserver !== "undefined" && containerRef.current) {
          observer = new IntersectionObserver(
            (entries) => {
              const entry = entries[0];
              if (!entry) return;
              if (entry.isIntersecting) {
                anim.play();
              } else {
                anim.pause();
              }
            },
            { threshold: 0.1 }
          );
          observer.observe(containerRef.current);
        }
      })
      .catch(() => {
        if (!cancelled) {
          setLottieFailed(true);
          setLottieReady(false);
        }
      });

    return () => {
      cancelled = true;
      observer?.disconnect();
      animInstance?.destroy();
    };
  }, [shouldUseLottie, spec.lottieAsset]);

  const titleText =
    temperature !== null && temperature !== undefined
      ? `${spec.label} (${temperature.toFixed(1)}°C)`
      : spec.label;

  return (
    <div
      className={`relative inline-flex shrink-0 items-center justify-center transition-opacity duration-200 ${className}`}
      style={{ width: px, height: px }}
      title={titleText}
      aria-label={titleText}
      role="img"
      data-condition-key={spec.key}
    >
      {/* CSS/SVG Fallback always renders immediately until Lottie mounts, or permanently on error/reduced-motion */}
      {(!lottieReady || lottieFailed) && (
        <CssWeatherFallback
          conditionKey={spec.key}
          animated={animated}
          px={px}
        />
      )}
      {shouldUseLottie && !lottieFailed && (
        <div
          ref={containerRef}
          className={`h-full w-full ${lottieReady ? "block" : "hidden"}`}
          aria-hidden="true"
        />
      )}
    </div>
  );
});
