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
  formatColomboDateTime,
  formatColomboTime,
  formatMetric,
  formatWindDirection,
} from "@/lib/weather-explorer-utils";

function StatusPill({
  status,
  isCached,
}: {
  status: "available" | "stale" | "unavailable";
  isCached?: boolean;
}) {
  if (status === "unavailable") {
    return (
      <span className="rounded border border-rose-500/40 bg-rose-500/10 px-1.5 py-0.5 text-[10px] font-medium text-rose-300">
        Unavailable
      </span>
    );
  }
  if (status === "stale") {
    return (
      <span className="rounded border border-amber-500/40 bg-amber-500/10 px-1.5 py-0.5 text-[10px] font-medium text-amber-300">
        Stale Cache
      </span>
    );
  }
  return (
    <span className="rounded border border-sky-500/30 bg-sky-500/10 px-1.5 py-0.5 text-[10px] font-medium text-sky-300">
      {isCached ? "Model Forecast (Cached)" : "Model Forecast"}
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
                className={`flex w-52 shrink-0 flex-col justify-between rounded-xl border p-3 text-left transition-all ${
                  isSelected
                    ? "border-yellow-400/70 bg-slate-800/90 ring-1 ring-yellow-400/40"
                    : "border-slate-800 bg-navy-950/70 hover:border-slate-700 hover:bg-slate-900/80"
                }`}
              >
                <div className="space-y-1.5">
                  <div className="flex items-center justify-between gap-2">
                    <span className="rounded bg-slate-800 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-slate-200">
                      #{cp.checkpoint_index + 1}
                    </span>
                    <StatusPill
                      status={cp.forecast_availability_status}
                      isCached={cp.cache?.is_cached}
                    />
                  </div>
                  <p className="truncate text-xs font-semibold text-white">
                    {cp.label}
                  </p>
                  <p className="text-[11px] text-slate-400">
                    ETA {formatColomboTime(cp.estimated_arrival_timestamp)} IST ·{" "}
                    {cp.distance_from_origin_km.toFixed(1)} km
                  </p>
                </div>

                {w ? (
                  <div className="mt-3 grid grid-cols-2 gap-1.5 border-t border-slate-800/80 pt-2 text-[11px]">
                    <span className="font-medium text-amber-300">
                      {formatMetric(w.temperature_c, "°C")}
                    </span>
                    <span className="text-right text-sky-300">
                      {formatMetric(w.rain_mm, "mm")}
                    </span>
                    <span className="text-indigo-300">
                      Prob {formatMetric(w.precipitation_probability_pct, "%", 0)}
                    </span>
                    <span className="text-right text-emerald-300">
                      {formatMetric(w.wind_speed_kmh, "km/h", 0)}
                    </span>
                  </div>
                ) : (
                  <div className="mt-3 border-t border-slate-800/80 pt-2 text-[11px] text-rose-300">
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
        <div className="rounded-xl border border-slate-800 bg-navy-950/80 p-4">
          <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-800 pb-3">
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <span className="rounded bg-yellow-400/15 px-2 py-0.5 font-mono text-xs font-semibold text-yellow-300">
                  Checkpoint #{active.checkpoint_index + 1}
                </span>
                <h3 className="text-sm font-semibold text-white">
                  {active.label}
                </h3>
                <StatusPill
                  status={active.forecast_availability_status}
                  isCached={active.cache?.is_cached}
                />
              </div>
              <p className="mt-1 font-mono text-[11px] text-slate-400">
                {active.latitude.toFixed(4)}°N, {active.longitude.toFixed(4)}°E
                {" · "}
                {active.distance_from_origin_km.toFixed(1)} km from origin
                {" · "}
                +{active.estimated_elapsed_minutes.toFixed(0)} min
              </p>
            </div>

            <div className="space-y-0.5 text-right text-[11px]">
              <p className="text-slate-300">
                <Clock className="mr-1 inline h-3 w-3 text-sky-400" />
                Est. Arrival:{" "}
                <strong className="text-white">
                  {formatColomboDateTime(active.estimated_arrival_timestamp)}
                </strong>
              </p>
              <p className="text-slate-400">
                Forecast Hour Used:{" "}
                <span className="text-slate-200">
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
            <div className="mt-3 flex items-center gap-2 rounded-lg border border-amber-500/30 bg-amber-950/25 px-3 py-2 text-xs text-amber-200">
              <AlertTriangle className="h-4 w-4 shrink-0 text-amber-400" />
              <span>
                {active.availability_reason ||
                  "Showing stale cached forecast due to upstream unavailability."}
              </span>
            </div>
          )}

          {!active.weather ? (
            <div className="mt-4 rounded-lg border border-dashed border-slate-700 p-5 text-center text-xs text-slate-400">
              {active.availability_reason ||
                "No model forecast is available for this checkpoint's estimated arrival time."}
            </div>
          ) : (
            <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
              <DetailCell
                icon={<Sun className="h-3.5 w-3.5 text-amber-400" />}
                label="Temperature"
                value={formatMetric(active.weather.temperature_c, "°C")}
              />
              <DetailCell
                icon={<Gauge className="h-3.5 w-3.5 text-orange-400" />}
                label="Feels Like"
                value={formatMetric(active.weather.apparent_temperature_c, "°C")}
              />
              <DetailCell
                icon={<Droplets className="h-3.5 w-3.5 text-sky-400" />}
                label="Humidity"
                value={formatMetric(active.weather.relative_humidity_pct, "%", 0)}
              />
              <DetailCell
                icon={<CloudRain className="h-3.5 w-3.5 text-sky-300" />}
                label="Rainfall / Total Precip"
                value={`${formatMetric(active.weather.rain_mm, "mm")} / ${formatMetric(
                  active.weather.precipitation_mm,
                  "mm"
                )}`}
              />
              <DetailCell
                icon={<CloudRain className="h-3.5 w-3.5 text-indigo-400" />}
                label="Precip Probability"
                value={formatMetric(
                  active.weather.precipitation_probability_pct,
                  "%",
                  0
                )}
              />
              <DetailCell
                icon={<Wind className="h-3.5 w-3.5 text-emerald-400" />}
                label="Wind Speed & Gusts"
                value={`${formatMetric(
                  active.weather.wind_speed_kmh,
                  "km/h"
                )} (gusts ${formatMetric(active.weather.wind_gusts_kmh, "km/h")})`}
              />
              <DetailCell
                icon={<Compass className="h-3.5 w-3.5 text-slate-300" />}
                label="Wind Direction"
                value={formatWindDirection(active.weather.wind_direction_deg)}
              />
              <DetailCell
                icon={<Cloud className="h-3.5 w-3.5 text-slate-300" />}
                label="Condition / Cloud"
                value={`${
                  active.weather.weather_condition || "Unavailable"
                } (${formatMetric(active.weather.cloud_cover_pct, "%", 0)})`}
              />
              <DetailCell
                icon={<Eye className="h-3.5 w-3.5 text-slate-300" />}
                label="Visibility"
                value={formatMetric(active.weather.visibility_m, "m", 0)}
              />
              <DetailCell
                icon={<Sun className="h-3.5 w-3.5 text-yellow-400" />}
                label="UV Index"
                value={formatMetric(active.weather.uv_index, "", 1)}
              />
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
    <div className="rounded-lg border border-slate-800/90 bg-navy-900/70 p-2.5">
      <div className="flex items-center gap-1.5 text-[11px] text-slate-400">
        {icon}
        <span>{label}</span>
      </div>
      <p className="mt-1 text-xs font-semibold text-slate-100">{value}</p>
    </div>
  );
}
