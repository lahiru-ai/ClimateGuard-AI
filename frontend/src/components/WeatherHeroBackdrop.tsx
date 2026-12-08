"use client";

import React from "react";
import { getWeatherAnimationSpec } from "@/lib/weather-condition-mapper";

export function WeatherHeroBackdrop({
  condition,
  weatherCode,
}: {
  condition?: string | null;
  weatherCode?: number | null;
  temperature?: number | null;
}) {
  const spec = getWeatherAnimationSpec(condition, weatherCode);
  const key = spec.key;

  const isSunny = key === "clear_sky" || key === "mainly_clear";
  const isPartlyCloudy = key === "partly_cloudy";
  const isCloudy = key === "cloudy" || key === "overcast";
  const isRain =
    key === "light_drizzle" ||
    key === "drizzle" ||
    key === "light_rain" ||
    key === "moderate_rain" ||
    key === "heavy_rain";
  const isStorm = key === "thunderstorm" || key === "thunderstorm_rain";
  const isFog = key === "fog" || key === "mist" || key === "haze" || key === "dust";
  const isSnow = key === "light_snow" || key === "snow" || key === "heavy_snow";

  let gradientCls =
    "from-[#0B2536] via-[#102938] to-[#142630]";
  if (isSunny) {
    gradientCls = "from-[#0E3A4A] via-[#12303F] to-[#1A2D38]";
  } else if (isPartlyCloudy) {
    gradientCls = "from-[#0F3144] via-[#122736] to-[#142630]";
  } else if (isCloudy) {
    gradientCls = "from-[#1A2833] via-[#16242E] to-[#101F29]";
  } else if (isRain) {
    gradientCls = "from-[#0C263B] via-[#102333] to-[#0E1E2B]";
  } else if (isStorm) {
    gradientCls = "from-[#171B36] via-[#142033] to-[#0E1824]";
  } else if (isFog) {
    gradientCls = "from-[#1E2B33] via-[#18252D] to-[#121F28]";
  } else if (isSnow) {
    gradientCls = "from-[#133246] via-[#142B3B] to-[#10202C]";
  }

  return (
    <div
      aria-hidden="true"
      className={`pointer-events-none absolute inset-0 overflow-hidden bg-gradient-to-br ${gradientCls}`}
    >
      {/* Ambient glow */}
      {isSunny && (
        <div className="cg-backdrop-shimmer absolute -right-16 -top-16 h-72 w-72 rounded-full bg-amber-400/20 blur-3xl" />
      )}
      {(isPartlyCloudy || isCloudy) && (
        <>
          <div className="cg-cloud-drift absolute -top-10 right-10 h-44 w-72 rounded-full bg-slate-300/10 blur-2xl" />
          <div className="cg-cloud-drift absolute bottom-0 left-1/3 h-36 w-64 rounded-full bg-skytech-400/10 blur-3xl" />
        </>
      )}
      {isRain && (
        <>
          <div className="cg-backdrop-shimmer absolute -top-10 right-12 h-56 w-56 rounded-full bg-skytech-500/15 blur-3xl" />
          <svg
            className="absolute inset-0 h-full w-full opacity-25"
            viewBox="0 0 400 200"
            preserveAspectRatio="none"
          >
            <g stroke="#65D8E8" strokeWidth="1.2" strokeLinecap="round">
              <line x1="60" y1="10" x2="54" y2="30" className="cg-rain-drop-1" />
              <line x1="120" y1="40" x2="114" y2="60" className="cg-rain-drop-2" />
              <line x1="190" y1="20" x2="184" y2="42" className="cg-rain-drop-3" />
              <line x1="260" y1="35" x2="254" y2="55" className="cg-rain-drop-1" />
              <line x1="330" y1="15" x2="324" y2="38" className="cg-rain-drop-2" />
              <line x1="90" y1="105" x2="84" y2="128" className="cg-rain-drop-3" />
              <line x1="220" y1="115" x2="214" y2="138" className="cg-rain-drop-1" />
              <line x1="310" y1="100" x2="304" y2="122" className="cg-rain-drop-2" />
            </g>
          </svg>
        </>
      )}
      {isStorm && (
        <>
          <div className="cg-lightning absolute right-16 top-6 h-48 w-48 rounded-full bg-amber-300/15 blur-3xl" />
          <div className="cg-cloud-drift absolute -left-10 bottom-0 h-44 w-72 rounded-full bg-indigo-500/15 blur-3xl" />
        </>
      )}
      {isFog && (
        <div className="cg-cloud-drift absolute inset-x-0 top-1/3 h-28 bg-gradient-to-r from-transparent via-slate-300/10 to-transparent blur-2xl" />
      )}
      {!isSunny && !isPartlyCloudy && !isCloudy && !isRain && !isStorm && !isFog && (
        <div className="cg-backdrop-shimmer absolute -right-12 -top-12 h-60 w-60 rounded-full bg-climate-500/15 blur-3xl" />
      )}
    </div>
  );
}
