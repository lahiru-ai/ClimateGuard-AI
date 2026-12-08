"use client";

import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import dynamic from "next/dynamic";
import Link from "next/link";
import {
  AlertTriangle,
  ArrowDown,
  ArrowUp,
  Cloud,
  CloudRain,
  Droplets,
  ExternalLink,
  Eye,
  Info,
  Loader2,
  MapPin,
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
  describeHumidity,
  describePrecipProbability,
  describeRainfall,
  describeUvIndex,
  describeWind,
  formatColomboDateTime,
  formatMetric,
  formatWindDirection,
  groupHourlyIntoDailySummaries,
} from "@/lib/weather-explorer-utils";
import { HourlyForecastChartAndList } from "@/components/WeatherExplorerCharts";
import {
  ApiErrorBanner,
  InfoToggletip,
  SectionCard,
  SkeletonCard,
} from "@/components/StatusPrimitives";
import { WeatherAnimation } from "@/components/WeatherAnimation";
import { useExperience } from "@/components/ExperienceContext";
import { AiExplainButton } from "@/components/AiExplainButton";

const Weather3DScene = dynamic(
  () => import("@/components/Weather3DScene"),
  {
    ssr: false,
    loading: () => (
      <div className="flex h-[240px] w-full items-center justify-center rounded-2xl border border-borderblue/80 bg-navy-900/80 text-xs text-ink-secondary">
        Initializing 3D weather scene...
      </div>
    ),
  }
);

const SriLankaWeatherMap = dynamic(
  () => import("@/components/SriLankaWeatherMap"),
  {
    ssr: false,
    loading: () => (
      <div className="flex h-[440px] items-center justify-center rounded-xl border border-slate-200 bg-slate-100 text-xs text-slate-500 dark:border-slate-800 dark:bg-navy-950 dark:text-ink-secondary">
        Loading interactive Sri Lanka map...
      </div>
    ),
  }
);

const DEFAULT_COORDS = {
  lat: 6.9271,
  lon: 79.8612,
  label: "Colombo, Western Province",
};

const QUICK_CITIES = [
  { label: "Colombo", lat: 6.9271, lon: 79.8612 },
  { label: "Kandy", lat: 7.2906, lon: 80.6337 },
  { label: "Ratnapura", lat: 6.6828, lon: 80.3992 },
  { label: "Galle", lat: 6.0535, lon: 80.221 },
  { label: "Nuwara Eliya", lat: 6.9497, lon: 80.7891 },
  { label: "Jaffna", lat: 9.6615, lon: 80.0255 },
];

export default function WeatherExplorerPage() {
  const { viewMode, setActivePageContext } = useExperience();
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

  // Forecast state (72h for 24h hourly + 3-day daily summaries)
  const [forecastLoading, setForecastLoading] = useState(true);
  const [forecastError, setForecastError] = useState<{
    message: string;
    status: number;
    isNetworkError: boolean;
  } | null>(null);
  const [forecast, setForecast] = useState<WeatherExploreResponse | null>(null);

  const forecastAbortRef = useRef<AbortController | null>(null);
  const searchContainerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!showDropdown) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") setShowDropdown(false);
    };
    const onPointerDown = (e: PointerEvent) => {
      if (
        searchContainerRef.current &&
        !searchContainerRef.current.contains(e.target as Node)
      ) {
        setShowDropdown(false);
      }
    };
    document.addEventListener("keydown", onKeyDown);
    document.addEventListener("pointerdown", onPointerDown);
    return () => {
      document.removeEventListener("keydown", onKeyDown);
      document.removeEventListener("pointerdown", onPointerDown);
    };
  }, [showDropdown]);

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
        72,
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

  useEffect(() => {
    loadForecast(DEFAULT_COORDS.lat, DEFAULT_COORDS.lon);
    return () => {
      forecastAbortRef.current?.abort();
    };
  }, [loadForecast]);

  // Debounced location search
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

  const handleSelectQuickCity = (city: (typeof QUICK_CITIES)[number]) => {
    setSelectedLocation({ lat: city.lat, lon: city.lon, label: city.label });
    setPanSeq((s) => s + 1);
    setShowDropdown(false);
    loadForecast(city.lat, city.lon);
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

  const hourly24 = useMemo(
    () => (forecast?.hourly_forecast ?? []).slice(0, 24),
    [forecast?.hourly_forecast]
  );

  const dailySummaries = useMemo(
    () => groupHourlyIntoDailySummaries(forecast?.hourly_forecast ?? []),
    [forecast?.hourly_forecast]
  );

  const todaySummary = dailySummaries[0] ?? null;

  useEffect(() => {
    if (!current) return;
    setActivePageContext({
      route: "/weather-explorer",
      title: "Weather Explorer",
      summary: `${selectedLocation.label || "Selected location"}: ${formatMetric(
        current.temperature_c,
        "°C"
      )}, ${current.weather_condition || "Condition unavailable"}, rain prob ${formatMetric(
        current.precipitation_probability_pct,
        "%",
        0
      )}, rain ${formatMetric(current.rain_mm, "mm")}`,
    });
  }, [current, selectedLocation.label, setActivePageContext]);

  return (
    <div className="space-y-6">
      {/* Search & Quick City Selector Bar */}
      <section className="cg-animate-enter rounded-2xl border border-slate-200/90 bg-white p-4 shadow-card dark:border-slate-800/80 dark:bg-navy-800 sm:p-5">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-base font-bold tracking-tight text-slate-900 dark:text-white sm:text-lg">
                Sri Lanka Weather Explorer
              </h2>
              <span className="rounded-full border border-skytech-500/30 bg-skytech-500/10 px-2.5 py-0.5 text-[11px] font-semibold text-skytech-600 dark:text-skytech-300">
                72-Hour NWP Forecast
              </span>
              <InfoToggletip
                label="NWP Forecast"
                content="Numerical Weather Prediction (NWP) values come from Open-Meteo atmospheric models, not physical ground stations. Always verify severe weather with official DMC or Met Department bulletins."
              />
            </div>
            <p className="mt-1 text-xs text-slate-500 dark:text-ink-secondary">
              Search any Sri Lankan city or locality, pick a quick city, or click directly on the map below.
            </p>
          </div>

          {/* Search Input */}
          <div ref={searchContainerRef} className="relative w-full lg:w-96">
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
                className="min-h-[42px] w-full rounded-xl border border-slate-300 bg-softbg py-2 pl-9 pr-9 text-xs text-slate-900 placeholder-slate-400 transition-colors focus:border-climate-500 focus:bg-white focus:outline-none dark:border-slate-700 dark:bg-navy-900 dark:text-white dark:placeholder-slate-400 dark:focus:border-skytech-400"
              />
              {searchLoading && (
                <Loader2
                  className="absolute right-3 h-4 w-4 animate-spin text-climate-500 dark:text-skytech-400"
                  aria-hidden="true"
                />
              )}
            </div>

            {showDropdown && (searchResponse || searchError) && (
              <div className="absolute z-[500] mt-1.5 max-h-72 w-full overflow-auto rounded-xl border border-slate-200 bg-white p-1.5 text-slate-800 shadow-xl dark:border-slate-700 dark:bg-navy-900 dark:text-ink-primary">
                {searchError ? (
                  <div className="p-2.5 text-xs text-rose-600 dark:text-rose-300">
                    {searchError}
                  </div>
                ) : searchResponse && searchResponse.results.length === 0 ? (
                  <div className="p-2.5 text-xs text-slate-500 dark:text-ink-secondary">
                    No Sri Lankan locations matched &ldquo;{searchResponse.query}
                    &rdquo;. Try another spelling or click directly on the map.
                  </div>
                ) : (
                  searchResponse && (
                    <div>
                      {searchResponse.is_ambiguous && (
                        <div className="mb-1 flex items-center gap-1.5 rounded-lg bg-amber-50 px-2.5 py-1.5 text-[11px] text-amber-800 dark:bg-amber-500/10 dark:text-amber-300">
                          <Info className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                          <span>
                            Multiple matching locations found — select the intended region below.
                          </span>
                        </div>
                      )}
                      {searchResponse.results.map((loc, idx) => (
                        <button
                          key={`${loc.id ?? loc.name}-${idx}`}
                          type="button"
                          onClick={() => handleSelectSearchResult(loc)}
                          className="flex w-full items-start justify-between gap-2 rounded-lg px-2.5 py-2 text-left text-xs transition-colors hover:bg-slate-100 dark:hover:bg-navy-800"
                        >
                          <div>
                            <p className="font-semibold text-slate-900 dark:text-white">
                              {loc.name}
                            </p>
                            <p className="text-[11px] text-slate-500 dark:text-ink-secondary">
                              {[loc.admin2, loc.admin1].filter(Boolean).join(" · ") ||
                                "Sri Lanka (LK)"}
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

        {/* Quick City Chips */}
        <div className="mt-3 flex flex-wrap items-center gap-2 border-t border-slate-100 pt-3 dark:border-slate-800/80">
          <span className="text-[11px] font-medium text-slate-400 dark:text-ink-secondary">
            Quick Jump:
          </span>
          {QUICK_CITIES.map((city) => {
            const isSelected =
              Math.abs(selectedLocation.lat - city.lat) < 0.01 &&
              Math.abs(selectedLocation.lon - city.lon) < 0.01;
            return (
              <button
                key={city.label}
                type="button"
                onClick={() => handleSelectQuickCity(city)}
                className={`min-h-[30px] rounded-full border px-3 py-1 text-xs font-medium transition-colors ${
                  isSelected
                    ? "border-climate-500 bg-climate-500/15 text-forest-800 dark:border-skytech-400 dark:bg-skytech-500/15 dark:text-skytech-300"
                    : "border-slate-200 bg-softbg text-slate-600 hover:border-slate-300 hover:text-slate-900 dark:border-slate-700 dark:bg-navy-900 dark:text-ink-secondary dark:hover:text-white"
                }`}
              >
                {city.label}
              </button>
            );
          })}
        </div>
      </section>

      {/* Error & Stale Cache Notices */}
      {forecastError && (
        <ApiErrorBanner
          title={
            forecastError.isNetworkError
              ? "Weather Explorer backend unavailable"
              : forecastError.status === 400
              ? "Location outside supported Sri Lanka land boundary"
              : "Unable to load weather forecast"
          }
          message={forecastError.message}
          onRetry={() => loadForecast(selectedLocation.lat, selectedLocation.lon)}
        />
      )}

      {freshness?.is_stale && (
        <div className="flex items-center gap-2.5 rounded-2xl border border-amber-300 bg-amber-50 px-4 py-2.5 text-xs text-amber-900 dark:border-amber-500/40 dark:bg-amber-950/30 dark:text-amber-200">
          <Info className="h-4 w-4 shrink-0 text-warn" aria-hidden="true" />
          <span>
            Showing stale cached forecast (upstream Open-Meteo temporarily unavailable). Original retrieval:{" "}
            <strong>{formatColomboDateTime(prov?.retrieval_timestamp)}</strong>.
          </span>
        </div>
      )}

      {/* WEATHER HERO SECTION WITH LIVE 3D SCENE */}
      {forecastLoading ? (
        <SkeletonCard lines={4} className="min-h-[280px]" />
      ) : current ? (
        <section className="cg-animate-enter relative overflow-hidden rounded-3xl border border-ocean-200/70 bg-gradient-to-br from-[#0B2239] via-[#0E2B47] to-[#071421] p-5 text-white shadow-card-hover dark:border-borderblue sm:p-7">
          <div
            className="pointer-events-none absolute -right-16 -top-16 h-64 w-64 rounded-full bg-skytech-500/15 blur-3xl"
            aria-hidden="true"
          />
          <div className="relative z-10 grid gap-6 lg:grid-cols-12 lg:items-center">
            {/* Left: Location, Temperature, High/Low & Metrics */}
            <div className="space-y-5 lg:col-span-7">
              <div className="flex flex-wrap items-center gap-2">
                <span className="inline-flex items-center gap-1.5 rounded-full border border-white/15 bg-white/10 px-3 py-1 text-xs font-semibold text-skytech-300 backdrop-blur-sm">
                  <MapPin className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>{selectedLocation.label || "Selected Location"}</span>
                </span>
                <span className="rounded-full border border-white/15 bg-white/10 px-2.5 py-1 text-[11px] font-medium text-ink-secondary">
                  {formatColomboDateTime(current.timestamp)}
                </span>
              </div>

              <div className="flex flex-wrap items-baseline gap-4">
                <p className="text-5xl font-bold tracking-tight text-white sm:text-6xl">
                  {formatMetric(current.temperature_c, "°C")}
                </p>
                <div>
                  <p className="text-base font-semibold text-skytech-400">
                    {current.weather_condition || "Condition unavailable"}
                  </p>
                  <div className="mt-1 flex flex-wrap items-center gap-3 text-xs text-ink-secondary">
                    <span>
                      Feels like{" "}
                      <strong className="text-white">
                        {formatMetric(current.apparent_temperature_c, "°C")}
                      </strong>
                    </span>
                    {todaySummary && (
                      <>
                        <span className="inline-flex items-center gap-1 text-amber-300">
                          <ArrowUp className="h-3.5 w-3.5" aria-hidden="true" />
                          High: {formatMetric(todaySummary.maxTempC, "°C")}
                        </span>
                        <span className="inline-flex items-center gap-1 text-skytech-300">
                          <ArrowDown className="h-3.5 w-3.5" aria-hidden="true" />
                          Low: {formatMetric(todaySummary.minTempC, "°C")}
                        </span>
                      </>
                    )}
                  </div>
                </div>
              </div>

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <HeroMetricTile
                  icon={<Droplets className="h-4 w-4 text-skytech-400" aria-hidden="true" />}
                  label="Humidity"
                  tooltip="How much moisture is present in the air."
                  value={formatMetric(current.relative_humidity_pct, "%", 0)}
                  hint={describeHumidity(current.relative_humidity_pct)}
                />
                <HeroMetricTile
                  icon={<Wind className="h-4 w-4 text-skytech-500" aria-hidden="true" />}
                  label="Wind Speed"
                  tooltip="How fast the wind is blowing."
                  value={`${formatMetric(current.wind_speed_kmh, "km/h")} · ${formatWindDirection(current.wind_direction_deg)}`}
                  hint={describeWind(current.wind_speed_kmh)}
                />
                <HeroMetricTile
                  icon={<CloudRain className="h-4 w-4 text-skytech-300" aria-hidden="true" />}
                  label="Rainfall (Current Hour)"
                  tooltip="Expected amount of rain."
                  value={formatMetric(current.rain_mm, "mm")}
                  hint={describeRainfall(current.rain_mm)}
                />
                <HeroMetricTile
                  icon={<Cloud className="h-4 w-4 text-amber-300" aria-hidden="true" />}
                  label="Precipitation Probability"
                  tooltip="Chance of rain during the forecast period."
                  value={formatMetric(current.precipitation_probability_pct, "%", 0)}
                  hint={describePrecipProbability(current.precipitation_probability_pct)}
                />
              </div>

              <div className="flex flex-wrap items-center gap-2.5 pt-1">
                <AiExplainButton
                  label="Explain this forecast"
                  variant="primary"
                  questionPrompt="Explain this weather forecast in simple, everyday language for someone with no meteorological background. Clearly state that this is a model-estimated forecast, not an official warning."
                  contextSummary={`Location: ${selectedLocation.label || "Selected coordinate"} (${selectedLocation.lat.toFixed(3)}°N, ${selectedLocation.lon.toFixed(3)}°E). Forecast hour: ${formatColomboDateTime(current.timestamp)}. Condition: ${current.weather_condition || "Unavailable"}. Temp: ${formatMetric(current.temperature_c, "°C")} (Feels like ${formatMetric(current.apparent_temperature_c, "°C")}). Today High/Low: ${todaySummary ? `${formatMetric(todaySummary.maxTempC, "°C")} / ${formatMetric(todaySummary.minTempC, "°C")}` : "Unavailable"}. Rain: ${formatMetric(current.rain_mm, "mm")}, Precip Prob: ${formatMetric(current.precipitation_probability_pct, "%", 0)}, Humidity: ${formatMetric(current.relative_humidity_pct, "%", 0)}, Wind: ${formatMetric(current.wind_speed_kmh, "km/h")}.`}
                />
                <AiExplainButton
                  label="Explain rainfall"
                  questionPrompt="Explain what the rainfall amount and precipitation probability mean for this location right now."
                  contextSummary={`Location: ${selectedLocation.label || "Selected coordinate"}. Current-hour forecast rain: ${formatMetric(current.rain_mm, "mm")}. Precipitation probability: ${formatMetric(current.precipitation_probability_pct, "%", 0)}. Today expected total rain: ${todaySummary ? formatMetric(todaySummary.totalRainMm, "mm") : "Unavailable"}.`}
                />
              </div>
            </div>

            {/* Right: Central Live 3D Weather Scene */}
            <div className="lg:col-span-5">
              <Weather3DScene
                condition={current.weather_condition}
                weatherCode={current.weather_code}
                temperature={current.temperature_c}
                height={280}
                interactive
                animated
                className="shadow-glow-blue"
              />
            </div>
          </div>
        </section>
      ) : null}

      {/* Forecast Disclaimer */}
      <div className="flex items-start gap-2.5 rounded-2xl border border-amber-300/80 bg-amber-50/70 px-4 py-3 text-xs text-amber-950 dark:border-amber-500/30 dark:bg-amber-950/25 dark:text-amber-200">
        <AlertTriangle
          className="mt-0.5 h-4 w-4 shrink-0 text-warn"
          aria-hidden="true"
        />
        <p>
          Forecast values are <strong>Open-Meteo model-estimated forecasts</strong>, not direct physical weather station measurements, and should not be treated as official warnings.
        </p>
      </div>

      {/* 24-Hour Interactive Charts & Hourly Forecast */}
      <SectionCard
        title="Next 24 Hours — Interactive Forecast & Visualizations"
        subtitle="Switch between chart views or inspect hourly cards and detailed data in Asia/Colombo time (IST +05:30)."
        rightSlot={
          <button
            type="button"
            onClick={() => loadForecast(selectedLocation.lat, selectedLocation.lon)}
            disabled={forecastLoading}
            className="inline-flex min-h-[34px] items-center gap-1.5 rounded-xl border border-slate-200 bg-softbg px-3 py-1 text-xs font-semibold text-slate-700 transition-colors hover:bg-slate-100 disabled:opacity-50 dark:border-slate-700 dark:bg-navy-900 dark:text-ink-primary dark:hover:bg-navy-700"
          >
            <RefreshCw
              className={`h-3.5 w-3.5 ${forecastLoading ? "animate-spin" : ""}`}
              aria-hidden="true"
            />
            <span>Refresh</span>
          </button>
        }
      >
        {forecastLoading ? (
          <div className="flex h-52 items-center justify-center gap-2 text-xs text-slate-500 dark:text-ink-secondary">
            <Loader2 className="h-4 w-4 animate-spin text-climate-500" aria-hidden="true" />
            Loading 24-hour hourly timeline...
          </div>
        ) : (
          <HourlyForecastChartAndList hourly={hourly24} />
        )}
      </SectionCard>

      {/* Daily Forecast Cards (3-Day Outlook from 72h Forecast) */}
      {!forecastLoading && dailySummaries.length > 0 && (
        <SectionCard
          title="Multi-Day Outlook"
          subtitle="Daily temperature range, peak precipitation chance, and total expected rainfall derived from the 72-hour NWP forecast."
        >
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {dailySummaries.map((day) => (
              <div
                key={day.dateKey}
                className="flex flex-col justify-between rounded-2xl border border-slate-200/90 bg-softbg/70 p-4 transition-all hover:border-slate-300 hover:shadow-sm dark:border-slate-800 dark:bg-navy-900/70 dark:hover:border-slate-700"
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <p className="text-sm font-bold text-slate-900 dark:text-white">
                      {day.dayName}
                    </p>
                    <p className="text-[11px] text-slate-500 dark:text-ink-secondary">
                      {day.dateLabel}
                    </p>
                  </div>
                  <WeatherAnimation
                    condition={day.weatherCondition}
                    weatherCode={day.weatherCode}
                    temperature={day.maxTempC}
                    size="md"
                  />
                </div>

                <p className="mt-2 text-xs font-medium text-slate-700 dark:text-ink-primary">
                  {day.weatherCondition || "Condition unavailable"}
                </p>

                <div className="mt-3 space-y-1.5 border-t border-slate-200/80 pt-3 text-xs dark:border-slate-800">
                  <div className="flex items-center justify-between">
                    <span className="text-slate-500 dark:text-ink-secondary">
                      Temp Range
                    </span>
                    <span className="font-semibold text-slate-900 dark:text-white">
                      {formatMetric(day.minTempC, "°", 0)} /{" "}
                      <span className="text-amber-600 dark:text-warn">
                        {formatMetric(day.maxTempC, "°C", 0)}
                      </span>
                    </span>
                  </div>
                  <div className="flex items-center justify-between">
                    <span className="text-slate-500 dark:text-ink-secondary">
                      Peak Rain Chance
                    </span>
                    <span className="font-semibold text-skytech-600 dark:text-skytech-300">
                      {formatMetric(day.maxPrecipProbPct, "%", 0)}
                    </span>
                  </div>
                  <div className="flex items-center justify-between">
                    <span className="text-slate-500 dark:text-ink-secondary">
                      Total Rainfall
                    </span>
                    <span className="font-medium text-slate-800 dark:text-ink-primary">
                      {formatMetric(day.totalRainMm, "mm")}
                    </span>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </SectionCard>
      )}

      {/* Interactive Map + Additional Atmospheric Metrics (Detailed & Advanced Views) */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-12">
        <div className={viewMode === "simple" ? "xl:col-span-12" : "xl:col-span-7"}>
          <SectionCard
            title="Interactive Sri Lanka Map"
            subtitle={
              selectedLocation.label
                ? `${selectedLocation.label} — ${selectedLocation.lat.toFixed(4)}°N, ${selectedLocation.lon.toFixed(4)}°E`
                : "Click anywhere in Sri Lanka to select coordinates"
            }
          >
            <SriLankaWeatherMap
              selectedLocation={selectedLocation}
              panSeq={panSeq}
              onSelectLocation={handleMapClick}
            />
          </SectionCard>
        </div>

        {viewMode !== "simple" && (
        <div className="space-y-5 xl:col-span-5">
          {current && (
            <SectionCard
              title="Additional Atmospheric Conditions"
              subtitle="Supplementary model parameters for the current hour"
            >
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <DetailTile
                  icon={<Sun className="h-4 w-4 text-warn" aria-hidden="true" />}
                  label="UV Index"
                  value={formatMetric(current.uv_index, "", 1)}
                  hint={describeUvIndex(current.uv_index)}
                />
                <DetailTile
                  icon={<Cloud className="h-4 w-4 text-slate-400" aria-hidden="true" />}
                  label="Cloud Cover"
                  value={formatMetric(current.cloud_cover_pct, "%", 0)}
                  hint="Estimated fraction of sky covered by clouds."
                />
                <DetailTile
                  icon={<Eye className="h-4 w-4 text-skytech-400" aria-hidden="true" />}
                  label="Visibility"
                  value={
                    current.visibility_m !== null && current.visibility_m !== undefined
                      ? `${(current.visibility_m / 1000).toFixed(1)} km`
                      : "Unavailable"
                  }
                  hint="Horizontal atmospheric visibility distance."
                />
                <DetailTile
                  icon={<Wind className="h-4 w-4 text-climate-500" aria-hidden="true" />}
                  label="Wind Gusts"
                  value={formatMetric(current.wind_gusts_kmh, "km/h")}
                  hint="Peak short-duration wind speed gusts."
                />
              </div>
            </SectionCard>
          )}

          <SectionCard
            title="Official Weather Advisories"
            subtitle="Strictly separated from Open-Meteo model forecasts"
          >
            <div className="flex flex-col gap-3 rounded-xl border border-slate-200 bg-softbg p-4 text-xs text-slate-700 dark:border-slate-800 dark:bg-navy-900/70 dark:text-ink-secondary sm:flex-row sm:items-center sm:justify-between">
              <p className="leading-relaxed">
                Official national bulletins and severe-weather warnings are issued exclusively by the Sri Lanka Department of Meteorology and Disaster Management Centre (DMC).
              </p>
              <Link
                href="/warning-centre"
                className="inline-flex min-h-[36px] shrink-0 items-center justify-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-forest-900 transition-colors hover:bg-slate-50 dark:border-slate-700 dark:bg-navy-800 dark:text-skytech-300 dark:hover:bg-navy-700"
              >
                <span>Warning Centre</span>
                <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
              </Link>
            </div>
          </SectionCard>
        </div>
        )}
      </div>

      {/* Expandable Provenance & Boundary Metadata (Advanced View) */}
      {viewMode === "advanced" && forecast && prov && freshness && (
        <details className="rounded-2xl border border-slate-200/90 bg-white p-4 shadow-card dark:border-borderblue dark:bg-navy-800">
          <summary className="cursor-pointer text-xs font-semibold text-slate-800 dark:text-ink-primary">
            Technical Forecast Provenance &amp; Uncertainty Details
          </summary>
          <div className="mt-4 grid grid-cols-1 gap-3 text-xs md:grid-cols-2 lg:grid-cols-3">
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

          <div className="mt-3 space-y-2 text-[11px] text-slate-500 dark:text-ink-secondary">
            <p>{prov.forecast_generation_note}</p>
            {boundary?.limitation && (
              <p className="rounded-xl border border-amber-300/70 bg-amber-50/70 px-3 py-2 text-amber-900 dark:border-amber-500/30 dark:bg-amber-950/20 dark:text-amber-200">
                <strong>Boundary Validation Note:</strong> {boundary.limitation}
              </p>
            )}
          </div>
        </details>
      )}
    </div>
  );
}

function HeroMetricTile({
  icon,
  label,
  tooltip,
  value,
  hint,
}: {
  icon: React.ReactNode;
  label: string;
  tooltip?: string;
  value: string;
  hint: string;
}) {
  return (
    <div className="rounded-2xl border border-white/15 bg-white/10 p-3.5 backdrop-blur-md">
      <div className="flex items-center justify-between gap-1.5 text-[11px] font-semibold text-slate-200">
        <span className="flex items-center gap-1.5">
          {icon}
          <span>{label}</span>
        </span>
        {tooltip && <InfoToggletip label={label} content={tooltip} />}
      </div>
      <p className="mt-1 text-base font-bold text-white">{value}</p>
      <p className="mt-0.5 text-[11px] leading-snug text-slate-300">{hint}</p>
    </div>
  );
}

function DetailTile({
  icon,
  label,
  value,
  hint,
}: {
  icon: React.ReactNode;
  label: string;
  value: string;
  hint: string;
}) {
  return (
    <div className="rounded-xl border border-slate-200/90 bg-softbg/70 p-3.5 dark:border-slate-800 dark:bg-navy-900/70">
      <div className="flex items-center gap-1.5 text-[11px] font-semibold text-slate-500 dark:text-ink-secondary">
        {icon}
        <span>{label}</span>
      </div>
      <p className="mt-1 text-sm font-bold text-slate-900 dark:text-white">
        {value}
      </p>
      <p className="mt-0.5 text-[11px] text-slate-500 dark:text-ink-secondary">
        {hint}
      </p>
    </div>
  );
}

function MetaRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-xl border border-slate-200/90 bg-softbg/70 p-3 dark:border-slate-800 dark:bg-navy-900/70">
      <p className="text-[11px] font-medium text-slate-500 dark:text-ink-secondary">
        {label}
      </p>
      <p className="mt-0.5 font-medium text-slate-800 dark:text-ink-primary">
        {value}
      </p>
    </div>
  );
}
