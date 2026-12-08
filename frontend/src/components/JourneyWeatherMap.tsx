"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import {
  CircleMarker,
  GeoJSON,
  MapContainer,
  Marker,
  Polyline,
  Popup,
  TileLayer,
  Tooltip,
  useMap,
  useMapEvents,
} from "react-leaflet";
import type { LatLngBoundsExpression } from "leaflet";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import {
  CloudSun,
  Loader2,
  LocateFixed,
  Maximize2,
  Minimize2,
  MousePointerClick,
  Trash2,
} from "lucide-react";
import type {
  GeoJSONLineString,
  JourneyCheckpointWeather,
  JourneyWaypointInput,
} from "@/lib/types";
import {
  buildColoredRouteSegments,
  classifyWeatherSeverity,
  SEVERITY_META,
} from "@/lib/journey-weather-utils";
import { formatColomboTime, formatMetric } from "@/lib/weather-explorer-utils";

export type MapClickMode = "auto" | "origin" | "stop" | "destination";

const SRI_LANKA_CENTER: [number, number] = [7.8731, 80.7718];
const SRI_LANKA_BOUNDS: LatLngBoundsExpression = [
  [5.85, 79.5],
  [9.9, 81.95],
];

function createPinIcon(
  badge: string,
  bgColor: string,
  borderColor: string,
  size = 28
): L.DivIcon {
  return L.divIcon({
    className: "cg-custom-pin",
    iconSize: [size, size],
    iconAnchor: [size / 2, size],
    popupAnchor: [0, -size + 4],
    html: `<div style="
      width:${size}px;height:${size}px;
      background:${bgColor};
      border:2.5px solid ${borderColor};
      border-radius:50% 50% 50% 0;
      transform:rotate(-45deg);
      display:flex;align-items:center;justify-content:center;
      box-shadow:0 3px 10px rgba(0,0,0,0.45);
      cursor:grab;
    "><span style="
      transform:rotate(45deg);
      color:#fff;font-weight:700;font-size:11px;font-family:ui-sans-serif,system-ui,sans-serif;
      line-height:1;
    ">${badge}</span></div>`,
  });
}

function createWeatherBadgeIcon(
  tempText: string,
  rainText: string | null,
  accentColor: string
): L.DivIcon {
  return L.divIcon({
    className: "cg-weather-badge",
    iconSize: [78, 24],
    iconAnchor: [39, -8],
    html: `<div style="
      display:inline-flex;align-items:center;gap:4px;
      padding:2px 6px;border-radius:9999px;
      background:rgba(15,23,42,0.9);
      border:1px solid ${accentColor};
      color:#f8fafc;font-size:10px;font-weight:600;
      white-space:nowrap;box-shadow:0 2px 6px rgba(0,0,0,0.4);
      pointer-events:none;
    ">
      <span style="width:6px;height:6px;border-radius:9999px;background:${accentColor};display:inline-block;"></span>
      <span>${tempText}</span>
      ${rainText ? `<span style="color:#7dd3fc;">${rainText}</span>` : ""}
    </div>`,
  });
}

function MapClickHandler({
  onMapClick,
}: {
  onMapClick: (lat: number, lon: number) => void;
}) {
  useMapEvents({
    click(e) {
      onMapClick(
        Number(e.latlng.lat.toFixed(5)),
        Number(e.latlng.lng.toFixed(5))
      );
    },
  });
  return null;
}

function RouteBoundsFitter({
  routeGeometry,
}: {
  routeGeometry: GeoJSONLineString | null;
}) {
  const map = useMap();

  useEffect(() => {
    if (!routeGeometry || routeGeometry.coordinates.length < 2) return;
    try {
      const layer = L.geoJSON(
        routeGeometry as unknown as GeoJSON.GeoJsonObject
      );
      const bounds = layer.getBounds();
      if (bounds.isValid()) {
        map.fitBounds(bounds, { padding: [44, 44] });
      }
    } catch {
      // Ignore invalid bounds
    }
  }, [map, routeGeometry]);

  return null;
}

function FitJourneyButton({
  routeGeometry,
}: {
  routeGeometry: GeoJSONLineString | null;
}) {
  const map = useMap();
  const handleFit = (e: React.MouseEvent) => {
    e.stopPropagation();
    if (routeGeometry && routeGeometry.coordinates.length >= 2) {
      const layer = L.geoJSON(
        routeGeometry as unknown as GeoJSON.GeoJsonObject
      );
      const bounds = layer.getBounds();
      if (bounds.isValid()) {
        map.fitBounds(bounds, { padding: [44, 44] });
        return;
      }
    }
    map.fitBounds(SRI_LANKA_BOUNDS, { padding: [18, 18] });
  };

  return (
    <button
      type="button"
      onClick={handleFit}
      className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700/80 bg-navy-900/95 px-2.5 py-1.5 text-xs font-medium text-slate-100 shadow-sm backdrop-blur hover:bg-slate-800"
      title="Fit map to route"
    >
      <LocateFixed className="h-3.5 w-3.5 text-sky-400" />
      <span className="hidden sm:inline">Fit Route</span>
    </button>
  );
}

export interface JourneyWeatherMapProps {
  origin: JourneyWaypointInput | null;
  destination: JourneyWaypointInput | null;
  stops: (JourneyWaypointInput | null)[];
  clickMode: MapClickMode;
  onClickModeChange: (mode: MapClickMode) => void;
  onMapClick: (lat: number, lon: number) => void;
  onMoveOrigin: (lat: number, lon: number) => void;
  onMoveDestination: (lat: number, lon: number) => void;
  onMoveStop: (index: number, lat: number, lon: number) => void;
  onRemoveOrigin: () => void;
  onRemoveDestination: () => void;
  onRemoveStop: (index: number) => void;
  routeGeometry: GeoJSONLineString | null;
  checkpoints: JourneyCheckpointWeather[];
  selectedCheckpointIndex: number | null;
  onSelectCheckpoint: (index: number) => void;
  routeLoading?: boolean;
  weatherLoading?: boolean;
}

export default function JourneyWeatherMap({
  origin,
  destination,
  stops,
  clickMode,
  onClickModeChange,
  onMapClick,
  onMoveOrigin,
  onMoveDestination,
  onMoveStop,
  onRemoveOrigin,
  onRemoveDestination,
  onRemoveStop,
  routeGeometry,
  checkpoints,
  selectedCheckpointIndex,
  onSelectCheckpoint,
  routeLoading = false,
  weatherLoading = false,
}: JourneyWeatherMapProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [isFullscreen, setIsFullscreen] = useState(false);
  const [showWeatherOverlay, setShowWeatherOverlay] = useState(true);

  useEffect(() => {
    const onFsChange = () =>
      setIsFullscreen(Boolean(document.fullscreenElement));
    document.addEventListener("fullscreenchange", onFsChange);
    return () => document.removeEventListener("fullscreenchange", onFsChange);
  }, []);

  const toggleFullscreen = async () => {
    if (!containerRef.current) return;
    try {
      if (!document.fullscreenElement) {
        await containerRef.current.requestFullscreen();
      } else {
        await document.exitFullscreen();
      }
    } catch {
      setIsFullscreen((prev) => !prev);
    }
  };

  const originIcon = useMemo(
    () => createPinIcon("A", "#059669", "#a7f3d0", 30),
    []
  );
  const destIcon = useMemo(
    () => createPinIcon("B", "#e11d48", "#fecdd3", 30),
    []
  );
  const stopIcons = useMemo(
    () =>
      stops.map((_, idx) =>
        createPinIcon(String(idx + 1), "#d97706", "#fde68a", 26)
      ),
    [stops]
  );

  const coloredSegments = useMemo(
    () => buildColoredRouteSegments(routeGeometry, checkpoints),
    [routeGeometry, checkpoints]
  );

  const routeKey = useMemo(
    () =>
      routeGeometry
        ? `${routeGeometry.coordinates.length}-${routeGeometry.coordinates[0]?.join(",")}`
        : "empty",
    [routeGeometry]
  );

  const intermediateCheckpoints = useMemo(
    () => checkpoints.filter((cp) => cp.checkpoint_type === "intermediate"),
    [checkpoints]
  );

  const clickHintText = useMemo(() => {
    if (clickMode === "origin") return "Click map to set Start (A)";
    if (clickMode === "destination") return "Click map to set Destination (B)";
    if (clickMode === "stop") return "Click map to add Stop";
    if (!origin) return "Click map to set Start (A)";
    if (!destination) return "Click map to set Destination (B)";
    return "Click map to add Stop · Drag pins to adjust";
  }, [clickMode, origin, destination]);

  return (
    <div
      ref={containerRef}
      className={`relative isolate z-0 overflow-hidden rounded-xl border border-slate-800 bg-navy-950 ${
        isFullscreen
          ? "h-[100dvh] w-[100dvw]"
          : "h-[460px] w-full lg:h-[640px]"
      }`}
    >
      {/* Top-Left Click Mode Bar */}
      <div
        className="pointer-events-none absolute left-12 top-3 z-[400] flex flex-wrap items-center gap-1.5 pr-24"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="pointer-events-auto inline-flex flex-wrap items-center gap-1 rounded-lg border border-slate-700/80 bg-navy-900/95 p-1 text-[11px] shadow-md backdrop-blur">
          <span className="hidden items-center gap-1 px-1.5 text-slate-400 sm:inline-flex">
            <MousePointerClick className="h-3 w-3 text-sky-400" />
            Click:
          </span>
          {(
            [
              { id: "auto", label: "Auto" },
              { id: "origin", label: "Start" },
              { id: "stop", label: "+ Stop" },
              { id: "destination", label: "End" },
            ] as const
          ).map((item) => (
            <button
              key={item.id}
              type="button"
              onClick={() => onClickModeChange(item.id)}
              className={`rounded-md px-2 py-1 font-medium transition ${
                clickMode === item.id
                  ? "bg-sky-600 text-white"
                  : "text-slate-300 hover:bg-slate-800 hover:text-white"
              }`}
            >
              {item.label}
            </button>
          ))}
        </div>

        {(routeLoading || weatherLoading) && (
          <div className="pointer-events-auto inline-flex items-center gap-1.5 rounded-lg border border-sky-500/40 bg-navy-900/95 px-2.5 py-1.5 text-[11px] font-medium text-sky-300 shadow-md backdrop-blur">
            <Loader2 className="h-3 w-3 animate-spin" />
            <span>
              {weatherLoading ? "Analyzing weather..." : "Calculating route..."}
            </span>
          </div>
        )}
      </div>

      {/* Top-Right Map Tools */}
      <div
        className="pointer-events-none absolute right-3 top-3 z-[400] flex items-center gap-2"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="pointer-events-auto flex items-center gap-1.5">
          {checkpoints.length > 0 && (
            <button
              type="button"
              onClick={() => setShowWeatherOverlay((prev) => !prev)}
              className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-medium shadow-sm backdrop-blur transition ${
                showWeatherOverlay
                  ? "border-sky-500/50 bg-sky-600/90 text-white"
                  : "border-slate-700/80 bg-navy-900/95 text-slate-200 hover:bg-slate-800"
              }`}
              title="Toggle weather badges overlay"
            >
              <CloudSun className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">Weather Overlay</span>
            </button>
          )}

          <button
            type="button"
            onClick={toggleFullscreen}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700/80 bg-navy-900/95 px-2.5 py-1.5 text-xs font-medium text-slate-100 shadow-sm backdrop-blur hover:bg-slate-800"
            aria-label={isFullscreen ? "Exit fullscreen" : "Enter fullscreen"}
          >
            {isFullscreen ? (
              <Minimize2 className="h-3.5 w-3.5" />
            ) : (
              <Maximize2 className="h-3.5 w-3.5" />
            )}
            <span className="hidden sm:inline">
              {isFullscreen ? "Exit" : "Fullscreen"}
            </span>
          </button>
        </div>
      </div>

      {/* Bottom-Left Legend & Hint */}
      <div className="pointer-events-none absolute bottom-3 left-3 right-3 z-[400] flex flex-wrap items-end justify-between gap-2">
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1.5 rounded-lg border border-slate-700/80 bg-navy-900/92 px-3 py-2 text-[11px] text-slate-200 shadow-lg backdrop-blur">
          <span className="inline-flex items-center gap-1">
            <span className="inline-flex h-4 w-4 items-center justify-center rounded-full bg-emerald-600 text-[9px] font-bold text-white">
              A
            </span>
            Start
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="inline-flex h-4 w-4 items-center justify-center rounded-full bg-amber-600 text-[9px] font-bold text-white">
              1
            </span>
            Stop
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="inline-flex h-4 w-4 items-center justify-center rounded-full bg-rose-600 text-[9px] font-bold text-white">
              B
            </span>
            Dest
          </span>
          <span className="hidden h-3 w-px bg-slate-700 sm:inline-block" />
          <span className="inline-flex items-center gap-1">
            <span className="h-2 w-4 rounded-sm bg-emerald-500" />
            Clear
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="h-2 w-4 rounded-sm bg-yellow-500" />
            Cloudy/Drizzle
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="h-2 w-4 rounded-sm bg-orange-500" />
            Mod. Rain/Wind
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="h-2 w-4 rounded-sm bg-red-500" />
            Severe
          </span>
        </div>

        <div className="hidden rounded-lg border border-slate-700/80 bg-navy-900/90 px-2.5 py-1 text-[11px] text-slate-300 backdrop-blur md:block">
          {clickHintText}
        </div>
      </div>

      <MapContainer
        center={SRI_LANKA_CENTER}
        zoom={8}
        minZoom={6}
        maxZoom={17}
        zoomControl={true}
        scrollWheelZoom={true}
        className="h-full w-full cursor-crosshair"
      >
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors | Routing &copy; openrouteservice.org'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />

        <MapClickHandler onMapClick={onMapClick} />

        <div
          className="pointer-events-none absolute bottom-16 left-3 z-[400] sm:bottom-14"
          onClick={(e) => e.stopPropagation()}
        >
          <div className="pointer-events-auto">
            <FitJourneyButton routeGeometry={routeGeometry} />
          </div>
        </div>

        <RouteBoundsFitter routeGeometry={routeGeometry} />

        {/* Weather-colored route segments when analyzed, else preview route */}
        {coloredSegments.length > 0
          ? coloredSegments.map((seg) => (
              <Polyline
                key={`seg-${seg.index}-${seg.severity}`}
                positions={seg.positions}
                pathOptions={{
                  color: seg.color,
                  weight: 6,
                  opacity: 0.9,
                  lineCap: "round",
                  lineJoin: "round",
                }}
                eventHandlers={{
                  click: () => onSelectCheckpoint(seg.fromCheckpointIndex),
                }}
              >
                <Tooltip sticky opacity={0.95}>
                  <div className="text-[11px] leading-snug">
                    <p className="font-semibold">
                      {seg.fromLabel} → {seg.toLabel}
                    </p>
                    <p>
                      {SEVERITY_META[seg.severity].label} ({seg.summary})
                    </p>
                  </div>
                </Tooltip>
              </Polyline>
            ))
          : routeGeometry && (
              <GeoJSON
                key={routeKey}
                data={routeGeometry as unknown as GeoJSON.GeoJsonObject}
                style={{
                  color: "#38bdf8",
                  weight: 5,
                  opacity: 0.85,
                }}
              />
            )}

        {/* Draggable Origin Marker */}
        {origin && (
          <Marker
            position={[origin.latitude, origin.longitude]}
            icon={originIcon}
            draggable={true}
            eventHandlers={{
              dragend(e) {
                const ll = e.target.getLatLng();
                onMoveOrigin(
                  Number(ll.lat.toFixed(5)),
                  Number(ll.lng.toFixed(5))
                );
              },
              click() {
                if (checkpoints.length > 0) onSelectCheckpoint(0);
              },
            }}
          >
            <Popup>
              <div className="min-w-[170px] space-y-1.5 text-xs text-slate-800">
                <p className="font-semibold text-emerald-700">
                  Start (A): {origin.name || "Origin"}
                </p>
                <p className="font-mono text-[11px] text-slate-600">
                  {origin.latitude.toFixed(4)}°N, {origin.longitude.toFixed(4)}°E
                </p>
                <p className="text-[10px] text-slate-500">
                  Drag marker to reposition
                </p>
                <button
                  type="button"
                  onClick={onRemoveOrigin}
                  className="inline-flex items-center gap-1 rounded bg-rose-50 px-2 py-1 text-[11px] font-medium text-rose-700 hover:bg-rose-100"
                >
                  <Trash2 className="h-3 w-3" />
                  Remove Start
                </button>
              </div>
            </Popup>
          </Marker>
        )}

        {/* Draggable Intermediate Stop Markers */}
        {stops.map((st, idx) => {
          if (!st) return null;
          return (
            <Marker
              key={`stop-pin-${idx}`}
              position={[st.latitude, st.longitude]}
              icon={stopIcons[idx]}
              draggable={true}
              eventHandlers={{
                dragend(e) {
                  const ll = e.target.getLatLng();
                  onMoveStop(
                    idx,
                    Number(ll.lat.toFixed(5)),
                    Number(ll.lng.toFixed(5))
                  );
                },
              }}
            >
              <Popup>
                <div className="min-w-[170px] space-y-1.5 text-xs text-slate-800">
                  <p className="font-semibold text-amber-700">
                    Stop #{idx + 1}: {st.name || `Stop ${idx + 1}`}
                  </p>
                  <p className="font-mono text-[11px] text-slate-600">
                    {st.latitude.toFixed(4)}°N, {st.longitude.toFixed(4)}°E
                  </p>
                  <p className="text-[10px] text-slate-500">
                    Drag marker to reposition
                  </p>
                  <button
                    type="button"
                    onClick={() => onRemoveStop(idx)}
                    className="inline-flex items-center gap-1 rounded bg-rose-50 px-2 py-1 text-[11px] font-medium text-rose-700 hover:bg-rose-100"
                  >
                    <Trash2 className="h-3 w-3" />
                    Remove Stop
                  </button>
                </div>
              </Popup>
            </Marker>
          );
        })}

        {/* Draggable Destination Marker */}
        {destination && (
          <Marker
            position={[destination.latitude, destination.longitude]}
            icon={destIcon}
            draggable={true}
            eventHandlers={{
              dragend(e) {
                const ll = e.target.getLatLng();
                onMoveDestination(
                  Number(ll.lat.toFixed(5)),
                  Number(ll.lng.toFixed(5))
                );
              },
              click() {
                if (checkpoints.length > 0) {
                  onSelectCheckpoint(checkpoints[checkpoints.length - 1].checkpoint_index);
                }
              },
            }}
          >
            <Popup>
              <div className="min-w-[170px] space-y-1.5 text-xs text-slate-800">
                <p className="font-semibold text-rose-700">
                  Destination (B): {destination.name || "Destination"}
                </p>
                <p className="font-mono text-[11px] text-slate-600">
                  {destination.latitude.toFixed(4)}°N,{" "}
                  {destination.longitude.toFixed(4)}°E
                </p>
                <p className="text-[10px] text-slate-500">
                  Drag marker to reposition
                </p>
                <button
                  type="button"
                  onClick={onRemoveDestination}
                  className="inline-flex items-center gap-1 rounded bg-rose-50 px-2 py-1 text-[11px] font-medium text-rose-700 hover:bg-rose-100"
                >
                  <Trash2 className="h-3 w-3" />
                  Remove Destination
                </button>
              </div>
            </Popup>
          </Marker>
        )}

        {/* Intermediate Weather-Sampled Checkpoints */}
        {intermediateCheckpoints.map((cp) => {
          const isSelected = cp.checkpoint_index === selectedCheckpointIndex;
          const sev = classifyWeatherSeverity(cp.weather);
          const color = SEVERITY_META[sev].color;
          return (
            <CircleMarker
              key={`cp-${cp.checkpoint_index}`}
              center={[cp.latitude, cp.longitude]}
              radius={isSelected ? 9 : 6}
              pathOptions={{
                color: isSelected ? "#fde047" : "#0f172a",
                weight: isSelected ? 3 : 1.5,
                fillColor: color,
                fillOpacity: 0.95,
              }}
              eventHandlers={{
                click: () => onSelectCheckpoint(cp.checkpoint_index),
              }}
            >
              <Tooltip direction="top" offset={[0, -6]} opacity={0.95}>
                <span className="font-mono text-[11px] font-semibold">
                  #{cp.checkpoint_index + 1} {cp.label}
                  {cp.weather?.temperature_c !== null &&
                  cp.weather?.temperature_c !== undefined
                    ? ` · ${cp.weather.temperature_c.toFixed(1)}°C`
                    : ""}
                </span>
              </Tooltip>
              <Popup>
                <div className="text-xs leading-relaxed text-slate-800">
                  <p className="font-semibold">
                    #{cp.checkpoint_index + 1} {cp.label}
                  </p>
                  <p className="text-[11px] text-slate-600">
                    ETA: {formatColomboTime(cp.estimated_arrival_timestamp)} IST
                    · {cp.distance_from_origin_km.toFixed(1)} km
                  </p>
                  {cp.weather ? (
                    <p className="mt-1 text-[11px]">
                      {cp.weather.weather_condition || "Forecast"} ·{" "}
                      {formatMetric(cp.weather.temperature_c, "°C")} · Rain{" "}
                      {formatMetric(cp.weather.rain_mm, "mm")} · Wind{" "}
                      {formatMetric(cp.weather.wind_speed_kmh, "km/h", 0)}
                    </p>
                  ) : (
                    <p className="mt-1 text-[11px] text-rose-700">
                      Forecast Unavailable
                    </p>
                  )}
                </div>
              </Popup>
            </CircleMarker>
          );
        })}

        {/* Weather Overlay Badges */}
        {showWeatherOverlay &&
          checkpoints
            .filter(
              (cp, idx) =>
                cp.weather &&
                (cp.checkpoint_type !== "intermediate" || idx % 2 === 0)
            )
            .map((cp) => {
              const w = cp.weather!;
              const sev = classifyWeatherSeverity(w);
              const accent = SEVERITY_META[sev].color;
              const tempText =
                w.temperature_c !== null ? `${Math.round(w.temperature_c)}°C` : "--";
              const rainText =
                w.rain_mm !== null && w.rain_mm > 0
                  ? `${w.rain_mm.toFixed(1)}mm`
                  : null;
              return (
                <Marker
                  key={`overlay-${cp.checkpoint_index}`}
                  position={[cp.latitude, cp.longitude]}
                  icon={createWeatherBadgeIcon(tempText, rainText, accent)}
                  interactive={false}
                />
              );
            })}
      </MapContainer>
    </div>
  );
}
