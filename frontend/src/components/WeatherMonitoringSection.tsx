"use client";

import React, { useEffect, useState } from "react";
import { CloudRain, Droplets, Sprout, Thermometer } from "lucide-react";
import { climateGuardApi, ApiClientError } from "@/lib/api-client";
import type {
  AutomaticFloodAssessmentResponse,
  AutomaticLandslideAssessmentResponse,
  WeatherBasinSummaryResponse,
  WeatherStationDetailResponse,
  WeatherStatusResponse,
} from "@/lib/types";
import {
  EmptyStateCard,
  EvidenceBadge,
  RiskBadge,
  SectionCard,
} from "@/components/StatusPrimitives";
import { AnimatedWeatherIcon, InfoTooltip } from "@/components/WeatherAnimations";

function fmtVal(val: number | null | undefined, unit: string, digits = 1): string {
  if (val === null || val === undefined || Number.isNaN(val)) {
    return "Unavailable";
  }
  return `${val.toFixed(digits)} ${unit}`;
}

function DataLabelPill({
  label,
}: {
  label:
    | "model_estimated"
    | "forecast"
    | "historical"
    | "synthetic"
    | "unavailable";
}) {
  const styles: Record<string, { text: string; cls: string }> = {
    model_estimated: {
      text: "Model-estimated weather data",
      cls: "border-sky-200 bg-sky-50 text-sky-700 dark:border-sky-800 dark:bg-sky-950/50 dark:text-sky-300",
    },
    forecast: {
      text: "Forecast data",
      cls: "border-indigo-200 bg-indigo-50 text-indigo-700 dark:border-indigo-800 dark:bg-indigo-950/50 dark:text-indigo-300",
    },
    historical: {
      text: "Historical data",
      cls: "border-slate-200 bg-slate-100 text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300",
    },
    synthetic: {
      text: "Synthetic test data",
      cls: "border-amber-200 bg-amber-50 text-amber-700 dark:border-amber-800 dark:bg-amber-950/50 dark:text-amber-300",
    },
    unavailable: {
      text: "Unavailable data",
      cls: "border-rose-200 bg-rose-50 text-rose-700 dark:border-rose-800 dark:bg-rose-950/50 dark:text-rose-300",
    },
  };
  const cfg = styles[label];
  return (
    <span
      className={`inline-flex items-center rounded-md border px-2 py-0.5 text-[11px] font-medium ${cfg.cls}`}
    >
      {cfg.text}
    </span>
  );
}

export function WeatherMonitoringSection() {
  const [summary, setSummary] = useState<WeatherBasinSummaryResponse | null>(null);
  const [status, setStatus] = useState<WeatherStatusResponse | null>(null);
  const [selectedStationId, setSelectedStationId] = useState<string>("KG-RAT");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [autoFlood, setAutoFlood] =
    useState<AutomaticFloodAssessmentResponse | null>(null);
  const [autoLandslide, setAutoLandslide] =
    useState<AutomaticLandslideAssessmentResponse | null>(null);
  const [assessingFlood, setAssessingFlood] = useState(false);
  const [assessingLandslide, setAssessingLandslide] = useState(false);
  const [assessError, setAssessError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);

    Promise.all([
      climateGuardApi.getWeatherSummary(),
      climateGuardApi.getWeatherStatus(),
    ])
      .then(([sumRes, stRes]) => {
        if (!active) return;
        setSummary(sumRes);
        setStatus(stRes);
      })
      .catch((err: unknown) => {
        if (!active) return;
        setError(
          err instanceof ApiClientError
            ? err.message
            : "Unable to load weather monitoring status from backend."
        );
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, []);

  const selectedStation: WeatherStationDetailResponse | null =
    summary?.stations.find((s) => s.station_id === selectedStationId) ||
    summary?.stations[0] ||
    null;

  async function handleAutomaticFlood() {
    setAssessingFlood(true);
    setAssessError(null);
    try {
      const res = await climateGuardApi.assessFloodAutomatic(selectedStationId);
      setAutoFlood(res);
    } catch (err: unknown) {
      setAssessError(
        err instanceof ApiClientError
          ? err.message
          : "Automatic flood assessment request failed."
      );
    } finally {
      setAssessingFlood(false);
    }
  }

  async function handleAutomaticLandslide() {
    setAssessingLandslide(true);
    setAssessError(null);
    try {
      const res = await climateGuardApi.assessLandslideAutomatic(selectedStationId);
      setAutoLandslide(res);
    } catch (err: unknown) {
      setAssessError(
        err instanceof ApiClientError
          ? err.message
          : "Automatic landslide assessment request failed."
      );
    } finally {
      setAssessingLandslide(false);
    }
  }

  return (
    <SectionCard
      title="Weather Monitoring (Open-Meteo NWP Estimates)"
      subtitle="Automated meteorological collection across 9 Kalu Ganga reference locations (NOT physical rain gauges)"
      rightSlot={
        <div className="flex flex-wrap items-center gap-1.5">
          <DataLabelPill
            label={
              summary && summary.stations_with_data > 0
                ? "model_estimated"
                : "unavailable"
            }
          />
          <DataLabelPill label="forecast" />
        </div>
      }
    >
      {loading ? (
        <div className="h-32 animate-pulse rounded-lg bg-slate-100 dark:bg-slate-800/60" />
      ) : error ? (
        <EmptyStateCard title="Weather monitoring unavailable" message={error} />
      ) : !summary || summary.stations_with_data === 0 ? (
        <div className="space-y-4">
          <EmptyStateCard
            title="No collected weather data available yet"
            message="No Open-Meteo records are currently persisted in the backend database. No fabricated weather values or charts are displayed."
          />
          {status && (
            <div className="grid gap-2 text-xs text-slate-600 dark:text-slate-300 sm:grid-cols-3">
              <div className="rounded-lg border border-slate-200 p-2.5 dark:border-slate-800">
                <span className="block text-[11px] text-slate-500">Weather Source</span>
                <span className="font-medium">{status.provider}</span>
              </div>
              <div className="rounded-lg border border-slate-200 p-2.5 dark:border-slate-800">
                <span className="block text-[11px] text-slate-500">Last Successful Collection</span>
                <span className="font-mono">
                  {status.last_successful_collection || "Never"}
                </span>
              </div>
              <div className="rounded-lg border border-slate-200 p-2.5 dark:border-slate-800">
                <span className="block text-[11px] text-slate-500">Data Freshness</span>
                <span className="font-mono uppercase">{status.data_freshness}</span>
              </div>
            </div>
          )}
        </div>
      ) : (
        <div className="space-y-5">
          {/* Status & Provenance Metadata */}
          <div className="grid gap-2.5 text-xs sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-lg border border-slate-200 p-3 dark:border-slate-800">
              <span className="block text-[11px] text-slate-500 dark:text-slate-400">
                Weather Source
              </span>
              <span className="mt-0.5 block font-medium text-slate-800 dark:text-slate-100">
                {summary.data_source}
              </span>
            </div>
            <div className="rounded-lg border border-slate-200 p-3 dark:border-slate-800">
              <span className="block text-[11px] text-slate-500 dark:text-slate-400">
                Last Successful Collection
              </span>
              <span className="mt-0.5 block font-mono text-slate-800 dark:text-slate-100">
                {summary.last_successful_collection || "Unavailable"}
              </span>
            </div>
            <div className="rounded-lg border border-slate-200 p-3 dark:border-slate-800">
              <span className="block text-[11px] text-slate-500 dark:text-slate-400">
                Data Freshness & Age
              </span>
              <span className="mt-0.5 block font-mono text-slate-800 dark:text-slate-100">
                {summary.data_freshness} (
                {summary.data_age_hours !== null
                  ? `${summary.data_age_hours.toFixed(1)}h old`
                  : "age unknown"}
                )
              </span>
            </div>
            <div className="rounded-lg border border-slate-200 p-3 dark:border-slate-800">
              <span className="block text-[11px] text-slate-500 dark:text-slate-400">
                Reference Stations Reporting
              </span>
              <span className="mt-0.5 block font-mono text-slate-800 dark:text-slate-100">
                {summary.stations_with_data} / {summary.total_stations} stations
              </span>
            </div>
          </div>

          {/* Station Selector & Selected Station Metrics */}
          {selectedStation && (
            <div className="space-y-4 rounded-2xl border border-slate-200/90 bg-softbg/70 p-4 dark:border-slate-800 dark:bg-navy-950/50">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-3">
                  <AnimatedWeatherIcon
                    condition={
                      (selectedStation.rain_1h_mm ?? 0) > 0.2
                        ? "rain"
                        : "clear"
                    }
                    className="h-10 w-10 shrink-0"
                  />
                  <div>
                    <label
                      htmlFor="weather-station-select"
                      className="block text-[11px] font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400"
                    >
                      Selected Reference Location
                    </label>
                    <select
                      id="weather-station-select"
                      value={selectedStationId}
                      onChange={(e) => setSelectedStationId(e.target.value)}
                      className="mt-1 min-h-[38px] rounded-xl border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-900 dark:border-slate-700 dark:bg-navy-900 dark:text-slate-100"
                    >
                      {summary.stations.map((st) => (
                        <option key={st.station_id} value={st.station_id}>
                          {st.station_id} — {st.station_name} ({st.district})
                        </option>
                      ))}
                    </select>
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <DataLabelPill
                    label={
                      selectedStation.data_available
                        ? "model_estimated"
                        : "unavailable"
                    }
                  />
                  <span className="font-mono text-[11px] text-slate-500 dark:text-slate-400">
                    Obs: {selectedStation.latest_observation_timestamp || "Unavailable"}
                  </span>
                </div>
              </div>

              <div className="grid gap-3 text-xs sm:grid-cols-2 lg:grid-cols-4">
                <div className="rounded-xl border border-slate-200/80 bg-white p-3 shadow-sm dark:border-slate-800 dark:bg-navy-900">
                  <div className="flex items-center justify-between">
                    <span className="text-[11px] font-medium text-slate-500 dark:text-slate-400">
                      Est. Temperature (2m)
                    </span>
                    <Thermometer className="h-4 w-4 text-warn" aria-hidden="true" />
                  </div>
                  <p className="mt-1 font-mono text-base font-bold text-slate-900 dark:text-slate-100">
                    {fmtVal(selectedStation.temperature_2m_c, "°C")}
                  </p>
                </div>
                <div className="rounded-xl border border-slate-200/80 bg-white p-3 shadow-sm dark:border-slate-800 dark:bg-navy-900">
                  <div className="flex items-center justify-between">
                    <span className="text-[11px] font-medium text-slate-500 dark:text-slate-400">
                      1h / 3h / 6h Rainfall
                    </span>
                    <CloudRain className="h-4 w-4 text-skytech-500" aria-hidden="true" />
                  </div>
                  <p className="mt-1 font-mono text-sm font-bold text-slate-900 dark:text-slate-100">
                    {fmtVal(selectedStation.rain_1h_mm, "mm")} /{" "}
                    {fmtVal(selectedStation.rain_3h_mm, "mm")} /{" "}
                    {fmtVal(selectedStation.rain_6h_mm, "mm")}
                  </p>
                </div>
                <div className="rounded-xl border border-slate-200/80 bg-white p-3 shadow-sm dark:border-slate-800 dark:bg-navy-900">
                  <div className="flex items-center justify-between">
                    <span className="text-[11px] font-medium text-slate-500 dark:text-slate-400">
                      24h / 72h Rainfall
                    </span>
                    <Droplets className="h-4 w-4 text-skytech-500" aria-hidden="true" />
                  </div>
                  <p className="mt-1 font-mono text-sm font-bold text-slate-900 dark:text-slate-100">
                    {fmtVal(selectedStation.rain_24h_mm, "mm")} /{" "}
                    {fmtVal(selectedStation.rain_72h_mm, "mm")}
                  </p>
                </div>
                <div className="rounded-xl border border-slate-200/80 bg-white p-3 shadow-sm dark:border-slate-800 dark:bg-navy-900">
                  <div className="flex items-center justify-between">
                    <span className="text-[11px] font-medium text-slate-500 dark:text-slate-400">
                      Soil Moisture (0–7 / 7–28cm)
                    </span>
                    <Sprout className="h-4 w-4 text-climate-500" aria-hidden="true" />
                  </div>
                  <p className="mt-1 font-mono text-sm font-bold text-slate-900 dark:text-slate-100">
                    {fmtVal(selectedStation.soil_moisture_0_to_7cm_pct, "%")} /{" "}
                    {fmtVal(selectedStation.soil_moisture_7_to_28cm_pct, "%")}
                  </p>
                  <p className="mt-0.5 text-[10px] text-slate-500 dark:text-slate-400">
                    {selectedStation.soil_moisture_pct_basis} (raw:{" "}
                    {selectedStation.soil_moisture_0_to_1cm !== null
                      ? `${selectedStation.soil_moisture_0_to_1cm} ${selectedStation.soil_moisture_unit_raw}`
                      : "Unavailable"}
                    )
                  </p>
                </div>
              </div>

              {/* API 7d & Missingness Strip */}
              <div className="grid gap-3 text-xs sm:grid-cols-2">
                <div className="rounded-xl border border-slate-200/80 bg-white p-3 dark:border-slate-800 dark:bg-navy-900">
                  <div className="flex items-center justify-between gap-2">
                    <span className="inline-flex items-center gap-1 text-[11px] font-medium text-slate-500 dark:text-slate-400">
                      <span>7-Day Antecedent Precipitation Index (API 7d)</span>
                      <InfoTooltip
                        label="API 7d"
                        description="Decaying weighted sum of rainfall over the past 7 days, indicating antecedent soil saturation before new rain arrives."
                      />
                    </span>
                    <DataLabelPill
                      label={
                        selectedStation.api_7d_available ? "historical" : "unavailable"
                      }
                    />
                  </div>
                  <p className="mt-0.5 font-mono text-sm font-semibold text-slate-900 dark:text-slate-100">
                    {fmtVal(selectedStation.api_7d_mm, "mm")}
                  </p>
                  <p className="mt-0.5 text-[11px] text-slate-500 dark:text-slate-400">
                    {selectedStation.api_7d_status_reason}
                  </p>
                </div>
                <div className="rounded-lg border border-slate-200 bg-white p-2.5 dark:border-slate-800 dark:bg-navy-900">
                  <span className="text-[11px] text-slate-500">
                    Station Data Quality & Missing Hours
                  </span>
                  <p className="mt-0.5 font-mono text-sm font-semibold text-slate-900 dark:text-slate-100">
                    {selectedStation.data_quality_status} ({selectedStation.history_hours_count}h history)
                  </p>
                  <p className="mt-0.5 text-[11px] text-slate-500 dark:text-slate-400">
                    Missing 24h:{" "}
                    {selectedStation.missing_hours_24h !== null
                      ? `${selectedStation.missing_hours_24h}h`
                      : "Unavailable"}{" "}
                    | Missing 72h:{" "}
                    {selectedStation.missing_hours_72h !== null
                      ? `${selectedStation.missing_hours_72h}h`
                      : "Unavailable"}
                  </p>
                </div>
              </div>

              {/* Forecast separated from past/current */}
              <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-indigo-200 bg-indigo-50/60 px-3 py-2 text-xs dark:border-indigo-900/60 dark:bg-indigo-950/30">
                <div className="flex items-center gap-2">
                  <DataLabelPill label="forecast" />
                  <span className="text-slate-700 dark:text-slate-200">
                    Next 24h Forecast Rainfall (separate from past accumulation):{" "}
                    <strong className="font-mono">
                      {fmtVal(selectedStation.forecast_next_24h_rain_mm, "mm")}
                    </strong>
                  </span>
                </div>
                <span className="font-mono text-[11px] text-slate-500 dark:text-slate-400">
                  {selectedStation.forecast_hours_count} forecast hours stored
                </span>
              </div>

              {/* Automatic Assessment Buttons */}
              <div className="flex flex-wrap items-center gap-3 pt-1">
                <button
                  type="button"
                  onClick={handleAutomaticFlood}
                  disabled={assessingFlood}
                  className="inline-flex min-h-[40px] items-center rounded-xl bg-forest-900 px-4 py-2 text-xs font-semibold text-white shadow-sm transition-colors hover:bg-forest-800 disabled:opacity-50 dark:bg-skytech-600 dark:hover:bg-skytech-500"
                >
                  {assessingFlood
                    ? "Running Automatic Flood Assessment..."
                    : "Run Automatic Flood Assessment"}
                </button>
                <button
                  type="button"
                  onClick={handleAutomaticLandslide}
                  disabled={assessingLandslide}
                  className="inline-flex min-h-[40px] items-center rounded-xl bg-climate-500 px-4 py-2 text-xs font-semibold text-white shadow-sm transition-colors hover:bg-climate-600 disabled:opacity-50"
                >
                  {assessingLandslide
                    ? "Running Automatic Landslide Assessment..."
                    : "Run Automatic Landslide Assessment"}
                </button>
              </div>

              {assessError && (
                <p className="text-xs text-rose-600 dark:text-rose-400" role="alert">
                  {assessError}
                </p>
              )}

              {(autoFlood || autoLandslide) && (
                <div className="grid gap-3 pt-2 md:grid-cols-2">
                  {autoFlood && (
                    <div className="rounded-lg border border-slate-200 bg-white p-3 text-xs dark:border-slate-800 dark:bg-navy-900">
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-semibold text-slate-900 dark:text-slate-100">
                          Automatic Flood Assessment ({autoFlood.station_id})
                        </span>
                        <RiskBadge category={autoFlood.risk_category} />
                      </div>
                      <div className="mt-2 flex flex-wrap gap-1.5">
                        <EvidenceBadge quality={autoFlood.evidence_quality} />
                        <DataLabelPill
                          label={autoFlood.is_synthetic ? "synthetic" : "model_estimated"}
                        />
                      </div>
                      <p className="mt-2 text-[11px] text-slate-600 dark:text-slate-300">
                        {autoFlood.input_basis_note}
                      </p>
                      <p className="mt-1 font-mono text-[11px] text-slate-500">
                        Calibration: {autoFlood.model_calibration_status} | Freshness:{" "}
                        {autoFlood.data_freshness}
                      </p>
                    </div>
                  )}
                  {autoLandslide && (
                    <div className="rounded-lg border border-slate-200 bg-white p-3 text-xs dark:border-slate-800 dark:bg-navy-900">
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-semibold text-slate-900 dark:text-slate-100">
                          Automatic Landslide Assessment ({autoLandslide.station_id})
                        </span>
                        <RiskBadge category={autoLandslide.risk_category} />
                      </div>
                      <div className="mt-2 flex flex-wrap gap-1.5">
                        <EvidenceBadge quality={autoLandslide.evidence_quality} />
                        <DataLabelPill
                          label={autoLandslide.is_synthetic ? "synthetic" : "model_estimated"}
                        />
                      </div>
                      <p className="mt-2 text-[11px] text-slate-600 dark:text-slate-300">
                        {autoLandslide.input_basis_note}
                      </p>
                      <p className="mt-1 font-mono text-[11px] text-slate-500">
                        Calibration: {autoLandslide.model_calibration_status} | Freshness:{" "}
                        {autoLandslide.data_freshness}
                      </p>
                    </div>
                  )}
                </div>
              )}
            </div>
          )}

          {/* All 9 Stations Overview Table */}
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-left text-xs">
              <thead>
                <tr className="border-b border-slate-200 text-[11px] text-slate-500 dark:border-slate-800 dark:text-slate-400">
                  <th className="py-2 pr-3 font-medium">Station</th>
                  <th className="py-2 pr-3 font-medium">Status</th>
                  <th className="py-2 pr-3 font-medium">Quality</th>
                  <th className="py-2 pr-3 font-medium">Temp</th>
                  <th className="py-2 pr-3 font-medium">1h</th>
                  <th className="py-2 pr-3 font-medium">24h</th>
                  <th className="py-2 pr-3 font-medium">72h</th>
                  <th className="py-2 pr-3 font-medium">API 7d</th>
                  <th className="py-2 pr-3 font-medium">Forecast 24h</th>
                  <th className="py-2 font-medium">Missing (24h)</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800/70">
                {summary.stations.map((st) => (
                  <tr key={st.station_id}>
                    <td className="py-2 pr-3 font-medium text-slate-800 dark:text-slate-200">
                      <span className="font-mono">{st.station_id}</span> — {st.station_name}
                    </td>
                    <td className="py-2 pr-3">
                      <DataLabelPill
                        label={st.data_available ? "model_estimated" : "unavailable"}
                      />
                    </td>
                    <td className="py-2 pr-3 font-mono text-[11px]">{st.data_quality_status}</td>
                    <td className="py-2 pr-3 font-mono">{fmtVal(st.temperature_2m_c, "°C")}</td>
                    <td className="py-2 pr-3 font-mono">{fmtVal(st.rain_1h_mm, "mm")}</td>
                    <td className="py-2 pr-3 font-mono">{fmtVal(st.rain_24h_mm, "mm")}</td>
                    <td className="py-2 pr-3 font-mono">{fmtVal(st.rain_72h_mm, "mm")}</td>
                    <td className="py-2 pr-3 font-mono">{fmtVal(st.api_7d_mm, "mm")}</td>
                    <td className="py-2 pr-3 font-mono">
                      {fmtVal(st.forecast_next_24h_rain_mm, "mm")}
                    </td>
                    <td className="py-2 font-mono">
                      {st.missing_hours_24h !== null ? `${st.missing_hours_24h}h` : "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </SectionCard>
  );
}
