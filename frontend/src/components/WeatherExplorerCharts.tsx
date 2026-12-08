"use client";

import React, { useId, useMemo, useState } from "react";
import {
  CloudRain,
  Droplets,
  HelpCircle,
  LayoutGrid,
  Table2,
  Thermometer,
  Wind,
} from "lucide-react";
import type { HourlyWeatherPoint } from "@/lib/types";
import {
  describePrecipProbability,
  formatColomboTime,
  formatMetric,
  formatWindDirection,
} from "@/lib/weather-explorer-utils";
import { WeatherAnimation } from "@/components/WeatherAnimation";
import { useExperience } from "@/components/ExperienceContext";
import { AiExplainButton } from "@/components/AiExplainButton";

type ChartMode = "overview" | "precip" | "wind" | "humidity";
type HourlyViewMode = "cards" | "table";

function buildSmoothSvgPath(points: Array<{ x: number; y: number }>): string {
  if (points.length === 0) return "";
  if (points.length === 1) return `M ${points[0].x.toFixed(1)} ${points[0].y.toFixed(1)}`;

  let d = `M ${points[0].x.toFixed(1)} ${points[0].y.toFixed(1)}`;
  for (let i = 0; i < points.length - 1; i++) {
    const p0 = points[i];
    const p1 = points[i + 1];
    const cx = ((p0.x + p1.x) / 2).toFixed(1);
    d += ` C ${cx} ${p0.y.toFixed(1)}, ${cx} ${p1.y.toFixed(1)}, ${p1.x.toFixed(1)} ${p1.y.toFixed(1)}`;
  }
  return d;
}

export function HourlyForecastChartAndList({
  hourly,
}: {
  hourly: HourlyWeatherPoint[];
}) {
  const { viewMode: experienceView } = useExperience();
  const [activeIdx, setActiveIdx] = useState<number>(0);
  const [chartMode, setChartMode] = useState<ChartMode>("overview");
  const [viewMode, setViewMode] = useState<HourlyViewMode>("cards");
  const [showChartExplain, setShowChartExplain] = useState(false);
  const tableCaptionId = useId();

  const stats = useMemo(() => {
    const temps = hourly
      .map((h) => h.temperature_c)
      .filter((v): v is number => v !== null && !Number.isNaN(v));
    const rains = hourly
      .map((h) => h.rain_mm)
      .filter((v): v is number => v !== null && !Number.isNaN(v));
    const winds = hourly
      .flatMap((h) => [h.wind_speed_kmh, h.wind_gusts_kmh])
      .filter((v): v is number => v !== null && !Number.isNaN(v));

    const minTemp = temps.length > 0 ? Math.floor(Math.min(...temps) - 1) : 18;
    const maxTemp = temps.length > 0 ? Math.ceil(Math.max(...temps) + 1) : 34;
    const tempSpan = Math.max(1, maxTemp - minTemp);
    const maxRain = rains.length > 0 ? Math.max(5, Math.ceil(Math.max(...rains))) : 5;
    const maxWind = winds.length > 0 ? Math.max(20, Math.ceil(Math.max(...winds) / 5) * 5) : 30;

    return { minTemp, maxTemp, tempSpan, maxRain, maxWind };
  }, [hourly]);

  if (hourly.length === 0) {
    return (
      <div className="rounded-2xl border border-dashed border-slate-300 bg-softbg p-6 text-center text-xs text-slate-500 dark:border-slate-700 dark:bg-navy-900/60 dark:text-ink-secondary">
        No hourly forecast periods were returned for this location.
      </div>
    );
  }

  const width = 740;
  const height = 220;
  const padL = 42;
  const padR = 24;
  const padT = 22;
  const padB = 30;
  const plotW = width - padL - padR;
  const plotH = height - padT - padB;
  const stepX = hourly.length > 1 ? plotW / (hourly.length - 1) : plotW;

  const toX = (idx: number) => padL + idx * stepX;

  const tempPoints: Array<{ x: number; y: number; idx: number }> = [];
  const probPoints: Array<{ x: number; y: number; idx: number }> = [];
  const windPoints: Array<{ x: number; y: number; idx: number }> = [];
  const gustPoints: Array<{ x: number; y: number; idx: number }> = [];
  const humidityPoints: Array<{ x: number; y: number; idx: number }> = [];
  const cloudPoints: Array<{ x: number; y: number; idx: number }> = [];

  hourly.forEach((pt, idx) => {
    const x = toX(idx);
    if (pt.temperature_c !== null && !Number.isNaN(pt.temperature_c)) {
      const y =
        padT +
        plotH -
        ((pt.temperature_c - stats.minTemp) / stats.tempSpan) * plotH;
      tempPoints.push({ x, y, idx });
    }
    if (
      pt.precipitation_probability_pct !== null &&
      !Number.isNaN(pt.precipitation_probability_pct)
    ) {
      const y =
        padT + plotH - (Math.min(100, Math.max(0, pt.precipitation_probability_pct)) / 100) * plotH;
      probPoints.push({ x, y, idx });
    }
    if (pt.wind_speed_kmh !== null && !Number.isNaN(pt.wind_speed_kmh)) {
      const y = padT + plotH - (pt.wind_speed_kmh / stats.maxWind) * plotH;
      windPoints.push({ x, y, idx });
    }
    if (pt.wind_gusts_kmh !== null && !Number.isNaN(pt.wind_gusts_kmh)) {
      const y = padT + plotH - (pt.wind_gusts_kmh / stats.maxWind) * plotH;
      gustPoints.push({ x, y, idx });
    }
    if (pt.relative_humidity_pct !== null && !Number.isNaN(pt.relative_humidity_pct)) {
      const y =
        padT + plotH - (Math.min(100, Math.max(0, pt.relative_humidity_pct)) / 100) * plotH;
      humidityPoints.push({ x, y, idx });
    }
    if (pt.cloud_cover_pct !== null && !Number.isNaN(pt.cloud_cover_pct)) {
      const y =
        padT + plotH - (Math.min(100, Math.max(0, pt.cloud_cover_pct)) / 100) * plotH;
      cloudPoints.push({ x, y, idx });
    }
  });

  const safeIdx = Math.min(activeIdx, hourly.length - 1);
  const selectedHour = hourly[safeIdx];

  const yTicks =
    chartMode === "overview"
      ? [
          { label: `${stats.maxTemp}°`, y: padT },
          {
            label: `${Math.round((stats.minTemp + stats.maxTemp) / 2)}°`,
            y: padT + plotH / 2,
          },
          { label: `${stats.minTemp}°`, y: padT + plotH },
        ]
      : chartMode === "wind"
      ? [
          { label: `${stats.maxWind}`, y: padT },
          { label: `${Math.round(stats.maxWind / 2)}`, y: padT + plotH / 2 },
          { label: "0 km/h", y: padT + plotH },
        ]
      : [
          { label: "100%", y: padT },
          { label: "50%", y: padT + plotH / 2 },
          { label: "0%", y: padT + plotH },
        ];

  const chartTabs: Array<{
    id: ChartMode;
    label: string;
    icon: React.ReactNode;
  }> = [
    {
      id: "overview",
      label: "Temp & Rain",
      icon: <Thermometer className="h-3.5 w-3.5" aria-hidden="true" />,
    },
    {
      id: "precip",
      label: "Rain & Probability",
      icon: <CloudRain className="h-3.5 w-3.5" aria-hidden="true" />,
    },
    {
      id: "wind",
      label: "Wind & Gusts",
      icon: <Wind className="h-3.5 w-3.5" aria-hidden="true" />,
    },
    {
      id: "humidity",
      label: "Humidity & Clouds",
      icon: <Droplets className="h-3.5 w-3.5" aria-hidden="true" />,
    },
  ];

  return (
    <div className="space-y-5">
      {/* Chart Mode Switcher + Selected Hour Inspector (Detailed & Advanced Views) */}
      {experienceView !== "simple" && (
        <>
      <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
        <div
          role="tablist"
          aria-label="Weather chart views"
          className="inline-flex flex-wrap gap-1.5 rounded-xl border border-slate-200 bg-softbg p-1 dark:border-slate-800 dark:bg-navy-900"
        >
          {chartTabs.map((tab) => {
            const active = chartMode === tab.id;
            return (
              <button
                key={tab.id}
                type="button"
                role="tab"
                aria-selected={active}
                onClick={() => setChartMode(tab.id)}
                className={`inline-flex min-h-[34px] items-center gap-1.5 rounded-lg px-3 py-1 text-xs font-semibold transition-all ${
                  active
                    ? "bg-forest-900 text-white shadow-sm dark:bg-climate-500 dark:text-navy-950"
                    : "text-slate-600 hover:bg-white hover:text-slate-900 dark:text-ink-secondary dark:hover:bg-navy-800 dark:hover:text-white"
                }`}
              >
                {tab.icon}
                <span>{tab.label}</span>
              </button>
            );
          })}
        </div>

        <div className="flex items-center gap-3 text-[11px] text-slate-500 dark:text-ink-secondary">
          {chartMode === "overview" && (
            <>
              <span className="inline-flex items-center gap-1.5">
                <span className="h-2 w-3 rounded-sm bg-warn" />
                Temperature (°C)
              </span>
              <span className="inline-flex items-center gap-1.5">
                <span className="h-2.5 w-2 rounded-sm bg-skytech-500" />
                Rainfall (mm)
              </span>
            </>
          )}
          {chartMode === "precip" && (
            <>
              <span className="inline-flex items-center gap-1.5">
                <span className="h-2 w-3 rounded-sm bg-skytech-400" />
                Precip Probability (%)
              </span>
              <span className="inline-flex items-center gap-1.5">
                <span className="h-2.5 w-2 rounded-sm bg-climate-500" />
                Rainfall (mm)
              </span>
            </>
          )}
          {chartMode === "wind" && (
            <>
              <span className="inline-flex items-center gap-1.5">
                <span className="h-2 w-3 rounded-sm bg-climate-500" />
                Wind Speed (km/h)
              </span>
              <span className="inline-flex items-center gap-1.5">
                <span className="h-2 w-3 rounded-sm bg-skytech-400" />
                Wind Gusts (km/h)
              </span>
            </>
          )}
          {chartMode === "humidity" && (
            <>
              <span className="inline-flex items-center gap-1.5">
                <span className="h-2 w-3 rounded-sm bg-skytech-500" />
                Humidity (%)
              </span>
              <span className="inline-flex items-center gap-1.5">
                <span className="h-2 w-3 rounded-sm bg-slate-400" />
                Cloud Cover (%)
              </span>
            </>
          )}
        </div>
      </div>

      {/* Interactive Selected-Hour Tooltip Banner */}
      {selectedHour && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-200/90 bg-softbg/90 px-4 py-3 text-xs dark:border-slate-800 dark:bg-navy-900/90">
          <div className="flex items-center gap-3">
            <WeatherAnimation
              condition={selectedHour.weather_condition}
              weatherCode={selectedHour.weather_code}
              temperature={selectedHour.temperature_c}
              size="sm"
            />
            <div>
              <div className="flex items-center gap-2">
                <span className="rounded-md bg-skytech-500/15 px-2 py-0.5 font-mono font-semibold text-skytech-600 dark:text-skytech-300">
                  {formatColomboTime(selectedHour.timestamp)} IST
                </span>
                {safeIdx === 0 && (
                  <span className="rounded-full bg-climate-500/15 px-2 py-0.5 text-[10px] font-semibold text-climate-600 dark:text-climate-400">
                    Current Hour
                  </span>
                )}
                <span className="font-semibold text-slate-900 dark:text-white">
                  {selectedHour.weather_condition || "Condition unavailable"}
                </span>
              </div>
              <p className="mt-0.5 text-[11px] text-slate-500 dark:text-ink-secondary">
                {describePrecipProbability(selectedHour.precipitation_probability_pct)}
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-4 text-slate-600 dark:text-ink-secondary">
            <span>
              Temp:{" "}
              <strong className="text-slate-900 dark:text-white">
                {formatMetric(selectedHour.temperature_c, "°C")}
              </strong>
            </span>
            <span>
              Rain:{" "}
              <strong className="text-skytech-600 dark:text-skytech-300">
                {formatMetric(selectedHour.rain_mm, "mm")}
              </strong>
            </span>
            <span>
              Chance:{" "}
              <strong className="text-climate-600 dark:text-climate-400">
                {formatMetric(selectedHour.precipitation_probability_pct, "%", 0)}
              </strong>
            </span>
            <span>
              Wind:{" "}
              <strong className="text-slate-900 dark:text-white">
                {formatMetric(selectedHour.wind_speed_kmh, "km/h")}
              </strong>
            </span>
            <span>
              Humidity:{" "}
              <strong className="text-slate-900 dark:text-white">
                {formatMetric(selectedHour.relative_humidity_pct, "%", 0)}
              </strong>
            </span>
          </div>
        </div>
      )}

      {/* Interactive Chart Canvas */}
      <div className="overflow-x-auto rounded-2xl border border-slate-200/90 bg-slate-50/70 p-3 dark:border-slate-800 dark:bg-navy-950/70">
        <svg
          viewBox={`0 0 ${width} ${height}`}
          className="h-52 w-full min-w-[580px]"
          role="img"
          aria-label={`24-hour ${chartMode} forecast chart`}
        >
          {/* Horizontal gridlines & Y-axis labels */}
          {yTicks.map((tick, i) => (
            <g key={i}>
              <line
                x1={padL}
                y1={tick.y}
                x2={width - padR}
                y2={tick.y}
                stroke="currentColor"
                strokeDasharray={i === yTicks.length - 1 ? undefined : "3 4"}
                className="text-slate-200 dark:text-slate-800"
                strokeWidth="1"
              />
              <text
                x={padL - 8}
                y={tick.y + 3}
                textAnchor="end"
                fill="currentColor"
                className="text-slate-400 dark:text-slate-500"
                fontSize="10"
              >
                {tick.label}
              </text>
            </g>
          ))}

          {/* Active hour vertical guide */}
          <line
            x1={toX(safeIdx)}
            y1={padT}
            x2={toX(safeIdx)}
            y2={padT + plotH}
            stroke="#55B9E8"
            strokeWidth="1.2"
            strokeDasharray="3 3"
            opacity="0.7"
          />

          {/* Rain bars (Overview & Precip modes) */}
          {(chartMode === "overview" || chartMode === "precip") &&
            hourly.map((pt, idx) => {
              if (pt.rain_mm === null || Number.isNaN(pt.rain_mm)) return null;
              const barW = Math.max(7, Math.min(18, stepX * 0.55));
              const x = toX(idx) - barW / 2;
              const barH = Math.max(
                pt.rain_mm > 0 ? 3 : 0,
                (pt.rain_mm / stats.maxRain) * (plotH * 0.65)
              );
              const y = padT + plotH - barH;
              return (
                <rect
                  key={`rain-${pt.timestamp}`}
                  x={x}
                  y={y}
                  width={barW}
                  height={barH}
                  rx={3}
                  fill={
                    chartMode === "precip"
                      ? idx === safeIdx
                        ? "#65E5F5"
                        : "#168BDE"
                      : idx === safeIdx
                      ? "#65E5F5"
                      : "#36BFFF"
                  }
                  opacity={idx === safeIdx ? 0.95 : 0.62}
                  className="cursor-pointer transition-opacity"
                  onClick={() => setActiveIdx(idx)}
                  onMouseEnter={() => setActiveIdx(idx)}
                />
              );
            })}

          {/* Mode-specific smooth curves */}
          {chartMode === "overview" && tempPoints.length > 0 && (
            <path
              d={buildSmoothSvgPath(tempPoints)}
              fill="none"
              stroke="#F5B94C"
              strokeWidth="2.6"
              strokeLinecap="round"
            />
          )}

          {chartMode === "precip" && probPoints.length > 0 && (
            <path
              d={buildSmoothSvgPath(probPoints)}
              fill="none"
              stroke="#65D8E8"
              strokeWidth="2.5"
              strokeLinecap="round"
            />
          )}

          {chartMode === "wind" && (
            <>
              {gustPoints.length > 0 && (
                <path
                  d={buildSmoothSvgPath(gustPoints)}
                  fill="none"
                  stroke="#65D8E8"
                  strokeWidth="2"
                  strokeDasharray="4 3"
                  strokeLinecap="round"
                />
              )}
              {windPoints.length > 0 && (
                <path
                  d={buildSmoothSvgPath(windPoints)}
                  fill="none"
                  stroke="#24B987"
                  strokeWidth="2.6"
                  strokeLinecap="round"
                />
              )}
            </>
          )}

          {chartMode === "humidity" && (
            <>
              {cloudPoints.length > 0 && (
                <path
                  d={buildSmoothSvgPath(cloudPoints)}
                  fill="none"
                  stroke="#9AADB9"
                  strokeWidth="2"
                  strokeDasharray="4 3"
                  strokeLinecap="round"
                />
              )}
              {humidityPoints.length > 0 && (
                <path
                  d={buildSmoothSvgPath(humidityPoints)}
                  fill="none"
                  stroke="#55B9E8"
                  strokeWidth="2.6"
                  strokeLinecap="round"
                />
              )}
            </>
          )}

          {/* Interactive hit targets & points */}
          {hourly.map((pt, idx) => {
            const x = toX(idx);
            const activePoint =
              chartMode === "overview"
                ? tempPoints.find((p) => p.idx === idx)
                : chartMode === "precip"
                ? probPoints.find((p) => p.idx === idx)
                : chartMode === "wind"
                ? windPoints.find((p) => p.idx === idx)
                : humidityPoints.find((p) => p.idx === idx);

            const dotColor =
              chartMode === "overview"
                ? "#F5B94C"
                : chartMode === "wind"
                ? "#24B987"
                : "#65D8E8";

            return (
              <g
                key={`pt-${pt.timestamp}`}
                className="cursor-pointer"
                onClick={() => setActiveIdx(idx)}
                onMouseEnter={() => setActiveIdx(idx)}
              >
                <rect
                  x={x - stepX / 2}
                  y={padT}
                  width={Math.max(14, stepX)}
                  height={plotH}
                  fill="transparent"
                />
                {activePoint && (
                  <circle
                    cx={activePoint.x}
                    cy={activePoint.y}
                    r={idx === safeIdx ? 5 : 2.8}
                    fill={idx === safeIdx ? "#FFFFFF" : dotColor}
                    stroke={dotColor}
                    strokeWidth={idx === safeIdx ? 2.5 : 1.5}
                  />
                )}
                {idx % 3 === 0 && (
                  <text
                    x={x}
                    y={height - 8}
                    textAnchor="middle"
                    fill="currentColor"
                    className={
                      idx === safeIdx
                        ? "font-semibold text-skytech-600 dark:text-skytech-300"
                        : "text-slate-400 dark:text-slate-500"
                    }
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

      {/* Explain This Chart Action & Plain-Language Guide */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <button
          type="button"
          onClick={() => setShowChartExplain((v) => !v)}
          aria-expanded={showChartExplain}
          className="inline-flex min-h-[34px] items-center gap-1.5 rounded-xl border border-slate-200 bg-softbg px-3 py-1.5 text-xs font-semibold text-slate-700 transition-colors hover:bg-slate-100 dark:border-borderblue dark:bg-navy-900 dark:text-ink-primary dark:hover:bg-navy-700"
        >
          <HelpCircle className="h-3.5 w-3.5 text-ocean-500 dark:text-skytech-400" aria-hidden="true" />
          <span>{showChartExplain ? "Hide chart guide" : "Explain this chart"}</span>
        </button>

        <AiExplainButton
          label="Ask AI to explain this chart"
          questionPrompt={`Explain this 24-hour ${chartMode} forecast chart in simple terms for a non-technical user.`}
          contextSummary={`Chart mode: ${chartMode}. Temperature range over next 24h: ${stats.minTemp}°C to ${stats.maxTemp}°C. Peak hourly rainfall: ${stats.maxRain} mm. Peak wind: ${stats.maxWind} km/h. Selected hour (${selectedHour ? formatColomboTime(selectedHour.timestamp) : "N/A"} IST): ${selectedHour?.weather_condition ?? "Unknown"}, Temp ${formatMetric(selectedHour?.temperature_c, "°C")}, Rain ${formatMetric(selectedHour?.rain_mm, "mm")}, Precip Prob ${formatMetric(selectedHour?.precipitation_probability_pct, "%", 0)}.`}
        />
      </div>

      {showChartExplain && (
        <div className="rounded-2xl border border-ocean-200/80 bg-ocean-50/60 p-4 text-xs leading-relaxed text-slate-700 dark:border-borderblue dark:bg-navy-900/90 dark:text-ink-secondary">
          <p className="font-bold text-slate-900 dark:text-white">
            How to read this {chartMode === "overview" ? "Temperature & Rainfall" : chartMode === "precip" ? "Rainfall & Probability" : chartMode === "wind" ? "Wind & Gusts" : "Humidity & Cloud Cover"} chart
          </p>
          <ul className="mt-2 list-disc space-y-1 pl-4">
            <li>
              <strong>Horizontal axis (X):</strong> Shows the next 24 hours in Sri Lanka local time (IST +05:30). Click or hover any point to inspect that hour.
            </li>
            <li>
              <strong>Vertical axis (Y):</strong> Shows the scale for the selected metric ({chartMode === "overview" ? `${stats.minTemp}°C to ${stats.maxTemp}°C` : chartMode === "wind" ? `0 to ${stats.maxWind} km/h` : "0% to 100%"}).
            </li>
            <li>
              <strong>What it establishes:</strong> Hourly numerical weather model estimates from Open-Meteo for this coordinate.
            </li>
            <li>
              <strong>What it does not establish:</strong> It is not a physical rain-gauge observation and does not replace official DMC or Met Department severe-weather warnings.
            </li>
          </ul>
        </div>
      )}
        </>
      )}

      {/* Hourly Forecast View Switcher (Cards Default vs Detailed Table) */}
      <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
        <div>
          <h3 className="text-xs font-semibold text-slate-900 dark:text-ink-primary">
            Hourly Breakdown
          </h3>
          <p className="text-[11px] text-slate-500 dark:text-ink-secondary">
            {experienceView === "simple"
              ? "Swipe or scroll horizontally to check each upcoming hour."
              : "Select any hour to inspect it on the chart above."}
          </p>
        </div>

        {experienceView === "advanced" && (
          <div
            role="group"
            aria-label="Hourly forecast view mode"
            className="inline-flex rounded-xl border border-slate-200 bg-softbg p-1 dark:border-borderblue dark:bg-navy-900"
          >
            <button
              type="button"
              onClick={() => setViewMode("cards")}
              aria-pressed={viewMode === "cards"}
              className={`inline-flex min-h-[32px] items-center gap-1.5 rounded-lg px-3 py-1 text-xs font-semibold transition-colors ${
                viewMode === "cards"
                  ? "bg-ocean-500 text-white shadow-sm"
                  : "text-slate-600 hover:text-slate-900 dark:text-ink-secondary dark:hover:text-white"
              }`}
            >
              <LayoutGrid className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Cards</span>
            </button>
            <button
              type="button"
              onClick={() => setViewMode("table")}
              aria-pressed={viewMode === "table"}
              className={`inline-flex min-h-[32px] items-center gap-1.5 rounded-lg px-3 py-1 text-xs font-semibold transition-colors ${
                viewMode === "table"
                  ? "bg-ocean-500 text-white shadow-sm"
                  : "text-slate-600 hover:text-slate-900 dark:text-ink-secondary dark:hover:text-white"
              }`}
            >
              <Table2 className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Detailed Table</span>
            </button>
          </div>
        )}
      </div>

      {/* Card View (Default; Table available in Advanced View) */}
      {viewMode === "cards" || experienceView !== "advanced" ? (
        <div
          className="flex snap-x snap-mandatory gap-3 overflow-x-auto pb-2 sm:grid sm:grid-cols-3 sm:overflow-visible md:grid-cols-4 lg:grid-cols-6"
          role="list"
          aria-label="24-hour forecast cards"
        >
          {hourly.map((pt, idx) => {
            const isSelected = idx === safeIdx;
            const isNow = idx === 0;
            const prob = pt.precipitation_probability_pct ?? 0;

            return (
              <button
                key={pt.timestamp}
                type="button"
                role="listitem"
                onClick={() => setActiveIdx(idx)}
                className={`group flex min-w-[138px] shrink-0 snap-start flex-col justify-between rounded-2xl border p-3.5 text-left transition-all duration-150 sm:min-w-0 ${
                  isSelected
                    ? "border-climate-500 bg-forest-50/70 shadow-card dark:border-skytech-400/70 dark:bg-navy-900 dark:shadow-glow-sky"
                    : isNow
                    ? "border-skytech-400/50 bg-sky-50/40 hover:border-skytech-400 dark:border-skytech-500/40 dark:bg-navy-900/70 dark:hover:border-skytech-400"
                    : "border-slate-200/90 bg-white hover:-translate-y-0.5 hover:border-slate-300 hover:shadow-sm dark:border-slate-800 dark:bg-navy-900/60 dark:hover:border-slate-700"
                }`}
              >
                <div className="flex items-center justify-between gap-1">
                  <span className="font-mono text-xs font-bold text-slate-800 dark:text-ink-primary">
                    {formatColomboTime(pt.timestamp)}
                  </span>
                  {isNow && (
                    <span className="rounded-full bg-climate-500/15 px-1.5 py-0.5 text-[10px] font-bold text-climate-600 dark:text-climate-400">
                      NOW
                    </span>
                  )}
                </div>

                <div className="my-2.5 flex items-center gap-2">
                  <WeatherAnimation
                    condition={pt.weather_condition}
                    weatherCode={pt.weather_code}
                    temperature={pt.temperature_c}
                    size="sm"
                  />
                  <span className="text-lg font-bold tracking-tight text-slate-900 dark:text-white">
                    {formatMetric(pt.temperature_c, "°", 0)}
                  </span>
                </div>

                <p className="line-clamp-1 text-[11px] font-medium text-slate-600 dark:text-ink-secondary">
                  {pt.weather_condition || "Unavailable"}
                </p>

                <div className="mt-2.5 space-y-1 border-t border-slate-200/70 pt-2 text-[11px] dark:border-slate-800">
                  <div className="flex items-center justify-between">
                    <span className="text-slate-500 dark:text-ink-secondary">
                      Rain prob
                    </span>
                    <span className="font-semibold text-skytech-600 dark:text-skytech-300">
                      {formatMetric(pt.precipitation_probability_pct, "%", 0)}
                    </span>
                  </div>
                  <div className="h-1 w-full overflow-hidden rounded-full bg-slate-200 dark:bg-navy-950">
                    <div
                      className="h-full rounded-full bg-skytech-500"
                      style={{ width: `${Math.min(100, Math.max(0, prob))}%` }}
                    />
                  </div>
                  <div className="flex items-center justify-between">
                    <span className="text-slate-500 dark:text-ink-secondary">
                      Rainfall
                    </span>
                    <span className="font-medium text-slate-800 dark:text-ink-primary">
                      {formatMetric(pt.rain_mm, "mm")}
                    </span>
                  </div>
                </div>
              </button>
            );
          })}
        </div>
      ) : (
        /* Detailed Table View */
        <div
          tabIndex={0}
          role="region"
          aria-labelledby={tableCaptionId}
          className="cg-table-wrapper max-h-96 rounded-2xl border border-slate-200/90 bg-white dark:border-slate-800 dark:bg-navy-900/70"
        >
          <table className="w-full border-separate border-spacing-0 text-left text-xs">
            <caption id={tableCaptionId} className="visually-hidden">
              24-hour detailed weather forecast in Asia/Colombo time
            </caption>
            <thead className="sticky top-0 z-10 bg-slate-100/95 text-[11px] uppercase tracking-wider text-slate-600 backdrop-blur-sm dark:bg-navy-950/95 dark:text-ink-secondary">
              <tr>
                <th scope="col" className="border-b border-slate-200 px-3.5 py-2.5 dark:border-slate-800">
                  Time (IST)
                </th>
                <th scope="col" className="border-b border-slate-200 px-3.5 py-2.5 dark:border-slate-800">
                  Condition
                </th>
                <th scope="col" className="border-b border-slate-200 px-3.5 py-2.5 dark:border-slate-800">
                  Temp
                </th>
                <th scope="col" className="border-b border-slate-200 px-3.5 py-2.5 dark:border-slate-800">
                  Rain
                </th>
                <th scope="col" className="border-b border-slate-200 px-3.5 py-2.5 dark:border-slate-800">
                  Precip Prob
                </th>
                <th scope="col" className="border-b border-slate-200 px-3.5 py-2.5 dark:border-slate-800">
                  Humidity
                </th>
                <th scope="col" className="border-b border-slate-200 px-3.5 py-2.5 dark:border-slate-800">
                  Wind
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800/60">
              {hourly.map((pt, idx) => (
                <tr
                  key={pt.timestamp}
                  onClick={() => setActiveIdx(idx)}
                  className={`cursor-pointer transition-colors hover:bg-forest-50/60 dark:hover:bg-navy-800/80 ${
                    idx === safeIdx
                      ? "bg-sky-50/80 dark:bg-skytech-500/10"
                      : ""
                  }`}
                >
                  <th
                    scope="row"
                    className="whitespace-nowrap px-3.5 py-2.5 font-mono font-semibold text-slate-800 dark:text-ink-primary"
                  >
                    <div className="flex items-center gap-1.5">
                      <span>{formatColomboTime(pt.timestamp)}</span>
                      {idx === 0 && (
                        <span className="rounded bg-climate-500/15 px-1.5 py-0.5 text-[9px] font-bold text-climate-600 dark:text-climate-400">
                          NOW
                        </span>
                      )}
                    </div>
                  </th>
                  <td className="px-3.5 py-2.5 text-slate-700 dark:text-ink-primary">
                    <div className="flex items-center gap-2">
                      <WeatherAnimation
                        condition={pt.weather_condition}
                        weatherCode={pt.weather_code}
                        temperature={pt.temperature_c}
                        size="xs"
                      />
                      <span className="whitespace-nowrap">
                        {pt.weather_condition || "Unavailable"}
                      </span>
                    </div>
                  </td>
                  <td className="whitespace-nowrap px-3.5 py-2.5 font-semibold text-amber-700 dark:text-warn">
                    {formatMetric(pt.temperature_c, "°C")}
                  </td>
                  <td className="whitespace-nowrap px-3.5 py-2.5 font-medium text-sky-700 dark:text-skytech-300">
                    {formatMetric(pt.rain_mm, "mm")}
                  </td>
                  <td className="whitespace-nowrap px-3.5 py-2.5 text-indigo-700 dark:text-skytech-400">
                    {formatMetric(pt.precipitation_probability_pct, "%", 0)}
                  </td>
                  <td className="whitespace-nowrap px-3.5 py-2.5 text-slate-600 dark:text-ink-secondary">
                    {formatMetric(pt.relative_humidity_pct, "%", 0)}
                  </td>
                  <td className="whitespace-nowrap px-3.5 py-2.5 text-slate-600 dark:text-ink-secondary">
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
      )}
    </div>
  );
}
