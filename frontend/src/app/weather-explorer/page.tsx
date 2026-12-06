"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import dynamic from "next/dynamic";
import Link from "next/link";
import {
  AlertTriangle,
  Cloud,
  CloudRain,
  Compass,
  Droplets,
  ExternalLink,
  Info,
  Loader2,
  RefreshCw,
  Search,
  Sun,
  Wind,
} from "lucide-react";
import { ApiClientError, climateGuardApi } from "@/lib/api-client";
import type {
  GeocodingLocation,
  LocationSearchResponse,
  WeatherExploreResponse,
} from "@/lib/types";
import {
  formatColomboDateTime,
  formatMetric,
  formatWindDirection,
} from "@/lib/weather-explorer-utils";
import { HourlyForecastChartAndList } from "@/components/WeatherExplorerCharts";
import { SectionCard } from "@/components/StatusPrimitives";

const SriLankaWeatherMap = dynamic(
  () => import("@/components/SriLankaWeatherMap"),
  {
    ssr: false,
    loading: () => (
      <div className="flex h-[460px] items-center justify-center rounded-xl border border-slate-800 bg-navy-950 text-xs text-slate-400">
        Loading interactive Sri Lanka map...
      </div>
    ),
  }
);

const DEFAULT_COORDS = {
  lat: 6.9271,
  lon: 79.8612,
  label: "Colombo (Default Explorer Point)",
};

export default function WeatherExplorerPage() {
  // Selected location & map sync
  const [selectedLocation, setSelectedLocation] = useState<{
    lat: number;
    lon: number;
    label?: string | null;
  }>(DEFAULT_COORDS);
  const [panSeq, setPanSeq] = useState(0);

  // Search state
  const [searchQuery, setSearchQuery] = useState("");
  const [searchLoading, setSearchLoading] = useState(false);
  const [searchError, setSearchError] = useState<string | null>(null);
  const [searchResponse, setSearchResponse] =
    useState<LocationSearchResponse | null>(null);
  const [showDropdown, setShowDropdown] = useState(false);

  // Forecast state
  const [forecastLoading, setForecastLoading] = useState(true);
  const [forecastError, setForecastError] = useState<{
    message: string;
    status: number;
    isNetworkError: boolean;
  } | null>(null);
  const [forecast, setForecast] = useState<WeatherExploreResponse | null>(null);

  const forecastAbortRef = useRef<AbortController | null>(null);

  const loadForecast = useCallback(async (lat: number, lon: number) => {
    if (forecastAbortRef.current) {
      forecastAbortRef.current.abort();
    }
    const controller = new AbortController();
    forecastAbortRef.current = controller;

    setForecastLoading(true);
    setForecastError(null);

    try {
      const data = await climateGuardApi.exploreWeather(
        lat,
        lon,
        24,
        controller.signal
      );
      if (!controller.signal.aborted) {
        setForecast(data);
      }
    } catch (err: unknown) {
      if (err instanceof DOMException && err.name === "AbortError") {
        return;
      }
      if (err instanceof ApiClientError) {
        setForecastError({
          message: err.message,
          status: err.status,
          isNetworkError: err.isNetworkError,
        });
      } else {
        setForecastError({
          message: "Unexpected error while loading coordinate weather forecast.",
          status: 0,
          isNetworkError: true,
        });
      }
    } finally {
      if (!controller.signal.aborted) {
        setForecastLoading(false);
      }
    }
  }, []);

  // Initial load for default Sri Lanka coordinate
  useEffect(() => {
    loadForecast(DEFAULT_COORDS.lat, DEFAULT_COORDS.lon);
    return () => {
      forecastAbortRef.current?.abort();
    };
  }, [loadForecast]);

  // Debounced location search (400 ms)
  useEffect(() => {
    const trimmed = searchQuery.trim();
    if (trimmed.length < 2) {
      setSearchResponse(null);
      setSearchError(null);
      setSearchLoading(false);
      return;
    }

    const controller = new AbortController();
    const timer = setTimeout(async () => {
      setSearchLoading(true);
      setSearchError(null);
      try {
        const res = await climateGuardApi.searchLocations(
          trimmed,
          8,
          controller.signal
        );
        if (!controller.signal.aborted) {
          setSearchResponse(res);
          setShowDropdown(true);
        }
      } catch (err: unknown) {
        if (err instanceof DOMException && err.name === "AbortError") {
          return;
        }
        setSearchError(
          err instanceof ApiClientError
            ? err.message
            : "Location search failed."
        );
        setShowDropdown(true);
      } finally {
        if (!controller.signal.aborted) {
          setSearchLoading(false);
        }
      }
    }, 400);

    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [searchQuery]);

  const handleSelectSearchResult = (loc: GeocodingLocation) => {
    const labelParts = [loc.name, loc.admin2, loc.admin1].filter(Boolean);
    const label = labelParts.join(", ");
    setSelectedLocation({ lat: loc.latitude, lon: loc.longitude, label });
    setPanSeq((s) => s + 1);
    setShowDropdown(false);
    loadForecast(loc.latitude, loc.longitude);
  };

  const handleMapClick = (lat: number, lon: number) => {
    setSelectedLocation({
      lat,
      lon,
      label: `Custom Point (${lat.toFixed(4)}°N, ${lon.toFixed(4)}°E)`,
    });
    setShowDropdown(false);
    loadForecast(lat, lon);
  };

  const current = forecast?.current_weather ?? null;
  const prov = forecast?.provenance;
  const freshness = forecast?.availability_and_freshness;
  const boundary = forecast?.resolved_location.boundary_validation;

  return (
    <div className="space-y-6">
      {/* Header & Search Bar */}
      <div className="rounded-xl border border-slate-800 bg-gradient-to-br from-navy-900 via-navy-900 to-slate-900/90 p-5 shadow-sm">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h1 className="text-lg font-semibold tracking-tight text-white">
                Sri Lanka Weather Explorer
              </h1>
              <span className="rounded-md border border-sky-500/30 bg-sky-500/10 px-2 py-0.5 text-[11px] font-medium text-sky-300">
                24-Hour NWP Forecast
              </span>
            </div>
            <p className="mt-1 text-xs text-slate-400">
              Search any Sri Lankan city, town, or locality, or click anywhere on
              Sri Lanka&apos;s map to inspect model-estimated hourly forecasts.
            </p>
          </div>

          {/* Search Box */}
          <div className="relative w-full lg:w-96">
            <div className="relative flex items-center">
              <Search
                className="pointer-events-none absolute left-3 h-4 w-4 text-slate-400"
                aria-hidden="true"
              />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                onFocus={() => {
                  if (searchResponse || searchError) setShowDropdown(true);
                }}
                placeholder="Search Sri Lankan city or town (e.g. Kandy, Galle)..."
                aria-label="Search Sri Lankan locations"
                className="w-full rounded-lg border border-slate-700 bg-navy-950 py-2 pl-9 pr-9 text-xs text-slate-100 placeholder-slate-500 focus:border-sky-500 focus:outline-none focus:ring-1 focus:ring-sky-500"
              />
              {searchLoading && (
                <Loader2 className="absolute right-3 h-4 w-4 animate-spin text-sky-400" />
              )}
            </div>

            {/* Search Dropdown */}
            {showDropdown && (searchResponse || searchError) && (
              <div className="absolute z-[500] mt-1.5 max-h-72 w-full overflow-auto rounded-xl border border-slate-700 bg-navy-900 p-1.5 shadow-xl">
                {searchError ? (
                  <div className="p-2.5 text-xs text-rose-300">
                    {searchError}
                  </div>
                ) : searchResponse && searchResponse.results.length === 0 ? (
                  <div className="p-2.5 text-xs text-slate-400">
                    No Sri Lankan locations matched &ldquo;{searchResponse.query}
                    &rdquo;. Try another spelling or click directly on the map.
                  </div>
                ) : (
                  searchResponse && (
                    <div>
                      {searchResponse.is_ambiguous && (
                        <div className="mb-1 flex items-center gap-1.5 rounded-md bg-amber-500/10 px-2.5 py-1.5 text-[11px] text-amber-300">
                          <Info className="h-3.5 w-3.5 shrink-0" />
                          <span>
                            Multiple matching locations found in Sri Lanka —
                            select the intended region below.
                          </span>
                        </div>
                      )}
                      {searchResponse.results.map((loc, idx) => (
                        <button
                          key={`${loc.id ?? loc.name}-${idx}`}
                          type="button"
                          onClick={() => handleSelectSearchResult(loc)}
                          className="flex w-full items-start justify-between gap-2 rounded-lg px-2.5 py-2 text-left text-xs hover:bg-slate-800/80"
                        >
                          <div>
                            <p className="font-medium text-slate-100">
                              {loc.name}
                            </p>
                            <p className="text-[11px] text-slate-400">
                              {[loc.admin2, loc.admin1]
                                .filter(Boolean)
                                .join(" · ") || "Sri Lanka (LK)"}
                            </p>
                          </div>
                          <span className="shrink-0 font-mono text-[11px] text-slate-400">
                            {loc.latitude.toFixed(3)}, {loc.longitude.toFixed(3)}
                          </span>
                        </button>
                      ))}
                    </div>
                  )
                )}
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Prominent Scientific Disclaimer Banner */}
      <div className="flex items-start gap-2.5 rounded-xl border border-amber-500/30 bg-amber-950/25 px-4 py-3 text-xs text-amber-200">
        <AlertTriangle
          className="mt-0.5 h-4 w-4 shrink-0 text-amber-400"
          aria-hidden="true"
        />
        <p>
          Forecast values are model-estimated weather forecasts. They are not
          direct measurements from physical weather stations and should not be
          treated as official weather warnings.
        </p>
      </div>

      {/* Error State Banner */}
      {forecastError && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-rose-500/40 bg-rose-950/35 px-4 py-3 text-xs text-rose-200">
          <div className="flex items-start gap-2.5">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-rose-400" />
            <div>
              <p className="font-semibold text-rose-100">
                {forecastError.isNetworkError
                  ? "Weather Explorer backend unavailable"
                  : forecastError.status === 400
                  ? "Location outside supported Sri Lanka land boundary"
                  : "Unable to load weather forecast"}
              </p>
              <p className="mt-0.5 text-rose-200/90">{forecastError.message}</p>
            </div>
          </div>
          <button
            type="button"
            onClick={() =>
              loadForecast(selectedLocation.lat, selectedLocation.lon)
            }
            className="inline-flex items-center gap-1.5 rounded-lg border border-rose-400/40 bg-rose-900/50 px-3 py-1.5 text-xs font-medium text-rose-100 hover:bg-rose-800/60"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Retry
          </button>
        </div>
      )}

      {/* Stale Cache Notice */}
      {freshness?.is_stale && (
        <div className="flex items-center gap-2.5 rounded-xl border border-amber-500/40 bg-amber-950/30 px-4 py-2.5 text-xs text-amber-200">
          <Info className="h-4 w-4 shrink-0 text-amber-400" />
          <span>
            Showing stale cached forecast (upstream Open-Meteo temporarily
            unavailable). Original retrieval:{" "}
            <strong>
              {formatColomboDateTime(prov?.retrieval_timestamp)}
            </strong>
            .
          </span>
        </div>
      )}

      {/* Main Grid: Map (Left) + Current Summary (Right) */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-12">
        <div className="xl:col-span-7">
          <SectionCard
            title="Interactive Sri Lanka Map"
            subtitle={
              selectedLocation.label
                ? `${selectedLocation.label} — ${selectedLocation.lat.toFixed(
                    4
                  )}°N, ${selectedLocation.lon.toFixed(4)}°E`
                : "Click anywhere in Sri Lanka to select coordinates"
            }
            rightSlot={
              <button
                type="button"
                onClick={() =>
                  loadForecast(selectedLocation.lat, selectedLocation.lon)
                }
                disabled={forecastLoading}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-navy-950 px-2.5 py-1 text-xs font-medium text-slate-200 hover:bg-slate-800 disabled:opacity-50"
              >
                <RefreshCw
                  className={`h-3.5 w-3.5 ${
                    forecastLoading ? "animate-spin" : ""
                  }`}
                />
                Refresh
              </button>
            }
          >
            <SriLankaWeatherMap
              selectedLocation={selectedLocation}
              panSeq={panSeq}
              onSelectLocation={handleMapClick}
            />
          </SectionCard>
        </div>

        {/* Current Forecast Summary */}
        <div className="space-y-4 xl:col-span-5">
          <SectionCard
            title="Current-Hour Forecast Summary"
            subtitle={
              current
                ? `Model-estimated hour: ${formatColomboDateTime(
                    current.timestamp
                  )}`
                : "Select a valid Sri Lankan land location"
            }
            rightSlot={
              <span className="rounded-md border border-indigo-500/30 bg-indigo-500/10 px-2 py-0.5 text-[11px] font-medium text-indigo-300">
                Model Forecast
              </span>
            }
          >
            {forecastLoading ? (
              <div className="flex h-64 items-center justify-center gap-2 text-xs text-slate-400">
                <Loader2 className="h-4 w-4 animate-spin text-sky-400" />
                Loading forecast from Open-Meteo...
              </div>
            ) : !current ? (
              <div className="rounded-lg border border-dashed border-slate-700 p-6 text-center text-xs text-slate-400">
                No current-hour forecast data available for this selection.
              </div>
            ) : (
              <div className="space-y-4">
                <div className="flex items-center justify-between rounded-xl border border-slate-800 bg-navy-950/70 p-4">
                  <div>
                    <p className="text-xs text-slate-400">
                      {current.weather_condition || "Condition unavailable"}
                    </p>
                    <p className="mt-1 text-3xl font-bold tracking-tight text-white">
                      {formatMetric(current.temperature_c, "°C")}
                    </p>
                    <p className="mt-1 text-xs text-slate-400">
                      Feels like{" "}
                      <span className="text-slate-200">
                        {formatMetric(current.apparent_temperature_c, "°C")}
                      </span>
                    </p>
                  </div>
                  <div className="flex flex-col items-end gap-1 text-right text-xs">
                    <span className="inline-flex items-center gap-1 text-sky-300">
                      <CloudRain className="h-4 w-4" />
                      Rain: {formatMetric(current.rain_mm, "mm")}
                    </span>
                    <span className="text-[11px] text-slate-400">
                      Total precip:{" "}
                      {formatMetric(current.precipitation_mm, "mm")}
                    </span>
                  </div>
                </div>

                <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
                  <MetricTile
                    icon={<Droplets className="h-3.5 w-3.5 text-sky-400" />}
                    label="Humidity"
                    value={formatMetric(
                      current.relative_humidity_pct,
                      "%",
                      0
                    )}
                  />
                  <MetricTile
                    icon={<CloudRain className="h-3.5 w-3.5 text-indigo-400" />}
                    label="Precip Prob"
                    value={formatMetric(
                      current.precipitation_probability_pct,
                      "%",
                      0
                    )}
                  />
                  <MetricTile
                    icon={<Wind className="h-3.5 w-3.5 text-emerald-400" />}
                    label="Wind Speed"
                    value={formatMetric(current.wind_speed_kmh, "km/h")}
                  />
                  <MetricTile
                    icon={<Compass className="h-3.5 w-3.5 text-slate-300" />}
                    label="Wind Dir"
                    value={formatWindDirection(current.wind_direction_deg)}
                  />
                  <MetricTile
                    icon={<Cloud className="h-3.5 w-3.5 text-slate-300" />}
                    label="Cloud Cover"
                    value={formatMetric(current.cloud_cover_pct, "%", 0)}
                  />
                  <MetricTile
                    icon={<Sun className="h-3.5 w-3.5 text-amber-400" />}
                    label="UV Index"
                    value={formatMetric(current.uv_index, "", 1)}
                  />
                </div>
              </div>
            )}
          </SectionCard>

          {/* Separate Official Advisories Card */}
          <SectionCard
            title="Official Weather Advisories"
            subtitle="Kept strictly separate from Open-Meteo model forecasts"
          >
            <div className="flex items-start justify-between gap-3 rounded-lg border border-slate-800 bg-navy-950/60 p-3 text-xs text-slate-300">
              <p>
                Official national bulletins and severe-weather warnings are
                issued exclusively by the Sri Lanka Department of Meteorology
                and DMC.
              </p>
              <Link
                href="/warning-centre"
                className="inline-flex shrink-0 items-center gap-1 rounded-md border border-slate-700 bg-navy-900 px-2.5 py-1.5 text-[11px] font-medium text-sky-300 hover:bg-slate-800"
              >
                Warning Centre
                <ExternalLink className="h-3 w-3" />
              </Link>
            </div>
          </SectionCard>
        </div>
      </div>

      {/* 24-Hour Hourly Forecast Section */}
      <SectionCard
        title="Next 24 Hours — Hourly Model Forecast"
        subtitle="Local Sri Lankan time (Asia/Colombo, IST +05:30). Missing fields are shown as Unavailable."
      >
        {forecastLoading ? (
          <div className="flex h-48 items-center justify-center gap-2 text-xs text-slate-400">
            <Loader2 className="h-4 w-4 animate-spin text-sky-400" />
            Loading 24-hour hourly timeline...
          </div>
        ) : (
          <HourlyForecastChartAndList
            hourly={forecast?.hourly_forecast ?? []}
          />
        )}
      </SectionCard>

      {/* Forecast Provenance, Freshness & Boundary Metadata */}
      {forecast && prov && freshness && (
        <SectionCard
          title="Forecast Provenance & Uncertainty Metadata"
          subtitle="Model source, timestamps, cache status, and boundary validation details"
        >
          <div className="grid grid-cols-1 gap-3 text-xs md:grid-cols-2 lg:grid-cols-3">
            <MetaRow label="Provider" value={prov.provider} />
            <MetaRow label="Attribution" value={prov.attribution} />
            <MetaRow
              label="Data Classification"
              value={`${prov.data_tier} (${prov.data_label})`}
            />
            <MetaRow
              label="Retrieval Timestamp"
              value={formatColomboDateTime(prov.retrieval_timestamp)}
            />
            <MetaRow
              label="Cache & Freshness"
              value={`${freshness.freshness_status} · ${
                freshness.is_cached ? "Cached" : "Live fetch"
              }${
                freshness.cache_age_seconds !== null
                  ? ` (${Math.round(freshness.cache_age_seconds)}s old)`
                  : ""
              }`}
            />
            <MetaRow
              label="Coordinates (Requested / Grid)"
              value={`${forecast.requested_coordinates.latitude.toFixed(
                4
              )}, ${forecast.requested_coordinates.longitude.toFixed(
                4
              )} (Grid: ${forecast.resolved_location.grid_latitude}, ${
                forecast.resolved_location.grid_longitude
              })`}
            />
          </div>

          <div className="mt-3 space-y-2 text-[11px] text-slate-400">
            <p>{prov.forecast_generation_note}</p>
            {boundary?.limitation && (
              <p className="rounded-lg border border-amber-500/30 bg-amber-950/20 px-3 py-2 text-amber-200">
                <strong>Boundary Validation Note:</strong>{" "}
                {boundary.limitation}
              </p>
            )}
          </div>
        </SectionCard>
      )}
    </div>
  );
}

function MetricTile({
  icon,
  label,
  value,
}: {
  icon: React.ReactNode;
  label: string;
  value: string;
}) {
  return (
    <div className="rounded-lg border border-slate-800 bg-navy-950/60 p-3">
      <div className="flex items-center gap-1.5 text-[11px] text-slate-400">
        {icon}
        <span>{label}</span>
      </div>
      <p className="mt-1 text-sm font-semibold text-slate-100">{value}</p>
    </div>
  );
}

function MetaRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg border border-slate-800 bg-navy-950/60 p-3">
      <p className="text-[11px] text-slate-400">{label}</p>
      <p className="mt-0.5 font-medium text-slate-200">{value}</p>
    </div>
  );
}
