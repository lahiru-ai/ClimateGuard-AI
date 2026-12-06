"use client";

import React, { useMemo, useState } from "react";
import type { HourlyWeatherPoint } from "@/lib/types";
import {
  formatColomboTime,
  formatMetric,
  formatWindDirection,
} from "@/lib/weather-explorer-utils";

export function HourlyForecastChartAndList({
  hourly,
}: {
  hourly: HourlyWeatherPoint[];
}) {
  const [activeIdx, setActiveIdx] = useState<number>(0);

  const chartData = useMemo(() => {
    const temps = hourly
      .map((h) => h.temperature_c)
      .filter((v): v is number => v !== null && !Number.isNaN(v));
    const rains = hourly
      .map((h) => h.rain_mm)
      .filter((v): v is number => v !== null && !Number.isNaN(v));

    const minTemp = temps.length > 0 ? Math.floor(Math.min(...temps) - 1) : 15;
    const maxTemp = temps.length > 0 ? Math.ceil(Math.max(...temps) + 1) : 35;
    const tempSpan = Math.max(1, maxTemp - minTemp);
    const maxRain = rains.length > 0 ? Math.max(5, ...rains) : 5;

    return { minTemp, maxTemp, tempSpan, maxRain };
  }, [hourly]);

  if (hourly.length === 0) {
    return (
      <div className="rounded-lg border border-dashed border-slate-700 bg-navy-950/60 p-6 text-center text-xs text-slate-400">
        No hourly forecast periods were returned for this location.
      </div>
    );
  }

  const width = 680;
  const height = 190;
  const padX = 28;
  const padY = 22;
  const plotW = width - padX * 2;
  const plotH = height - padY * 2;
  const stepX = hourly.length > 1 ? plotW / (hourly.length - 1) : plotW;

  // Build SVG polyline segments only across consecutive non-null temperature points
  const tempSegments: string[] = [];
  let currentSeg: string[] = [];
  hourly.forEach((pt, idx) => {
    if (pt.temperature_c === null || Number.isNaN(pt.temperature_c)) {
      if (currentSeg.length > 0) {
        tempSegments.push(currentSeg.join(" "));
        currentSeg = [];
      }
      return;
    }
    const x = padX + idx * stepX;
    const y =
      padY +
      plotH -
      ((pt.temperature_c - chartData.minTemp) / chartData.tempSpan) * plotH;
    currentSeg.push(`${x.toFixed(1)},${y.toFixed(1)}`);
  });
  if (currentSeg.length > 0) {
    tempSegments.push(currentSeg.join(" "));
  }

  const selectedHour = hourly[Math.min(activeIdx, hourly.length - 1)];

  return (
    <div className="space-y-4">
      {/* Selected Hour Quick Inspector */}
      {selectedHour && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-800 bg-navy-950/80 px-3.5 py-2.5 text-xs">
          <div className="flex items-center gap-2">
            <span className="rounded bg-sky-500/15 px-2 py-0.5 font-mono font-semibold text-sky-300">
              {formatColomboTime(selectedHour.timestamp)} IST
            </span>
            <span className="font-medium text-slate-200">
              {selectedHour.weather_condition || "Condition unavailable"}
            </span>
          </div>
          <div className="flex flex-wrap items-center gap-4 text-slate-300">
            <span>
              Temp:{" "}
              <strong className="text-white">
                {formatMetric(selectedHour.temperature_c, "°C")}
              </strong>
            </span>
            <span>
              Rain:{" "}
              <strong className="text-sky-300">
                {formatMetric(selectedHour.rain_mm, "mm")}
              </strong>
            </span>
            <span>
              Prob:{" "}
              <strong className="text-indigo-300">
                {formatMetric(selectedHour.precipitation_probability_pct, "%", 0)}
              </strong>
            </span>
            <span>
              Wind:{" "}
              <strong className="text-slate-100">
                {formatMetric(selectedHour.wind_speed_kmh, "km/h")}
              </strong>
            </span>
          </div>
        </div>
      )}

      {/* Dual-series SVG Chart (Temperature Line + Rain Bars) */}
      <div className="overflow-x-auto rounded-lg border border-slate-800 bg-navy-950/70 p-3">
        <div className="mb-2 flex items-center justify-between text-[11px] text-slate-400">
          <span>24-Hour Model Forecast Trend (Asia/Colombo)</span>
          <div className="flex items-center gap-4">
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2 w-3 rounded-sm bg-amber-400" />
              Temp (°C)
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2.5 w-2 rounded-sm bg-sky-500/70" />
              Rain (mm)
            </span>
          </div>
        </div>

        <svg
          viewBox={`0 0 ${width} ${height}`}
          className="h-44 w-full min-w-[540px]"
          role="img"
          aria-label="24-hour temperature and rainfall forecast chart"
        >
          {/* Baseline */}
          <line
            x1={padX}
            y1={padY + plotH}
            x2={width - padX}
            y2={padY + plotH}
            stroke="#334155"
            strokeWidth="1"
          />

          {/* Rain bars (only rendered when rain_mm is non-null) */}
          {hourly.map((pt, idx) => {
            if (pt.rain_mm === null || Number.isNaN(pt.rain_mm)) return null;
            const barW = Math.max(6, Math.min(16, stepX * 0.55));
            const x = padX + idx * stepX - barW / 2;
            const barH = Math.max(
              pt.rain_mm > 0 ? 2 : 0,
              (pt.rain_mm / chartData.maxRain) * (plotH * 0.55)
            );
            const y = padY + plotH - barH;
            return (
              <rect
                key={`rain-${pt.timestamp}`}
                x={x}
                y={y}
                width={barW}
                height={barH}
                rx={2}
                fill={idx === activeIdx ? "#38bdf8" : "#0284c7"}
                opacity={idx === activeIdx ? 0.95 : 0.6}
                className="cursor-pointer"
                onClick={() => setActiveIdx(idx)}
              />
            );
          })}

          {/* Temperature polyline */}
          {tempSegments.map((pts, idx) => (
            <polyline
              key={`seg-${idx}`}
              fill="none"
              stroke="#fbbf24"
              strokeWidth="2.2"
              strokeLinecap="round"
              strokeLinejoin="round"
              points={pts}
            />
          ))}

          {/* Interactive points & X-axis labels every 3 hours */}
          {hourly.map((pt, idx) => {
            const x = padX + idx * stepX;
            const y =
              pt.temperature_c !== null && !Number.isNaN(pt.temperature_c)
                ? padY +
                  plotH -
                  ((pt.temperature_c - chartData.minTemp) /
                    chartData.tempSpan) *
                    plotH
                : null;

            return (
              <g
                key={`pt-${pt.timestamp}`}
                className="cursor-pointer"
                onClick={() => setActiveIdx(idx)}
              >
                {y !== null && (
                  <circle
                    cx={x}
                    cy={y}
                    r={idx === activeIdx ? 4.5 : 2.5}
                    fill={idx === activeIdx ? "#fde68a" : "#fbbf24"}
                    stroke="#0f172a"
                    strokeWidth="1"
                  />
                )}
                {idx % 3 === 0 && (
                  <text
                    x={x}
                    y={height - 4}
                    textAnchor="middle"
                    fill="#94a3b8"
                    fontSize="10"
                  >
                    {formatColomboTime(pt.timestamp)}
                  </text>
                )}
              </g>
            );
          })}
        </svg>
      </div>

      {/* Compact Scrollable Hourly List */}
      <div className="max-h-80 overflow-auto rounded-lg border border-slate-800">
        <table className="w-full border-collapse text-left text-xs">
          <thead className="sticky top-0 bg-navy-900 text-[11px] uppercase tracking-wider text-slate-400">
            <tr className="border-b border-slate-800">
              <th className="px-3 py-2">Time (IST)</th>
              <th className="px-3 py-2">Condition</th>
              <th className="px-3 py-2">Temp</th>
              <th className="px-3 py-2">Rain</th>
              <th className="px-3 py-2">Precip Prob</th>
              <th className="px-3 py-2">Wind</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/70 bg-navy-950/50">
            {hourly.map((pt, idx) => (
              <tr
                key={pt.timestamp}
                onClick={() => setActiveIdx(idx)}
                className={`cursor-pointer transition-colors hover:bg-slate-800/50 ${
                  idx === activeIdx ? "bg-sky-950/40" : ""
                }`}
              >
                <td className="whitespace-nowrap px-3 py-2 font-mono text-slate-200">
                  {formatColomboTime(pt.timestamp)}
                </td>
                <td className="px-3 py-2 text-slate-300">
                  {pt.weather_condition || "Unavailable"}
                </td>
                <td className="whitespace-nowrap px-3 py-2 font-medium text-amber-300">
                  {formatMetric(pt.temperature_c, "°C")}
                </td>
                <td className="whitespace-nowrap px-3 py-2 text-sky-300">
                  {formatMetric(pt.rain_mm, "mm")}
                </td>
                <td className="whitespace-nowrap px-3 py-2 text-indigo-300">
                  {formatMetric(pt.precipitation_probability_pct, "%", 0)}
                </td>
                <td className="whitespace-nowrap px-3 py-2 text-slate-300">
                  {pt.wind_speed_kmh !== null
                    ? `${formatMetric(pt.wind_speed_kmh, "km/h")} ${
                        pt.wind_direction_deg !== null
                          ? `· ${formatWindDirection(pt.wind_direction_deg)}`
                          : ""
                      }`
                    : "Unavailable"}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
