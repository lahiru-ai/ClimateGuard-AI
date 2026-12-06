"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import {
  CircleMarker,
  GeoJSON,
  MapContainer,
  Popup,
  TileLayer,
  Tooltip,
  useMap,
} from "react-leaflet";
import type { LatLngBoundsExpression } from "leaflet";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { LocateFixed, Maximize2, Minimize2 } from "lucide-react";
import type { GeoJSONLineString, JourneyCheckpointWeather } from "@/lib/types";
import { formatColomboTime, formatMetric } from "@/lib/weather-explorer-utils";

const SRI_LANKA_CENTER: [number, number] = [7.8731, 80.7718];
const SRI_LANKA_BOUNDS: LatLngBoundsExpression = [
  [5.85, 79.5],
  [9.9, 81.95],
];

function RouteBoundsFitter({
  routeGeometry,
}: {
  routeGeometry: GeoJSONLineString | null;
}) {
  const map = useMap();

  useEffect(() => {
    if (!routeGeometry || routeGeometry.coordinates.length < 2) return;
    try {
      const layer = L.geoJSON(routeGeometry as unknown as GeoJSON.GeoJsonObject);
      const bounds = layer.getBounds();
      if (bounds.isValid()) {
        map.fitBounds(bounds, { padding: [36, 36] });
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
  const handleFit = () => {
    if (routeGeometry && routeGeometry.coordinates.length >= 2) {
      const layer = L.geoJSON(routeGeometry as unknown as GeoJSON.GeoJsonObject);
      const bounds = layer.getBounds();
      if (bounds.isValid()) {
        map.fitBounds(bounds, { padding: [36, 36] });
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
      <span>Fit Route</span>
    </button>
  );
}

function markerColors(cp: JourneyCheckpointWeather, isSelected: boolean) {
  if (isSelected) {
    return { color: "#fde047", fillColor: "#eab308", radius: 11 };
  }
  if (cp.checkpoint_type === "origin") {
    return { color: "#34d399", fillColor: "#059669", radius: 9 };
  }
  if (cp.checkpoint_type === "destination") {
    return { color: "#fb7185", fillColor: "#e11d48", radius: 9 };
  }
  if (cp.checkpoint_type === "stop") {
    return { color: "#fbbf24", fillColor: "#d97706", radius: 8 };
  }
  if (cp.forecast_availability_status === "unavailable") {
    return { color: "#94a3b8", fillColor: "#475569", radius: 7 };
  }
  return { color: "#38bdf8", fillColor: "#0284c7", radius: 7 };
}

export interface JourneyWeatherMapProps {
  routeGeometry: GeoJSONLineString | null;
  checkpoints: JourneyCheckpointWeather[];
  selectedCheckpointIndex: number | null;
  onSelectCheckpoint: (index: number) => void;
}

export default function JourneyWeatherMap({
  routeGeometry,
  checkpoints,
  selectedCheckpointIndex,
  onSelectCheckpoint,
}: JourneyWeatherMapProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [isFullscreen, setIsFullscreen] = useState(false);

  useEffect(() => {
    const onFsChange = () => setIsFullscreen(Boolean(document.fullscreenElement));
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

  const routeKey = useMemo(
    () =>
      routeGeometry
        ? `${routeGeometry.coordinates.length}-${routeGeometry.coordinates[0]?.join(",")}`
        : "empty",
    [routeGeometry]
  );

  return (
    <div
      ref={containerRef}
      className={`relative isolate z-0 overflow-hidden rounded-xl border border-slate-800 bg-navy-950 ${
        isFullscreen ? "h-screen w-screen" : "h-[460px] w-full"
      }`}
    >
      <div className="pointer-events-none absolute right-3 top-3 z-[400] flex items-center gap-2">
        <div className="pointer-events-auto">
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
            <span>{isFullscreen ? "Exit" : "Fullscreen"}</span>
          </button>
        </div>
      </div>

      {/* Legend */}
      <div className="pointer-events-none absolute bottom-3 left-3 z-[400] flex flex-wrap items-center gap-3 rounded-lg border border-slate-700/80 bg-navy-900/90 px-3 py-1.5 text-[11px] text-slate-300 backdrop-blur">
        <span className="inline-flex items-center gap-1">
          <span className="h-2.5 w-2.5 rounded-full bg-emerald-500" />
          Origin
        </span>
        <span className="inline-flex items-center gap-1">
          <span className="h-2.5 w-2.5 rounded-full bg-sky-500" />
          Checkpoint
        </span>
        <span className="inline-flex items-center gap-1">
          <span className="h-2.5 w-2.5 rounded-full bg-rose-500" />
          Destination
        </span>
        <span className="inline-flex items-center gap-1">
          <span className="h-2.5 w-2.5 rounded-full bg-yellow-400" />
          Selected
        </span>
      </div>

      <MapContainer
        center={SRI_LANKA_CENTER}
        zoom={7}
        minZoom={6}
        maxZoom={16}
        zoomControl={true}
        scrollWheelZoom={true}
        className="h-full w-full"
      >
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors | Routing &copy; openrouteservice.org'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />

        <div className="pointer-events-none absolute left-12 top-3 z-[400]">
          <div className="pointer-events-auto">
            <FitJourneyButton routeGeometry={routeGeometry} />
          </div>
        </div>

        <RouteBoundsFitter routeGeometry={routeGeometry} />

        {routeGeometry && (
          <GeoJSON
            key={routeKey}
            data={routeGeometry as unknown as GeoJSON.GeoJsonObject}
            style={{
              color: "#38bdf8",
              weight: 4,
              opacity: 0.85,
            }}
          />
        )}

        {checkpoints.map((cp) => {
          const isSelected = cp.checkpoint_index === selectedCheckpointIndex;
          const style = markerColors(cp, isSelected);
          return (
            <CircleMarker
              key={`cp-${cp.checkpoint_index}`}
              center={[cp.latitude, cp.longitude]}
              radius={style.radius}
              pathOptions={{
                color: style.color,
                weight: isSelected ? 3 : 2,
                fillColor: style.fillColor,
                fillOpacity: 0.9,
              }}
              eventHandlers={{
                click: () => onSelectCheckpoint(cp.checkpoint_index),
              }}
            >
              <Tooltip direction="top" offset={[0, -6]} opacity={0.95}>
                <span className="font-mono text-[11px] font-semibold">
                  #{cp.checkpoint_index + 1} {cp.label}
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
                      {formatMetric(cp.weather.rain_mm, "mm")}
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
      </MapContainer>
    </div>
  );
}
