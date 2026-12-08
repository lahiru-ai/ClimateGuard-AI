"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  ArrowDown,
  ArrowLeftRight,
  ArrowUp,
  Bookmark,
  BookmarkPlus,
  CalendarClock,
  CloudRain,
  Compass,
  Droplets,
  ExternalLink,
  GripVertical,
  Loader2,
  MapPin,
  Navigation,
  Plus,
  Route,
  ShieldAlert,
  Sun,
  Trash2,
  Wind,
} from "lucide-react";
import type {
  JourneyCheckpointWeather,
  JourneyRouteResponse,
  JourneyWaypointInput,
  JourneyWeatherReportResponse,
  OfficialWarningRecord,
} from "@/lib/types";
import {
  classifyWeatherSeverity,
  deleteSavedJourneyPlan,
  detectRouteHazards,
  loadSavedJourneys,
  saveJourneyPlan,
  SEVERITY_META,
  type SavedJourneyPlan,
} from "@/lib/journey-weather-utils";
import {
  formatColomboDateTime,
  formatColomboTime,
  formatMetric,
} from "@/lib/weather-explorer-utils";
import { LocationSearchInput } from "@/components/LocationSearchInput";
import { WeatherAnimation } from "@/components/WeatherAnimation";

export type PanelTab = "planner" | "weather";

export interface JourneyDetailsPanelProps {
  activeTab: PanelTab;
  onTabChange: (tab: PanelTab) => void;
  origin: JourneyWaypointInput | null;
  destination: JourneyWaypointInput | null;
  stops: (JourneyWaypointInput | null)[];
  departureDate: string;
  departureTime: string;
  onOriginChange: (loc: JourneyWaypointInput | null) => void;
  onDestinationChange: (loc: JourneyWaypointInput | null) => void;
  onStopChange: (index: number, loc: JourneyWaypointInput | null) => void;
  onAddStop: () => void;
  onRemoveStop: (index: number) => void;
  onReorderStop: (fromIndex: number, toIndex: number) => void;
  onSwapOriginDest: () => void;
  onClearRoute: () => void;
  onDepartureDateChange: (val: string) => void;
  onDepartureTimeChange: (val: string) => void;
  onAnalyzeJourney: () => void;
  onLoadSavedPlan: (plan: SavedJourneyPlan) => void;
  routePreview: JourneyRouteResponse | null;
  report: JourneyWeatherReportResponse | null;
  reportStale: boolean;
  routeLoading: boolean;
  weatherLoading: boolean;
  activeWarnings: OfficialWarningRecord[];
  onSelectCheckpoint: (idx: number) => void;
}

function formatDuration(minutes: number): string {
  const mins = Math.round(minutes);
  if (mins < 60) return `${mins} min`;
  const h = Math.floor(mins / 60);
  const m = mins % 60;
  return m > 0 ? `${h}h ${m}m` : `${h}h`;
}

export function JourneyDetailsPanel({
  activeTab,
  onTabChange,
  origin,
  destination,
  stops,
  departureDate,
  departureTime,
  onOriginChange,
  onDestinationChange,
  onStopChange,
  onAddStop,
  onRemoveStop,
  onReorderStop,
  onSwapOriginDest,
  onClearRoute,
  onDepartureDateChange,
  onDepartureTimeChange,
  onAnalyzeJourney,
  onLoadSavedPlan,
  routePreview,
  report,
  reportStale,
  routeLoading,
  weatherLoading,
  activeWarnings,
  onSelectCheckpoint,
}: JourneyDetailsPanelProps) {
  const [savedPlans, setSavedPlans] = useState<SavedJourneyPlan[]>([]);
  const [saveName, setSaveName] = useState("");
  const [showSaveForm, setShowSaveForm] = useState(false);
  const [liveAnnouncement, setLiveAnnouncement] = useState("");
  const [dragIndex, setDragIndex] = useState<number | null>(null);

  useEffect(() => {
    setSavedPlans(loadSavedJourneys());
  }, []);

  const canAnalyze =
    origin !== null &&
    destination !== null &&
    stops.every((s) => s !== null) &&
    Boolean(departureDate) &&
    Boolean(departureTime) &&
    !weatherLoading;

  const validStops = stops.filter(
    (s): s is JourneyWaypointInput => s !== null
  );

  const handleSaveCurrent = (e: React.FormEvent) => {
    e.preventDefault();
    if (!origin || !destination) return;
    const defaultName = `${origin.name || "Origin"} → ${
      destination.name || "Destination"
    }`;
    const plan: SavedJourneyPlan = {
      id: `${Date.now()}`,
      name: saveName.trim() || defaultName,
      savedAt: new Date().toISOString(),
      origin,
      destination,
      stops: validStops,
      departureDate,
      departureTime,
    };
    setSavedPlans(saveJourneyPlan(plan));
    setSaveName("");
    setShowSaveForm(false);
  };

  const handleDeleteSaved = (id: string) => {
    setSavedPlans(deleteSavedJourneyPlan(id));
  };

  const moveStop = (from: number, to: number) => {
    if (to < 0 || to >= stops.length || from === to) return;
    onReorderStop(from, to);
    setLiveAnnouncement(`Moved Stop ${from + 1} to position ${to + 1}.`);
  };

  const activeSegments =
    report?.route_information.route_segments ??
    routePreview?.route_segments ??
    [];
  const totalDistanceKm =
    report?.journey_overview.total_distance_km ??
    routePreview?.total_distance_km ??
    null;
  const totalDurationMin =
    report?.journey_overview.estimated_duration_minutes ??
    routePreview?.estimated_duration_minutes ??
    null;

  const stopCheckpoints: JourneyCheckpointWeather[] = report
    ? report.checkpoints.filter((cp) => cp.checkpoint_type !== "intermediate")
    : [];
  const departureCheckpoint = report?.checkpoints[0] ?? null;
  const routeHazards = report ? detectRouteHazards(report.checkpoints) : [];

  return (
    <div className="flex flex-col overflow-hidden rounded-2xl border border-slate-800 bg-navy-900/95 text-slate-100 shadow-card xl:h-[640px]">
      {/* Polite live region for accessible stop reordering */}
      <span className="sr-only" aria-live="polite">
        {liveAnnouncement}
      </span>

      {/* Top Tabs */}
      <div className="flex items-center border-b border-slate-800 bg-navy-950/80 px-3 pt-2.5">
        <button
          type="button"
          onClick={() => onTabChange("planner")}
          className={`flex-1 border-b-2 px-3 py-2 text-xs font-semibold transition ${
            activeTab === "planner"
              ? "border-sky-500 text-sky-300"
              : "border-transparent text-slate-400 hover:text-slate-200"
          }`}
        >
          Route &amp; Waypoints ({(origin ? 1 : 0) + validStops.length + (destination ? 1 : 0)})
        </button>
        <button
          type="button"
          onClick={() => onTabChange("weather")}
          className={`flex-1 border-b-2 px-3 py-2 text-xs font-semibold transition ${
            activeTab === "weather"
              ? "border-sky-500 text-sky-300"
              : "border-transparent text-slate-400 hover:text-slate-200"
          }`}
        >
          Weather Details
          {routeHazards.length > 0 && (
            <span className="ml-1.5 inline-flex items-center rounded-full bg-rose-500/20 px-1.5 py-0.5 text-[10px] text-rose-300">
              {routeHazards.length}
            </span>
          )}
        </button>
      </div>

      {/* Scrollable Body */}
      <div className="flex-1 space-y-4 overflow-y-auto p-4">
        {activeTab === "planner" ? (
          <>
            {/* Quick Summary Strip if routePreview exists */}
            {totalDistanceKm !== null && totalDurationMin !== null && (
              <div className="flex items-center justify-between gap-2 rounded-xl border border-slate-800 bg-navy-950/70 px-3 py-2 text-xs">
                <div className="flex items-center gap-2 text-slate-200">
                  <Route className="h-4 w-4 text-sky-400" />
                  <span className="font-semibold">
                    {totalDistanceKm.toFixed(1)} km
                  </span>
                  <span className="text-slate-500">·</span>
                  <span>~{formatDuration(totalDurationMin)}</span>
                </div>
                {routeLoading ? (
                  <span className="inline-flex items-center gap-1 text-[11px] text-sky-300">
                    <Loader2 className="h-3 w-3 animate-spin" />
                    Updating...
                  </span>
                ) : (
                  <span className="text-[11px] text-emerald-300">
                    Route ready
                  </span>
                )}
              </div>
            )}

            {/* Origin */}
            <div className="rounded-xl border border-emerald-500/25 bg-navy-950/60 p-3">
              <div className="mb-1.5 flex items-center justify-between">
                <span className="inline-flex items-center gap-1.5 text-[11px] font-semibold text-emerald-300">
                  <span className="inline-flex h-4 w-4 items-center justify-center rounded-full bg-emerald-600 text-[9px] font-bold text-white">
                    A
                  </span>
                  Starting Point
                </span>
                <button
                  type="button"
                  onClick={onSwapOriginDest}
                  disabled={!origin && !destination}
                  className="inline-flex items-center gap-1 rounded px-1.5 py-0.5 text-[10px] text-slate-400 hover:bg-slate-800 hover:text-white disabled:opacity-40"
                  title="Swap Origin and Destination"
                >
                  <ArrowLeftRight className="h-3 w-3" />
                  Swap
                </button>
              </div>
              <LocationSearchInput
                id="journey-origin"
                label="Search or click map"
                placeholder="Search starting city or click map..."
                value={origin}
                onChange={onOriginChange}
                onRemove={origin ? () => onOriginChange(null) : undefined}
              />
            </div>

            {/* Intermediate Stops (Reorderable) */}
            {stops.length > 0 && (
              <div className="space-y-2">
                <div className="flex items-center justify-between text-[11px] font-medium text-slate-400">
                  <span>Intermediate Stops ({stops.length}/20)</span>
                  <span>Drag or use arrows to reorder</span>
                </div>
                {stops.map((st, idx) => (
                  <div
                    key={`stop-card-${idx}`}
                    draggable
                    onDragStart={() => setDragIndex(idx)}
                    onDragOver={(e) => e.preventDefault()}
                    onDrop={() => {
                      if (dragIndex !== null && dragIndex !== idx) {
                        moveStop(dragIndex, idx);
                      }
                      setDragIndex(null);
                    }}
                    onDragEnd={() => setDragIndex(null)}
                    className={`rounded-xl border p-3 transition ${
                      dragIndex === idx
                        ? "border-amber-400/70 bg-slate-800/80 shadow-lg"
                        : "border-amber-500/25 bg-navy-950/60"
                    }`}
                  >
                    <div className="mb-1.5 flex items-center justify-between gap-2">
                      <div className="flex items-center gap-1.5">
                        <span
                          className="cursor-grab touch-none select-none text-slate-500 hover:text-slate-300"
                          title="Drag to reorder"
                        >
                          <GripVertical className="h-3.5 w-3.5" />
                        </span>
                        <span className="inline-flex h-4 w-4 items-center justify-center rounded-full bg-amber-600 text-[9px] font-bold text-white">
                          {idx + 1}
                        </span>
                        <span className="text-[11px] font-semibold text-amber-300">
                          Stop {idx + 1}
                        </span>
                      </div>
                      <div className="flex items-center gap-1">
                        <button
                          type="button"
                          onClick={() => moveStop(idx, idx - 1)}
                          disabled={idx === 0}
                          aria-label={`Move Stop ${idx + 1} up`}
                          className="rounded p-1 text-slate-400 hover:bg-slate-800 hover:text-white disabled:opacity-30"
                        >
                          <ArrowUp className="h-3 w-3" />
                        </button>
                        <button
                          type="button"
                          onClick={() => moveStop(idx, idx + 1)}
                          disabled={idx === stops.length - 1}
                          aria-label={`Move Stop ${idx + 1} down`}
                          className="rounded p-1 text-slate-400 hover:bg-slate-800 hover:text-white disabled:opacity-30"
                        >
                          <ArrowDown className="h-3 w-3" />
                        </button>
                      </div>
                    </div>
                    <LocationSearchInput
                      id={`journey-stop-${idx}`}
                      label="Stop location"
                      placeholder="Search stop or click map..."
                      value={st}
                      onChange={(loc) => onStopChange(idx, loc)}
                      onRemove={() => onRemoveStop(idx)}
                    />
                  </div>
                ))}
              </div>
            )}

            {/* Destination */}
            <div className="rounded-xl border border-rose-500/25 bg-navy-950/60 p-3">
              <div className="mb-1.5 flex items-center justify-between">
                <span className="inline-flex items-center gap-1.5 text-[11px] font-semibold text-rose-300">
                  <span className="inline-flex h-4 w-4 items-center justify-center rounded-full bg-rose-600 text-[9px] font-bold text-white">
                    B
                  </span>
                  Destination
                </span>
              </div>
              <LocationSearchInput
                id="journey-destination"
                label="Search or click map"
                placeholder="Search destination city or click map..."
                value={destination}
                onChange={onDestinationChange}
                onRemove={
                  destination ? () => onDestinationChange(null) : undefined
                }
              />
            </div>

            {/* Departure Date & Time */}
            <div className="grid grid-cols-2 gap-2.5">
              <div>
                <label
                  htmlFor="dep-date"
                  className="mb-1 block text-[11px] font-medium text-slate-300"
                >
                  Departure Date (IST)
                </label>
                <input
                  id="dep-date"
                  type="date"
                  value={departureDate}
                  onChange={(e) => onDepartureDateChange(e.target.value)}
                  className="w-full rounded-lg border border-slate-700 bg-navy-950 px-2.5 py-1.5 text-xs text-slate-100 focus:border-sky-500 focus:outline-none"
                />
              </div>
              <div>
                <label
                  htmlFor="dep-time"
                  className="mb-1 block text-[11px] font-medium text-slate-300"
                >
                  Departure Time (IST)
                </label>
                <input
                  id="dep-time"
                  type="time"
                  value={departureTime}
                  onChange={(e) => onDepartureTimeChange(e.target.value)}
                  className="w-full rounded-lg border border-slate-700 bg-navy-950 px-2.5 py-1.5 text-xs text-slate-100 focus:border-sky-500 focus:outline-none"
                />
              </div>
            </div>

            {/* Action Buttons */}
            <div className="flex flex-wrap items-center gap-2 pt-1">
              {stops.length < 20 && (
                <button
                  type="button"
                  onClick={onAddStop}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-navy-950 px-3 py-2 text-xs font-medium text-slate-200 hover:bg-slate-800"
                >
                  <Plus className="h-3.5 w-3.5" />
                  Add Stop
                </button>
              )}
              <button
                type="button"
                onClick={onClearRoute}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-navy-950 px-3 py-2 text-xs font-medium text-slate-300 hover:border-rose-500/40 hover:text-rose-300"
              >
                <Trash2 className="h-3.5 w-3.5" />
                Clear Route
              </button>
              <button
                type="button"
                onClick={onAnalyzeJourney}
                disabled={!canAnalyze}
                className="ml-auto inline-flex flex-1 items-center justify-center gap-2 rounded-lg bg-sky-600 px-4 py-2 text-xs font-semibold text-white shadow-sm hover:bg-sky-500 disabled:cursor-not-allowed disabled:opacity-50"
              >
                {weatherLoading ? (
                  <>
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    Analyzing...
                  </>
                ) : (
                  <>
                    <CalendarClock className="h-3.5 w-3.5" />
                    Analyze Journey
                  </>
                )}
              </button>
            </div>

            {reportStale && (
              <div className="rounded-lg border border-amber-500/30 bg-amber-950/30 px-3 py-2 text-[11px] text-amber-200">
                Route waypoints changed. Click <strong>Analyze Journey</strong> to
                refresh weather forecasts for the updated route.
              </div>
            )}

            {/* Saved Journeys */}
            <div className="border-t border-slate-800 pt-3">
              <div className="flex items-center justify-between">
                <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-200">
                  <Bookmark className="h-3.5 w-3.5 text-sky-400" />
                  Saved Journeys ({savedPlans.length})
                </span>
                {origin && destination && (
                  <button
                    type="button"
                    onClick={() => setShowSaveForm((prev) => !prev)}
                    className="inline-flex items-center gap-1 rounded-md border border-slate-700 bg-navy-950 px-2 py-1 text-[11px] text-sky-300 hover:bg-slate-800"
                  >
                    <BookmarkPlus className="h-3 w-3" />
                    Save Current
                  </button>
                )}
              </div>

              {showSaveForm && (
                <form
                  onSubmit={handleSaveCurrent}
                  className="mt-2 flex items-center gap-2"
                >
                  <input
                    type="text"
                    value={saveName}
                    onChange={(e) => setSaveName(e.target.value)}
                    placeholder={`${origin?.name || "Origin"} → ${
                      destination?.name || "Dest"
                    }`}
                    className="flex-1 rounded-lg border border-slate-700 bg-navy-950 px-2.5 py-1.5 text-xs text-slate-100 focus:border-sky-500 focus:outline-none"
                  />
                  <button
                    type="submit"
                    className="rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-500"
                  >
                    Save
                  </button>
                </form>
              )}

              {savedPlans.length > 0 && (
                <div className="mt-2 space-y-1.5">
                  {savedPlans.map((plan) => (
                    <div
                      key={plan.id}
                      className="flex items-center justify-between gap-2 rounded-lg border border-slate-800 bg-navy-950/60 px-2.5 py-1.5 text-xs"
                    >
                      <button
                        type="button"
                        onClick={() => onLoadSavedPlan(plan)}
                        className="min-w-0 flex-1 text-left hover:text-sky-300"
                      >
                        <p className="truncate font-medium text-slate-200">
                          {plan.name}
                        </p>
                        <p className="text-[10px] text-slate-400">
                          {plan.stops.length} stop(s) · {plan.departureDate}{" "}
                          {plan.departureTime}
                        </p>
                      </button>
                      <button
                        type="button"
                        onClick={() => handleDeleteSaved(plan.id)}
                        aria-label={`Delete saved journey ${plan.name}`}
                        className="rounded p-1 text-slate-500 hover:bg-slate-800 hover:text-rose-400"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </>
        ) : (
          /* Weather Details Tab */
          <div className="space-y-4">
            {!report && !routePreview ? (
              <div className="rounded-xl border border-dashed border-slate-800 p-6 text-center text-xs text-slate-400">
                Select a starting point and destination on the map or search bar,
                then click <strong>Analyze Journey</strong> to view weather
                details.
              </div>
            ) : (
              <>
                {/* Journey Overview */}
                <div className="rounded-xl border border-slate-800 bg-navy-950/70 p-3">
                  <div className="mb-2 flex items-center justify-between">
                    <h3 className="text-xs font-semibold text-white">
                      Journey Overview
                    </h3>
                    <span className="inline-flex items-center gap-1 text-[10px] text-slate-400">
                      <Navigation className="h-3 w-3 text-sky-400" />
                      Driving
                    </span>
                  </div>
                  <div className="grid grid-cols-2 gap-2 text-xs">
                    <div className="rounded-lg border border-slate-800/80 bg-navy-900/70 p-2">
                      <p className="text-[10px] text-slate-400">Distance</p>
                      <p className="font-semibold text-white">
                        {totalDistanceKm !== null
                          ? `${totalDistanceKm.toFixed(1)} km`
                          : "—"}
                      </p>
                    </div>
                    <div className="rounded-lg border border-slate-800/80 bg-navy-900/70 p-2">
                      <p className="text-[10px] text-slate-400">Est. Duration</p>
                      <p className="font-semibold text-white">
                        {totalDurationMin !== null
                          ? formatDuration(totalDurationMin)
                          : "—"}
                      </p>
                    </div>
                    {report && (
                      <>
                        <div className="rounded-lg border border-slate-800/80 bg-navy-900/70 p-2">
                          <p className="text-[10px] text-slate-400">
                            Departure (IST)
                          </p>
                          <p className="font-medium text-slate-200">
                            {formatColomboTime(
                              report.journey_overview.departure_timestamp
                            )}
                          </p>
                        </div>
                        <div className="rounded-lg border border-slate-800/80 bg-navy-900/70 p-2">
                          <p className="text-[10px] text-slate-400">
                            Est. Arrival (IST)
                          </p>
                          <p className="font-medium text-slate-200">
                            {formatColomboTime(
                              report.journey_overview.estimated_arrival_timestamp
                            )}
                          </p>
                        </div>
                      </>
                    )}
                  </div>

                  {/* Route Segments */}
                  {activeSegments.length > 0 && (
                    <div className="mt-3 space-y-1.5 border-t border-slate-800 pt-2.5">
                      <p className="text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                        Route Segments ({activeSegments.length})
                      </p>
                      {activeSegments.map((seg) => (
                        <div
                          key={seg.segment_index}
                          className="flex items-center justify-between gap-2 text-[11px] text-slate-300"
                        >
                          <span className="truncate">
                            {seg.from_label} → {seg.to_label}
                          </span>
                          <span className="shrink-0 font-mono text-slate-400">
                            {seg.distance_km.toFixed(1)} km ·{" "}
                            {formatDuration(seg.duration_minutes)}
                          </span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                {!report && routePreview && (
                  <div className="rounded-xl border border-sky-500/30 bg-sky-950/25 p-3 text-xs text-sky-200">
                    <p>
                      Route preview ready ({routePreview.checkpoint_count}{" "}
                      checkpoints). Click <strong>Analyze Journey</strong> to
                      fetch live Open-Meteo forecasts.
                    </p>
                    <button
                      type="button"
                      onClick={onAnalyzeJourney}
                      disabled={!canAnalyze}
                      className="mt-2 inline-flex items-center gap-1.5 rounded-lg bg-sky-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-sky-500 disabled:opacity-50"
                    >
                      <CalendarClock className="h-3.5 w-3.5" />
                      Analyze Journey Weather
                    </button>
                  </div>
                )}

                {/* Departure-Time Forecast */}
                {departureCheckpoint && (
                  <div className="rounded-xl border border-slate-800 bg-navy-950/70 p-3">
                    <div className="mb-2 flex items-center justify-between">
                      <h3 className="text-xs font-semibold text-white">
                        Departure-Time Forecast
                      </h3>
                      <span className="text-[10px] text-slate-400">
                        {formatColomboDateTime(
                          departureCheckpoint.estimated_arrival_timestamp
                        )}
                      </span>
                    </div>
                    {departureCheckpoint.weather ? (
                      <div className="space-y-2.5">
                        <div className="flex items-center justify-between gap-2">
                          <div className="flex items-center gap-2">
                            <WeatherAnimation
                              condition={
                                departureCheckpoint.weather.weather_condition
                              }
                              weatherCode={
                                departureCheckpoint.weather.weather_code
                              }
                              temperature={
                                departureCheckpoint.weather.temperature_c
                              }
                              size="sm"
                            />
                            <div>
                              <p className="text-xs font-semibold text-white">
                                {departureCheckpoint.label}
                              </p>
                              <p className="text-[11px] text-slate-300">
                                {departureCheckpoint.weather
                                  .weather_condition || "Forecast"}
                              </p>
                            </div>
                          </div>
                          <span className="text-lg font-bold text-amber-300">
                            {formatMetric(
                              departureCheckpoint.weather.temperature_c,
                              "°C"
                            )}
                          </span>
                        </div>
                        <div className="grid grid-cols-3 gap-1.5 text-[11px] text-slate-300">
                          <span className="inline-flex items-center gap-1">
                            <CloudRain className="h-3 w-3 text-sky-400" />
                            {formatMetric(
                              departureCheckpoint.weather.rain_mm,
                              "mm"
                            )}
                          </span>
                          <span className="inline-flex items-center gap-1">
                            <Droplets className="h-3 w-3 text-indigo-400" />
                            {formatMetric(
                              departureCheckpoint.weather
                                .relative_humidity_pct,
                              "%",
                              0
                            )}
                          </span>
                          <span className="inline-flex items-center gap-1">
                            <Wind className="h-3 w-3 text-emerald-400" />
                            {formatMetric(
                              departureCheckpoint.weather.wind_speed_kmh,
                              "km/h",
                              0
                            )}
                          </span>
                          <span className="inline-flex items-center gap-1">
                            <Compass className="h-3 w-3 text-sky-300" />
                            Prob{" "}
                            {formatMetric(
                              departureCheckpoint.weather
                                .precipitation_probability_pct,
                              "%",
                              0
                            )}
                          </span>
                          <span className="inline-flex items-center gap-1">
                            <Sun className="h-3 w-3 text-yellow-400" />
                            UV{" "}
                            {formatMetric(
                              departureCheckpoint.weather.uv_index,
                              "",
                              1
                            )}
                          </span>
                        </div>
                      </div>
                    ) : (
                      <p className="text-xs text-slate-400">
                        Departure forecast unavailable.
                      </p>
                    )}
                  </div>
                )}

                {/* Stop-by-Stop Forecasts */}
                {stopCheckpoints.length > 0 && (
                  <div className="space-y-2">
                    <h3 className="text-xs font-semibold text-white">
                      Weather at Waypoints ({stopCheckpoints.length})
                    </h3>
                    {stopCheckpoints.map((cp) => {
                      const sev = classifyWeatherSeverity(cp.weather);
                      const meta = SEVERITY_META[sev];
                      return (
                        <button
                          key={`wp-${cp.checkpoint_index}`}
                          type="button"
                          onClick={() => onSelectCheckpoint(cp.checkpoint_index)}
                          className="w-full rounded-xl border border-slate-800 bg-navy-950/70 p-2.5 text-left transition hover:border-slate-700 hover:bg-slate-900/70"
                        >
                          <div className="flex items-center justify-between gap-2">
                            <div className="flex min-w-0 items-center gap-1.5">
                              <MapPin className="h-3.5 w-3.5 shrink-0 text-sky-400" />
                              <span className="truncate text-xs font-semibold text-white">
                                {cp.label}
                              </span>
                            </div>
                            <span
                              className={`shrink-0 rounded border px-1.5 py-0.5 text-[10px] font-medium ${meta.badgeClass}`}
                            >
                              {meta.shortLabel}
                            </span>
                          </div>
                          <p className="mt-0.5 text-[10px] text-slate-400">
                            ETA {formatColomboTime(cp.estimated_arrival_timestamp)}{" "}
                            IST · {cp.distance_from_origin_km.toFixed(1)} km
                          </p>
                          {cp.weather && (
                            <div className="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-slate-300">
                              <span className="font-semibold text-amber-300">
                                {formatMetric(cp.weather.temperature_c, "°C")}
                              </span>
                              <span>
                                {cp.weather.weather_condition || "Forecast"}
                              </span>
                              <span className="text-sky-300">
                                Rain {formatMetric(cp.weather.rain_mm, "mm")}
                              </span>
                              <span className="text-indigo-300">
                                Prob{" "}
                                {formatMetric(
                                  cp.weather.precipitation_probability_pct,
                                  "%",
                                  0
                                )}
                              </span>
                              <span className="text-emerald-300">
                                Wind{" "}
                                {formatMetric(
                                  cp.weather.wind_speed_kmh,
                                  "km/h",
                                  0
                                )}
                              </span>
                              <span className="text-yellow-300">
                                UV {formatMetric(cp.weather.uv_index, "", 1)}
                              </span>
                            </div>
                          )}
                        </button>
                      );
                    })}
                  </div>
                )}

                {/* Severe Weather Hazards & Official Warnings */}
                <div className="space-y-2 rounded-xl border border-slate-800 bg-navy-950/70 p-3">
                  <div className="flex items-center justify-between">
                    <h3 className="inline-flex items-center gap-1.5 text-xs font-semibold text-white">
                      <ShieldAlert className="h-3.5 w-3.5 text-amber-400" />
                      Severe Weather &amp; Advisories
                    </h3>
                    <Link
                      href="/warning-centre"
                      className="inline-flex items-center gap-1 text-[10px] text-sky-400 hover:underline"
                    >
                      Warning Centre
                      <ExternalLink className="h-2.5 w-2.5" />
                    </Link>
                  </div>

                  {routeHazards.length > 0 ? (
                    <div className="space-y-1.5">
                      {routeHazards.map((hz, i) => (
                        <button
                          key={`hz-${i}`}
                          type="button"
                          onClick={() => onSelectCheckpoint(hz.checkpointIndex)}
                          className={`w-full rounded-lg border px-2.5 py-2 text-left text-[11px] ${
                            hz.severity === "severe"
                              ? "border-rose-500/40 bg-rose-950/35 text-rose-200"
                              : "border-orange-500/40 bg-orange-950/30 text-orange-200"
                          }`}
                        >
                          <p className="font-semibold">
                            {hz.label}: {hz.title}
                          </p>
                          <p className="mt-0.5 text-[10px] opacity-90">
                            {hz.detail}
                          </p>
                        </button>
                      ))}
                    </div>
                  ) : (
                    report && (
                      <p className="text-[11px] text-emerald-300/90">
                        No severe model-forecast weather hazards detected along
                        checkpoints.
                      </p>
                    )
                  )}

                  {activeWarnings.length > 0 && (
                    <div className="space-y-1.5 border-t border-slate-800 pt-2">
                      <p className="text-[10px] font-semibold uppercase tracking-wider text-amber-300">
                        Official Active Sri Lanka Advisories (
                        {activeWarnings.length})
                      </p>
                      {activeWarnings.slice(0, 3).map((w) => (
                        <div
                          key={w.warning_id}
                          className="rounded-lg border border-amber-500/30 bg-amber-950/25 px-2.5 py-1.5 text-[11px] text-amber-100"
                        >
                          <div className="flex items-center gap-1.5 font-semibold">
                            <AlertTriangle className="h-3 w-3 shrink-0 text-amber-400" />
                            <span className="truncate">{w.official_warning_title}</span>
                          </div>
                          <p className="mt-0.5 text-[10px] text-amber-200/80">
                            {w.issuing_authority}
                            {w.warning_level ? ` · ${w.warning_level.toUpperCase()}` : ""}
                          </p>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
