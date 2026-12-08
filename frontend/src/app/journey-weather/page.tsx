"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import dynamic from "next/dynamic";
import Link from "next/link";
import { AlertTriangle, ExternalLink, Info } from "lucide-react";
import { ApiClientError, climateGuardApi } from "@/lib/api-client";
import type {
  JourneyRouteResponse,
  JourneyWaypointInput,
  JourneyWeatherReportResponse,
  OfficialWarningRecord,
} from "@/lib/types";
import type { SavedJourneyPlan } from "@/lib/journey-weather-utils";
import {
  formatColomboDateTime,
  formatMetric,
} from "@/lib/weather-explorer-utils";
import type { MapClickMode } from "@/components/JourneyWeatherMap";
import {
  JourneyDetailsPanel,
  type PanelTab,
} from "@/components/JourneyDetailsPanel";
import { JourneyTimelineAndCards } from "@/components/JourneyTimelineAndCards";
import { SectionCard } from "@/components/StatusPrimitives";
import { AiExplainButton } from "@/components/AiExplainButton";
import { useExperience } from "@/components/ExperienceContext";

const JourneyWeatherMap = dynamic(
  () => import("@/components/JourneyWeatherMap"),
  {
    ssr: false,
    loading: () => (
      <div className="flex h-[460px] items-center justify-center rounded-xl border border-slate-800 bg-navy-950 text-xs text-slate-400 lg:h-[640px]">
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
  const { viewMode, setActivePageContext } = useExperience();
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
  const [clickMode, setClickMode] = useState<MapClickMode>("auto");
  const [activeTab, setActiveTab] = useState<PanelTab>("planner");

  const [routePreview, setRoutePreview] = useState<JourneyRouteResponse | null>(
    null
  );
  const [routeLoading, setRouteLoading] = useState(false);
  const [weatherLoading, setWeatherLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [report, setReport] = useState<JourneyWeatherReportResponse | null>(
    null
  );
  const [reportStale, setReportStale] = useState(false);
  const [selectedCheckpointIdx, setSelectedCheckpointIdx] = useState<
    number | null
  >(0);
  const [activeWarnings, setActiveWarnings] = useState<OfficialWarningRecord[]>([]);

  const routeAbortRef = useRef<AbortController | null>(null);

  // Load active Sri Lankan official warnings (non-blocking)
  useEffect(() => {
    climateGuardApi
      .listWarnings({ status: "active" })
      .then((res) => setActiveWarnings(res.warnings || []))
      .catch(() => {
        // Official warnings are supplemental; never block journey planning
      });
  }, []);

  useEffect(() => {
    if (!report) return;
    const o = report.journey_overview;
    const s = report.journey_summary;
    setActivePageContext({
      route: "/journey-weather",
      title: "Journey Weather",
      summary: `${o.origin.name || "Origin"} to ${o.destination.name || "Destination"} (${o.total_distance_km.toFixed(1)} km): Temp ${s.min_temperature_c ?? "N/A"}–${s.max_temperature_c ?? "N/A"}°C, max rain ${s.max_rain_mm ?? "N/A"} mm, rainy checkpoints ${s.rain_checkpoint_count}/${s.checkpoints_total}`,
    });
  }, [report, setActivePageContext]);

  // Mark existing weather report stale when waypoints change
  const markWaypointsChanged = useCallback(() => {
    setError(null);
    setReportStale((prev) => (report !== null ? true : prev));
  }, [report]);

  // Automatic debounced driving route preview whenever waypoints are valid
  useEffect(() => {
    if (!origin || !destination || stops.some((s) => s === null)) {
      setRoutePreview(null);
      return;
    }

    const timer = setTimeout(async () => {
      routeAbortRef.current?.abort();
      const controller = new AbortController();
      routeAbortRef.current = controller;

      setRouteLoading(true);
      setError(null);
      const depIso =
        departureDate && departureTime
          ? `${departureDate}T${departureTime}:00+05:30`
          : undefined;

      try {
        const res = await climateGuardApi.calculateJourneyRoute(
          {
            origin,
            destination,
            stops: stops.filter((s): s is JourneyWaypointInput => s !== null),
            departure_time: depIso,
            travel_mode: "driving",
          },
          controller.signal
        );
        if (!controller.signal.aborted) {
          setRoutePreview(res);
        }
      } catch (err: unknown) {
        if (err instanceof DOMException && err.name === "AbortError") return;
        setRoutePreview(null);
        setError(
          err instanceof ApiClientError
            ? err.message
            : "Unable to calculate driving route for the selected points."
        );
      } finally {
        if (!controller.signal.aborted) {
          setRouteLoading(false);
        }
      }
    }, 350);

    return () => {
      clearTimeout(timer);
      routeAbortRef.current?.abort();
    };
  }, [origin, destination, stops, departureDate, departureTime]);

  const handleMapClick = useCallback(
    (lat: number, lon: number) => {
      const pinLabel = `Pin (${lat.toFixed(3)}, ${lon.toFixed(3)})`;
      const wp: JourneyWaypointInput = {
        latitude: lat,
        longitude: lon,
        name: pinLabel,
      };
      markWaypointsChanged();

      if (clickMode === "origin" || (clickMode === "auto" && !origin)) {
        setOrigin({ ...wp, name: `Start (${lat.toFixed(3)}, ${lon.toFixed(3)})` });
        return;
      }
      if (
        clickMode === "destination" ||
        (clickMode === "auto" && !destination)
      ) {
        setDestination({
          ...wp,
          name: `Dest (${lat.toFixed(3)}, ${lon.toFixed(3)})`,
        });
        return;
      }

      // Add intermediate stop (if there is an empty slot, fill it first)
      setStops((prev) => {
        const emptyIdx = prev.findIndex((s) => s === null);
        if (emptyIdx !== -1) {
          const next = [...prev];
          next[emptyIdx] = {
            ...wp,
            name: `Stop ${emptyIdx + 1} (${lat.toFixed(3)}, ${lon.toFixed(3)})`,
          };
          return next;
        }
        if (prev.length >= 20) return prev;
        return [
          ...prev,
          {
            ...wp,
            name: `Stop ${prev.length + 1} (${lat.toFixed(3)}, ${lon.toFixed(3)})`,
          },
        ];
      });
    },
    [clickMode, origin, destination, markWaypointsChanged]
  );

  const handleOriginChange = (loc: JourneyWaypointInput | null) => {
    setOrigin(loc);
    markWaypointsChanged();
  };

  const handleDestinationChange = (loc: JourneyWaypointInput | null) => {
    setDestination(loc);
    markWaypointsChanged();
  };

  const handleStopChange = (idx: number, loc: JourneyWaypointInput | null) => {
    setStops((prev) => prev.map((item, i) => (i === idx ? loc : item)));
    markWaypointsChanged();
  };

  const handleAddStop = () => {
    if (stops.length < 20) {
      setStops((prev) => [...prev, null]);
    }
  };

  const handleRemoveStop = (idx: number) => {
    setStops((prev) => prev.filter((_, i) => i !== idx));
    markWaypointsChanged();
  };

  const handleReorderStop = (fromIdx: number, toIdx: number) => {
    setStops((prev) => {
      if (
        fromIdx < 0 ||
        toIdx < 0 ||
        fromIdx >= prev.length ||
        toIdx >= prev.length
      ) {
        return prev;
      }
      const next = [...prev];
      const [moved] = next.splice(fromIdx, 1);
      next.splice(toIdx, 0, moved);
      return next;
    });
    markWaypointsChanged();
  };

  const handleMoveOrigin = (lat: number, lon: number) => {
    setOrigin((prev) => ({
      latitude: lat,
      longitude: lon,
      name: prev?.name?.startsWith("Start (")
        ? `Start (${lat.toFixed(3)}, ${lon.toFixed(3)})`
        : prev?.name || `Start (${lat.toFixed(3)}, ${lon.toFixed(3)})`,
    }));
    markWaypointsChanged();
  };

  const handleMoveDestination = (lat: number, lon: number) => {
    setDestination((prev) => ({
      latitude: lat,
      longitude: lon,
      name: prev?.name?.startsWith("Dest (")
        ? `Dest (${lat.toFixed(3)}, ${lon.toFixed(3)})`
        : prev?.name || `Dest (${lat.toFixed(3)}, ${lon.toFixed(3)})`,
    }));
    markWaypointsChanged();
  };

  const handleMoveStop = (idx: number, lat: number, lon: number) => {
    setStops((prev) =>
      prev.map((item, i) =>
        i === idx
          ? {
              latitude: lat,
              longitude: lon,
              name: item?.name?.startsWith("Stop ")
                ? `Stop ${idx + 1} (${lat.toFixed(3)}, ${lon.toFixed(3)})`
                : item?.name || `Stop ${idx + 1}`,
            }
          : item
      )
    );
    markWaypointsChanged();
  };

  const handleSwap = () => {
    const prevOrigin = origin;
    setOrigin(destination);
    setDestination(prevOrigin);
    markWaypointsChanged();
  };

  const handleClearRoute = () => {
    setOrigin(null);
    setDestination(null);
    setStops([]);
    setRoutePreview(null);
    setReport(null);
    setReportStale(false);
    setError(null);
    setClickMode("auto");
    setActiveTab("planner");
  };

  const handleLoadSavedPlan = (plan: SavedJourneyPlan) => {
    setOrigin(plan.origin);
    setDestination(plan.destination);
    setStops(plan.stops);
    setDepartureDate(plan.departureDate);
    setDepartureTime(plan.departureTime);
    setReport(null);
    setReportStale(false);
    setError(null);
  };

  const handleAnalyzeJourney = async () => {
    if (!origin || !destination || stops.some((s) => s === null)) return;

    setWeatherLoading(true);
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
      setReportStale(false);
      setSelectedCheckpointIdx(0);
      setActiveTab("weather");
    } catch (err: unknown) {
      setError(
        err instanceof ApiClientError
          ? err.message
          : "Failed to generate journey weather report."
      );
    } finally {
      setWeatherLoading(false);
    }
  };

  const activeGeometry =
    !reportStale && report
      ? report.route_information.route_geometry
      : routePreview?.route_geometry ?? null;

  const activeCheckpoints = !reportStale && report ? report.checkpoints : [];
  const ov = report?.journey_overview;
  const sum = report?.journey_summary;

  return (
    <div className="space-y-5">
      {/* Compact Header */}
      <div className="rounded-2xl border border-slate-200/90 bg-gradient-to-br from-forest-900 via-forest-900 to-navy-900 p-4 text-white shadow-card dark:border-slate-800 sm:p-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-lg font-bold tracking-tight text-white">
                Journey Weather Intelligence
              </h2>
              <span className="rounded-full border border-skytech-400/30 bg-skytech-500/15 px-2.5 py-0.5 text-[11px] font-medium text-skytech-400">
                Interactive Route &amp; Weather Planner
              </span>
            </div>
            <p className="mt-1 text-xs text-slate-300">
              Click anywhere on the map or search Sri Lankan locations to set
              your start, intermediate stops, and destination. Drag markers to
              refine your route, then analyze weather along every segment.
            </p>
          </div>
        </div>
      </div>

      {/* Error State */}
      {error && (
        <div className="flex items-start gap-2.5 rounded-xl border border-rose-500/40 bg-rose-950/35 px-4 py-3 text-xs text-rose-200">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-rose-400" />
          <div>
            <p className="font-semibold text-rose-100">
              Route or weather lookup issue
            </p>
            <p className="mt-0.5">{error}</p>
          </div>
        </div>
      )}

      {/* Interactive Map + Side Details Panel */}
      <div className="grid grid-cols-1 gap-5 xl:grid-cols-12">
        <div className="xl:col-span-7">
          <JourneyWeatherMap
            origin={origin}
            destination={destination}
            stops={stops}
            clickMode={clickMode}
            onClickModeChange={setClickMode}
            onMapClick={handleMapClick}
            onMoveOrigin={handleMoveOrigin}
            onMoveDestination={handleMoveDestination}
            onMoveStop={handleMoveStop}
            onRemoveOrigin={() => handleOriginChange(null)}
            onRemoveDestination={() => handleDestinationChange(null)}
            onRemoveStop={handleRemoveStop}
            routeGeometry={activeGeometry}
            checkpoints={activeCheckpoints}
            selectedCheckpointIndex={selectedCheckpointIdx}
            onSelectCheckpoint={(idx) => {
              setSelectedCheckpointIdx(idx);
            }}
            routeLoading={routeLoading}
            weatherLoading={weatherLoading}
          />
        </div>

        <div className="xl:col-span-5">
          <JourneyDetailsPanel
            activeTab={activeTab}
            onTabChange={setActiveTab}
            origin={origin}
            destination={destination}
            stops={stops}
            departureDate={departureDate}
            departureTime={departureTime}
            onOriginChange={handleOriginChange}
            onDestinationChange={handleDestinationChange}
            onStopChange={handleStopChange}
            onAddStop={handleAddStop}
            onRemoveStop={handleRemoveStop}
            onReorderStop={handleReorderStop}
            onSwapOriginDest={handleSwap}
            onClearRoute={handleClearRoute}
            onDepartureDateChange={setDepartureDate}
            onDepartureTimeChange={setDepartureTime}
            onAnalyzeJourney={handleAnalyzeJourney}
            onLoadSavedPlan={handleLoadSavedPlan}
            routePreview={routePreview}
            report={report}
            reportStale={reportStale}
            routeLoading={routeLoading}
            weatherLoading={weatherLoading}
            activeWarnings={activeWarnings}
            onSelectCheckpoint={setSelectedCheckpointIdx}
          />
        </div>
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

      {/* Full Summary & Checkpoint Timeline when Report is Loaded */}
      {report && ov && sum && (
        <>
          <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
            <div className="lg:col-span-7">
              <SectionCard
                title="Journey Weather Summary"
                subtitle={`${ov.origin.name || "Origin"} → ${
                  ov.destination.name || "Destination"
                } · ${ov.total_distance_km.toFixed(1)} km`}
                rightSlot={
                  <AiExplainButton
                    label="What should I know before travelling?"
                    questionPrompt="Summarize what a traveller should know before departing on this route based on the forecasted weather along the checkpoints. Clearly note that these are model forecasts and static route ETAs."
                    contextSummary={`Route: ${ov.origin.name || "Origin"} to ${ov.destination.name || "Destination"} (${ov.total_distance_km.toFixed(1)} km, ~${Math.round(ov.estimated_duration_minutes)} min). Temp range: ${sum.min_temperature_c ?? "N/A"}–${sum.max_temperature_c ?? "N/A"}°C. Max hourly rain: ${sum.max_rain_mm ?? "N/A"} mm. Rainy checkpoints: ${sum.rain_checkpoint_count}/${sum.checkpoints_total}. Max wind: ${sum.max_wind_speed_kmh ?? "N/A"} km/h. Active official warnings count: ${activeWarnings.length}.`}
                  />
                }
              >
                <div className="grid grid-cols-2 gap-3 text-xs sm:grid-cols-4">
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

                <ul className="mt-4 space-y-2 text-xs text-slate-700 dark:text-ink-primary">
                  {sum.highlights.map((h, i) => (
                    <li
                      key={i}
                      className="flex items-start gap-2 rounded-xl border border-slate-200/80 bg-softbg/70 px-3 py-2 dark:border-borderblue dark:bg-navy-900/70"
                    >
                      <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-ocean-500 dark:text-skytech-400" aria-hidden="true" />
                      <span>{h}</span>
                    </li>
                  ))}
                </ul>
              </SectionCard>
            </div>

            <div className="lg:col-span-5">
              <SectionCard
                title="Official Travel Advisories"
                subtitle="Model forecasts vs. Sri Lanka Department of Meteorology"
              >
                <div className="space-y-3 text-xs text-slate-600 dark:text-ink-secondary">
                  {viewMode !== "simple" && (
                  <div className="grid grid-cols-2 gap-2">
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
                      value={formatColomboDateTime(
                        ov.forecast_retrieval_timestamp
                      )}
                    />
                  </div>
                  )}
                  <div className="flex items-start justify-between gap-3 rounded-xl border border-slate-200/80 bg-softbg/70 p-3 dark:border-borderblue dark:bg-navy-900/70">
                    <p>{report.official_advisories_separation_note}</p>
                    <Link
                      href="/warning-centre"
                      className="inline-flex shrink-0 items-center gap-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-[11px] font-semibold text-ocean-700 hover:bg-slate-50 dark:border-borderblue dark:bg-navy-800 dark:text-skytech-300 dark:hover:bg-navy-700"
                    >
                      Warning Centre
                      <ExternalLink className="h-3 w-3" />
                    </Link>
                  </div>
                </div>
              </SectionCard>
            </div>
          </div>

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
      )}
    </div>
  );
}

function OverviewCell({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg border border-slate-800 bg-navy-950/60 p-2.5">
      <p className="text-[11px] text-slate-400">{label}</p>
      <p className="mt-0.5 font-medium text-slate-100">{value}</p>
    </div>
  );
}
