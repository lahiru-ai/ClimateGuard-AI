"use client";

import React from "react";
import {
  AlertTriangle,
  Clock,
  Cloud,
  CloudRain,
  Compass,
  Droplets,
  Eye,
  Gauge,
  Sun,
  Wind,
} from "lucide-react";
import type { JourneyCheckpointWeather } from "@/lib/types";
import {
  describePrecipProbability,
  formatColomboDateTime,
  formatColomboTime,
  formatMetric,
  formatWindDirection,
} from "@/lib/weather-explorer-utils";
import { WeatherAnimation } from "@/components/WeatherAnimation";

function StatusPill({
  status,
  isCached,
}: {
  status: "available" | "stale" | "unavailable";
  isCached?: boolean;
}) {
  if (status === "unavailable") {
    return (
      <span className="rounded-full border border-rose-300 bg-rose-50 px-2 py-0.5 text-[10px] font-semibold text-rose-700 dark:border-rose-500/40 dark:bg-rose-500/10 dark:text-rose-300">
        Unavailable
      </span>
    );
  }
  if (status === "stale") {
    return (
      <span className="rounded-full border border-amber-300 bg-amber-50 px-2 py-0.5 text-[10px] font-semibold text-amber-800 dark:border-amber-500/40 dark:bg-amber-500/10 dark:text-amber-300">
        Stale Cache
      </span>
    );
  }
  return (
    <span className="rounded-full border border-sky-300 bg-sky-50 px-2 py-0.5 text-[10px] font-semibold text-sky-700 dark:border-skytech-500/30 dark:bg-skytech-500/10 dark:text-skytech-300">
      {isCached ? "Cached Forecast" : "Model Forecast"}
    </span>
  );
}

export function JourneyTimelineAndCards({
  checkpoints,
  selectedCheckpointIndex,
  onSelectCheckpoint,
}: {
  checkpoints: JourneyCheckpointWeather[];
  selectedCheckpointIndex: number | null;
  onSelectCheckpoint: (idx: number) => void;
}) {
  const active =
    checkpoints.find((c) => c.checkpoint_index === selectedCheckpointIndex) ||
    checkpoints[0] ||
    null;

  return (
    <div className="space-y-5">
      {/* Chronological Timeline Strip */}
      <div className="overflow-x-auto pb-2">
        <div className="flex min-w-max items-stretch gap-3">
          {checkpoints.map((cp) => {
            const isSelected = cp.checkpoint_index === active?.checkpoint_index;
            const w = cp.weather;
            return (
              <button
                key={`tl-${cp.checkpoint_index}`}
                type="button"
                onClick={() => onSelectCheckpoint(cp.checkpoint_index)}
                className={`flex w-56 shrink-0 flex-col justify-between rounded-2xl border p-3.5 text-left transition-all ${
                  isSelected
                    ? "border-climate-500 bg-forest-50/70 shadow-card ring-1 ring-climate-500/30 dark:border-skytech-400/80 dark:bg-navy-900 dark:ring-skytech-400/30"
                    : "border-slate-200/90 bg-white hover:-translate-y-0.5 hover:border-slate-300 hover:shadow-sm dark:border-slate-800 dark:bg-navy-900/70 dark:hover:border-slate-700"
                }`}
              >
                <div className="space-y-1.5">
                  <div className="flex items-center justify-between gap-2">
                    <span className="rounded-md bg-slate-100 px-1.5 py-0.5 font-mono text-[10px] font-bold text-slate-700 dark:bg-navy-800 dark:text-ink-primary">
                      #{cp.checkpoint_index + 1}
                    </span>
                    <StatusPill
                      status={cp.forecast_availability_status}
                      isCached={cp.cache?.is_cached}
                    />
                  </div>
                  <p className="truncate text-xs font-bold text-slate-900 dark:text-white">
                    {cp.label}
                  </p>
                  <p className="text-[11px] text-slate-500 dark:text-ink-secondary">
                    ETA {formatColomboTime(cp.estimated_arrival_timestamp)} IST ·{" "}
                    {cp.distance_from_origin_km.toFixed(1)} km
                  </p>
                </div>

                {w ? (
                  <div className="mt-3 space-y-2 border-t border-slate-200/80 pt-2.5 text-[11px] dark:border-slate-800/80">
                    <div className="flex items-center gap-2">
                      <WeatherAnimation
                        condition={w.weather_condition}
                        weatherCode={w.weather_code}
                        temperature={w.temperature_c}
                        size="sm"
                      />
                      <span className="truncate font-medium text-slate-700 dark:text-ink-primary">
                        {w.weather_condition || "Condition unavailable"}
                      </span>
                    </div>
                    <div className="grid grid-cols-2 gap-1.5">
                      <span className="font-semibold text-amber-600 dark:text-warn">
                        {formatMetric(w.temperature_c, "°C")}
                      </span>
                      <span className="text-right font-semibold text-skytech-600 dark:text-skytech-300">
                        {formatMetric(w.rain_mm, "mm")}
                      </span>
                      <span className="text-indigo-600 dark:text-skytech-400">
                        Prob {formatMetric(w.precipitation_probability_pct, "%", 0)}
                      </span>
                      <span className="text-right text-climate-600 dark:text-climate-400">
                        {formatMetric(w.wind_speed_kmh, "km/h", 0)}
                      </span>
                    </div>
                  </div>
                ) : (
                  <div className="mt-3 border-t border-slate-200/80 pt-2 text-[11px] text-rose-600 dark:border-slate-800/80 dark:text-rose-300">
                    Forecast unavailable
                  </div>
                )}
              </button>
            );
          })}
        </div>
      </div>

      {/* Selected Checkpoint Detail Inspector */}
      {active && (
        <div className="rounded-2xl border border-slate-200/90 bg-softbg/70 p-4 dark:border-slate-800 dark:bg-navy-900/80 sm:p-5">
          <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-200/80 pb-3.5 dark:border-slate-800">
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <span className="rounded-lg bg-climate-500/15 px-2 py-0.5 font-mono text-xs font-bold text-climate-600 dark:text-climate-400">
                  Checkpoint #{active.checkpoint_index + 1}
                </span>
                <h3 className="text-sm font-bold text-slate-900 dark:text-white">
                  {active.label}
                </h3>
                <StatusPill
                  status={active.forecast_availability_status}
                  isCached={active.cache?.is_cached}
                />
              </div>
              <p className="mt-1 font-mono text-[11px] text-slate-500 dark:text-ink-secondary">
                {active.latitude.toFixed(4)}°N, {active.longitude.toFixed(4)}°E
                {" · "}
                {active.distance_from_origin_km.toFixed(1)} km from origin
                {" · "}
                +{active.estimated_elapsed_minutes.toFixed(0)} min
              </p>
            </div>

            <div className="space-y-0.5 text-right text-[11px]">
              <p className="text-slate-600 dark:text-ink-secondary">
                <Clock className="mr-1 inline h-3 w-3 text-skytech-500" aria-hidden="true" />
                Est. Arrival:{" "}
                <strong className="text-slate-900 dark:text-white">
                  {formatColomboDateTime(active.estimated_arrival_timestamp)}
                </strong>
              </p>
              <p className="text-slate-500 dark:text-ink-secondary">
                Forecast Hour Used:{" "}
                <span className="font-medium text-slate-800 dark:text-ink-primary">
                  {active.forecast_timestamp_used
                    ? `${formatColomboDateTime(active.forecast_timestamp_used)} (offset ${
                        active.forecast_time_offset_minutes !== null
                          ? `${active.forecast_time_offset_minutes > 0 ? "+" : ""}${active.forecast_time_offset_minutes}m`
                          : "N/A"
                      })`
                    : "Unavailable"}
                </span>
              </p>
            </div>
          </div>

          {active.forecast_availability_status === "stale" && (
            <div className="mt-3 flex items-center gap-2 rounded-xl border border-amber-300 bg-amber-50 px-3 py-2 text-xs text-amber-900 dark:border-amber-500/30 dark:bg-amber-950/25 dark:text-amber-200">
              <AlertTriangle className="h-4 w-4 shrink-0 text-warn" aria-hidden="true" />
              <span>
                {active.availability_reason ||
                  "Showing stale cached forecast due to upstream unavailability."}
              </span>
            </div>
          )}

          {!active.weather ? (
            <div className="mt-4 rounded-xl border border-dashed border-slate-300 p-5 text-center text-xs text-slate-500 dark:border-slate-700 dark:text-ink-secondary">
              {active.availability_reason ||
                "No model forecast is available for this checkpoint's estimated arrival time."}
            </div>
          ) : (
            <div className="mt-4 space-y-3">
              <p className="text-xs font-medium text-slate-600 dark:text-ink-secondary">
                {describePrecipProbability(active.weather.precipitation_probability_pct)}
              </p>
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
                <DetailCell
                  icon={<Sun className="h-3.5 w-3.5 text-warn" aria-hidden="true" />}
                  label="Temperature"
                  value={formatMetric(active.weather.temperature_c, "°C")}
                />
                <DetailCell
                  icon={<Gauge className="h-3.5 w-3.5 text-orange-500" aria-hidden="true" />}
                  label="Feels Like"
                  value={formatMetric(active.weather.apparent_temperature_c, "°C")}
                />
                <DetailCell
                  icon={<Droplets className="h-3.5 w-3.5 text-skytech-500" aria-hidden="true" />}
                  label="Humidity"
                  value={formatMetric(active.weather.relative_humidity_pct, "%", 0)}
                />
                <DetailCell
                  icon={<CloudRain className="h-3.5 w-3.5 text-skytech-400" aria-hidden="true" />}
                  label="Rainfall / Total"
                  value={`${formatMetric(active.weather.rain_mm, "mm")} / ${formatMetric(
                    active.weather.precipitation_mm,
                    "mm"
                  )}`}
                />
                <DetailCell
                  icon={<CloudRain className="h-3.5 w-3.5 text-indigo-500" aria-hidden="true" />}
                  label="Precip Probability"
                  value={formatMetric(
                    active.weather.precipitation_probability_pct,
                    "%",
                    0
                  )}
                />
                <DetailCell
                  icon={<Wind className="h-3.5 w-3.5 text-climate-500" aria-hidden="true" />}
                  label="Wind & Gusts"
                  value={`${formatMetric(
                    active.weather.wind_speed_kmh,
                    "km/h"
                  )} (${formatMetric(active.weather.wind_gusts_kmh, "km/h")})`}
                />
                <DetailCell
                  icon={<Compass className="h-3.5 w-3.5 text-slate-400" aria-hidden="true" />}
                  label="Wind Direction"
                  value={formatWindDirection(active.weather.wind_direction_deg)}
                />
                <DetailCell
                  icon={<Cloud className="h-3.5 w-3.5 text-slate-400" aria-hidden="true" />}
                  label="Condition / Cloud"
                  value={`${
                    active.weather.weather_condition || "Unavailable"
                  } (${formatMetric(active.weather.cloud_cover_pct, "%", 0)})`}
                />
                <DetailCell
                  icon={<Eye className="h-3.5 w-3.5 text-skytech-400" aria-hidden="true" />}
                  label="Visibility"
                  value={formatMetric(active.weather.visibility_m, "m", 0)}
                />
                <DetailCell
                  icon={<Sun className="h-3.5 w-3.5 text-amber-500" aria-hidden="true" />}
                  label="UV Index"
                  value={formatMetric(active.weather.uv_index, "", 1)}
                />
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

function DetailCell({
  icon,
  label,
  value,
}: {
  icon: React.ReactNode;
  label: string;
  value: string;
}) {
  return (
    <div className="rounded-xl border border-slate-200/90 bg-white p-3 dark:border-slate-800/90 dark:bg-navy-950/70">
      <div className="flex items-center gap-1.5 text-[11px] font-medium text-slate-500 dark:text-ink-secondary">
        {icon}
        <span>{label}</span>
      </div>
      <p className="mt-1 text-xs font-bold text-slate-900 dark:text-ink-primary">
        {value}
      </p>
    </div>
  );
}
