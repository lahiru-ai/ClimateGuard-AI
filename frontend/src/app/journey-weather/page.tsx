"use client";

import React, { useState } from "react";
import dynamic from "next/dynamic";
import Link from "next/link";
import {
  AlertTriangle,
  ArrowLeftRight,
  CalendarClock,
  ExternalLink,
  Info,
  Loader2,
  Navigation,
  Plus,
} from "lucide-react";
import { ApiClientError, climateGuardApi } from "@/lib/api-client";
import type {
  JourneyWaypointInput,
  JourneyWeatherReportResponse,
} from "@/lib/types";
import { formatColomboDateTime, formatMetric } from "@/lib/weather-explorer-utils";
import { LocationSearchInput } from "@/components/LocationSearchInput";
import { JourneyTimelineAndCards } from "@/components/JourneyTimelineAndCards";
import { SectionCard } from "@/components/StatusPrimitives";

const JourneyWeatherMap = dynamic(
  () => import("@/components/JourneyWeatherMap"),
  {
    ssr: false,
    loading: () => (
      <div className="flex h-[460px] items-center justify-center rounded-xl border border-slate-800 bg-navy-950 text-xs text-slate-400">
        Loading interactive journey map...
      </div>
    ),
  }
);

function currentColomboDateAndTime(): { date: string; time: string } {
  const now = new Date();
  const date = new Intl.DateTimeFormat("en-CA", {
    timeZone: "Asia/Colombo",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(now);
  const time = new Intl.DateTimeFormat("en-GB", {
    timeZone: "Asia/Colombo",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  }).format(now);
  return { date, time };
}

export default function JourneyWeatherPage() {
  const initDt = currentColomboDateAndTime();
  const [origin, setOrigin] = useState<JourneyWaypointInput | null>({
    latitude: 6.93548,
    longitude: 79.84868,
    name: "Colombo, Western Province",
  });
  const [destination, setDestination] = useState<JourneyWaypointInput | null>({
    latitude: 7.2906,
    longitude: 80.6336,
    name: "Kandy, Central Province",
  });
  const [stops, setStops] = useState<(JourneyWaypointInput | null)[]>([]);
  const [departureDate, setDepartureDate] = useState(initDt.date);
  const [departureTime, setDepartureTime] = useState(initDt.time);

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [report, setReport] = useState<JourneyWeatherReportResponse | null>(
    null
  );
  const [selectedCheckpointIdx, setSelectedCheckpointIdx] = useState<
    number | null
  >(0);

  const handleSwap = () => {
    const prevOrigin = origin;
    setOrigin(destination);
    setDestination(prevOrigin);
  };

  const handleAddStop = () => {
    if (stops.length < 5) {
      setStops((prev) => [...prev, null]);
    }
  };

  const canSubmit =
    origin !== null &&
    destination !== null &&
    stops.every((s) => s !== null) &&
    Boolean(departureDate) &&
    Boolean(departureTime) &&
    !loading;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!origin || !destination) return;

    setLoading(true);
    setError(null);

    const depIso = `${departureDate}T${departureTime}:00+05:30`;
    try {
      const res = await climateGuardApi.generateJourneyReport({
        origin,
        destination,
        stops: stops.filter((s): s is JourneyWaypointInput => s !== null),
        departure_time: depIso,
        travel_mode: "driving",
      });
      setReport(res);
      setSelectedCheckpointIdx(0);
    } catch (err: unknown) {
      setError(
        err instanceof ApiClientError
          ? err.message
          : "Failed to generate journey weather report."
      );
    } finally {
      setLoading(false);
    }
  };

  const ov = report?.journey_overview;
  const sum = report?.journey_summary;
  const routeInfo = report?.route_information;

  return (
    <div className="space-y-6">
      {/* Header & Journey Input Panel */}
      <div className="rounded-xl border border-slate-800 bg-gradient-to-br from-navy-900 via-navy-900 to-slate-900/90 p-5 shadow-sm">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h1 className="text-lg font-semibold tracking-tight text-white">
                Journey Weather Intelligence
              </h1>
              <span className="rounded-md border border-sky-500/30 bg-sky-500/10 px-2 py-0.5 text-[11px] font-medium text-sky-300">
                Sri Lanka Driving Route Forecasts
              </span>
            </div>
            <p className="mt-1 text-xs text-slate-400">
              Select an origin, destination, optional stops, and departure time
              (Asia/Colombo) to inspect model-estimated weather along your road
              route.
            </p>
          </div>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="grid grid-cols-1 gap-3 lg:grid-cols-11 lg:items-end">
            <div className="lg:col-span-5">
              <LocationSearchInput
                id="journey-origin"
                label="Origin"
                placeholder="Search starting city or town..."
                value={origin}
                onChange={setOrigin}
              />
            </div>

            <div className="flex justify-center lg:col-span-1 lg:pb-1">
              <button
                type="button"
                onClick={handleSwap}
                title="Swap Origin and Destination"
                aria-label="Swap origin and destination"
                className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-slate-700 bg-navy-950 text-slate-300 hover:bg-slate-800 hover:text-white"
              >
                <ArrowLeftRight className="h-3.5 w-3.5" />
              </button>
            </div>

            <div className="lg:col-span-5">
              <LocationSearchInput
                id="journey-destination"
                label="Destination"
                placeholder="Search destination city or town..."
                value={destination}
                onChange={setDestination}
              />
            </div>
          </div>

          {/* Optional Intermediate Stops */}
          {stops.length > 0 && (
            <div className="grid grid-cols-1 gap-3 md:grid-cols-2 lg:grid-cols-3">
              {stops.map((st, idx) => (
                <LocationSearchInput
                  key={`stop-${idx}`}
                  id={`journey-stop-${idx}`}
                  label={`Intermediate Stop ${idx + 1}`}
                  value={st}
                  onChange={(loc) =>
                    setStops((prev) =>
                      prev.map((item, i) => (i === idx ? loc : item))
                    )
                  }
                  onRemove={() =>
                    setStops((prev) => prev.filter((_, i) => i !== idx))
                  }
                />
              ))}
            </div>
          )}

          {/* Departure Date/Time & Actions */}
          <div className="flex flex-wrap items-end justify-between gap-4 border-t border-slate-800/80 pt-4">
            <div className="flex flex-wrap items-end gap-3">
              <div>
                <label
                  htmlFor="dep-date"
                  className="mb-1 block text-xs font-medium text-slate-300"
                >
                  Departure Date (IST)
                </label>
                <input
                  id="dep-date"
                  type="date"
                  value={departureDate}
                  onChange={(e) => setDepartureDate(e.target.value)}
                  className="rounded-lg border border-slate-700 bg-navy-950 px-3 py-1.5 text-xs text-slate-100 focus:border-sky-500 focus:outline-none"
                />
              </div>

              <div>
                <label
                  htmlFor="dep-time"
                  className="mb-1 block text-xs font-medium text-slate-300"
                >
                  Departure Time (IST)
                </label>
                <input
                  id="dep-time"
                  type="time"
                  value={departureTime}
                  onChange={(e) => setDepartureTime(e.target.value)}
                  className="rounded-lg border border-slate-700 bg-navy-950 px-3 py-1.5 text-xs text-slate-100 focus:border-sky-500 focus:outline-none"
                />
              </div>

              <div>
                <span className="mb-1 block text-xs font-medium text-slate-300">
                  Travel Mode
                </span>
                <span className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-navy-950 px-3 py-1.5 text-xs text-slate-200">
                  <Navigation className="h-3.5 w-3.5 text-sky-400" />
                  Driving
                </span>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2.5">
              {stops.length < 5 && (
                <button
                  type="button"
                  onClick={handleAddStop}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-navy-950 px-3 py-2 text-xs font-medium text-slate-200 hover:bg-slate-800"
                >
                  <Plus className="h-3.5 w-3.5" />
                  Add Stop ({stops.length}/5)
                </button>
              )}

              <button
                type="submit"
                disabled={!canSubmit}
                className="inline-flex items-center gap-2 rounded-lg bg-sky-600 px-4 py-2 text-xs font-semibold text-white shadow-sm hover:bg-sky-500 disabled:cursor-not-allowed disabled:opacity-50"
              >
                {loading ? (
                  <>
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    Generating Report...
                  </>
                ) : (
                  <>
                    <CalendarClock className="h-3.5 w-3.5" />
                    Generate Journey Weather
                  </>
                )}
              </button>
            </div>
          </div>
        </form>
      </div>

      {/* Scientific Caveat Banner */}
      <div className="flex items-start gap-2.5 rounded-xl border border-amber-500/30 bg-amber-950/25 px-4 py-3 text-xs text-amber-200">
        <AlertTriangle
          className="mt-0.5 h-4 w-4 shrink-0 text-amber-400"
          aria-hidden="true"
        />
        <p>
          Route durations and arrival times are static OpenStreetMap-based
          estimates (live traffic and road closures are not modeled). Weather
          values are Open-Meteo NWP model forecasts matched to estimated arrival
          hours—not physical station observations or official warnings.
        </p>
      </div>

      {/* Error State */}
      {error && (
        <div className="flex items-start gap-2.5 rounded-xl border border-rose-500/40 bg-rose-950/35 px-4 py-3 text-xs text-rose-200">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-rose-400" />
          <div>
            <p className="font-semibold text-rose-100">
              Unable to generate journey weather report
            </p>
            <p className="mt-0.5">{error}</p>
          </div>
        </div>
      )}

      {/* Results View */}
      {report && ov && sum && routeInfo ? (
        <>
          {/* Journey Overview */}
          <SectionCard
            title="Journey Overview (Estimated Route & Timing)"
            subtitle={`${ov.origin.name || "Origin"} → ${
              ov.destination.name || "Destination"
            }`}
          >
            <div className="grid grid-cols-2 gap-3 text-xs md:grid-cols-4">
              <OverviewCell
                label="Total Route Distance"
                value={`${ov.total_distance_km.toFixed(1)} km`}
              />
              <OverviewCell
                label="Est. Driving Duration"
                value={`${Math.round(ov.estimated_duration_minutes)} min (static est.)`}
              />
              <OverviewCell
                label="Departure (IST)"
                value={formatColomboDateTime(ov.departure_timestamp)}
              />
              <OverviewCell
                label="Est. Arrival (IST)"
                value={formatColomboDateTime(ov.estimated_arrival_timestamp)}
              />
              <OverviewCell
                label="Routing Provider"
                value={ov.routing_provider}
              />
              <OverviewCell
                label="Weather Provider"
                value={ov.weather_provider}
              />
              <OverviewCell
                label="Route Retrieved"
                value={formatColomboDateTime(ov.route_retrieval_timestamp)}
              />
              <OverviewCell
                label="Forecast Retrieved"
                value={formatColomboDateTime(ov.forecast_retrieval_timestamp)}
              />
            </div>
          </SectionCard>

          {/* Route Map + Summary Split */}
          <div className="grid grid-cols-1 gap-6 xl:grid-cols-12">
            <div className="xl:col-span-7">
              <SectionCard
                title="Road Route & Weather Checkpoints"
                subtitle={`${routeInfo.checkpoint_count} checkpoints along OpenRouteService driving geometry`}
              >
                <JourneyWeatherMap
                  routeGeometry={routeInfo.route_geometry}
                  checkpoints={report.checkpoints}
                  selectedCheckpointIndex={selectedCheckpointIdx}
                  onSelectCheckpoint={setSelectedCheckpointIdx}
                />
              </SectionCard>
            </div>

            <div className="space-y-4 xl:col-span-5">
              <SectionCard
                title="Journey Weather Summary"
                subtitle="Descriptive summary of returned checkpoint model forecasts"
              >
                <div className="grid grid-cols-2 gap-3 text-xs">
                  <OverviewCell
                    label="Temp Range"
                    value={
                      sum.min_temperature_c !== null &&
                      sum.max_temperature_c !== null
                        ? `${sum.min_temperature_c.toFixed(
                            1
                          )} – ${sum.max_temperature_c.toFixed(1)} °C`
                        : "Unavailable"
                    }
                  />
                  <OverviewCell
                    label="Max Forecast Rain"
                    value={formatMetric(sum.max_rain_mm, "mm/h")}
                  />
                  <OverviewCell
                    label="Max Wind Gusts"
                    value={formatMetric(sum.max_wind_gusts_kmh, "km/h")}
                  />
                  <OverviewCell
                    label="Min Visibility"
                    value={formatMetric(sum.min_visibility_m, "m", 0)}
                  />
                </div>

                <ul className="mt-4 space-y-2 text-xs text-slate-300">
                  {sum.highlights.map((h, i) => (
                    <li
                      key={i}
                      className="flex items-start gap-2 rounded-lg border border-slate-800 bg-navy-950/60 px-3 py-2"
                    >
                      <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-sky-400" />
                      <span>{h}</span>
                    </li>
                  ))}
                </ul>
              </SectionCard>

              <SectionCard
                title="Official Sri Lankan Weather Advisories"
                subtitle="Kept strictly separate from Open-Meteo model forecasts"
              >
                <div className="flex items-start justify-between gap-3 rounded-lg border border-slate-800 bg-navy-950/60 p-3 text-xs text-slate-300">
                  <p>{report.official_advisories_separation_note}</p>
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

          {/* Chronological Timeline & Checkpoint Detail */}
          <SectionCard
            title="Checkpoint Weather Timeline & Details"
            subtitle="Click any checkpoint card or map marker to inspect all forecast variables"
          >
            <JourneyTimelineAndCards
              checkpoints={report.checkpoints}
              selectedCheckpointIndex={selectedCheckpointIdx}
              onSelectCheckpoint={setSelectedCheckpointIdx}
            />
          </SectionCard>
        </>
      ) : (
        <div className="rounded-xl border border-dashed border-slate-800 bg-navy-950/50 p-10 text-center text-xs text-slate-400">
          Configure your Sri Lankan origin, destination, and departure time
          above, then click <strong>Generate Journey Weather</strong> to view
          the route map, checkpoint timeline, and weather report.
        </div>
      )}
    </div>
  );
}

function OverviewCell({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg border border-slate-800 bg-navy-950/60 p-3">
      <p className="text-[11px] text-slate-400">{label}</p>
      <p className="mt-0.5 font-medium text-slate-100">{value}</p>
    </div>
  );
}
