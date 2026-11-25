"use client";

import React, { useEffect, useRef, useState } from "react";
import {
  CircleMarker,
  GeoJSON,
  MapContainer,
  Popup,
  TileLayer,
  useMap,
  useMapEvents,
} from "react-leaflet";
import type { LatLngBoundsExpression, Layer, PathOptions } from "leaflet";
import "leaflet/dist/leaflet.css";
import { LocateFixed, Maximize2, Minimize2 } from "lucide-react";
import type { GeoJSONFeature } from "@/lib/types";

const KALU_GANGA_BOUNDS: LatLngBoundsExpression = [
  [6.42, 79.9607],
  [6.92, 80.7],
];

const DEFAULT_CENTER: [number, number] = [6.67, 80.3];

function MapClickHandler({
  onSelectCoords,
}: {
  onSelectCoords: (lat: number, lon: number) => void;
}) {
  useMapEvents({
    click(e) {
      onSelectCoords(
        Number(e.latlng.lat.toFixed(4)),
        Number(e.latlng.lng.toFixed(4))
      );
    },
  });
  return null;
}

function ZoomToStudyAreaButton() {
  const map = useMap();
  return (
    <button
      type="button"
      onClick={() => map.fitBounds(KALU_GANGA_BOUNDS, { padding: [24, 24] })}
      className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white/95 px-2.5 py-1.5 text-xs font-medium text-slate-800 shadow-sm hover:bg-slate-100 dark:border-slate-700 dark:bg-navy-900/95 dark:text-slate-100 dark:hover:bg-slate-800"
      title="Zoom to Kalu Ganga Approximate AOI"
    >
      <LocateFixed className="h-3.5 w-3.5 text-sky-500" />
      <span>Zoom to Study Area</span>
    </button>
  );
}

export interface LeafletRiskMapProps {
  studyAreaFeatures: GeoJSONFeature[];
  showStudyArea: boolean;
  showReferencePoints: boolean;
  selectedCoords: { lat: number; lon: number } | null;
  onSelectCoords: (lat: number, lon: number) => void;
}

export default function LeafletRiskMap({
  studyAreaFeatures,
  showStudyArea,
  showReferencePoints,
  selectedCoords,
  onSelectCoords,
}: LeafletRiskMapProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [isFullscreen, setIsFullscreen] = useState(false);

  const polygonFeatures = studyAreaFeatures.filter(
    (f) => f.geometry?.type === "Polygon"
  );
  const pointFeatures = studyAreaFeatures.filter(
    (f) => f.geometry?.type === "Point"
  );

  useEffect(() => {
    const onFsChange = () => {
      setIsFullscreen(Boolean(document.fullscreenElement));
    };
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

  const aoiStyle: PathOptions = {
    color: "#38bdf8",
    weight: 2.5,
    dashArray: "8 6",
    fillColor: "#38bdf8",
    fillOpacity: 0.08,
  };

  const onEachPolygon = (feature: GeoJSON.Feature, layer: Layer) => {
    const props = (feature.properties || {}) as Record<string, unknown>;
    const name = String(props.name || "Approximate Study Area");
    const source = String(props.source || "Unverified schematic placeholder");
    layer.bindPopup(
      `<div style="font-size:12px;max-width:240px;">
        <strong>${name}</strong><br/>
        <span style="color:#b45309;font-weight:600;">Unverified Approximate AOI</span><br/>
        <span>${source}</span>
      </div>`
    );
  };

  return (
    <div
      ref={containerRef}
      className={`relative overflow-hidden rounded-xl border border-slate-200 bg-slate-100 dark:border-slate-800 dark:bg-navy-950 ${
        isFullscreen ? "h-screen w-screen" : "h-[460px] w-full"
      }`}
    >
      {/* Floating Map Controls */}
      <div className="pointer-events-none absolute right-3 top-3 z-[400] flex items-center gap-2">
        <div className="pointer-events-auto flex items-center gap-2">
          <button
            type="button"
            onClick={toggleFullscreen}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white/95 px-2.5 py-1.5 text-xs font-medium text-slate-800 shadow-sm hover:bg-slate-100 dark:border-slate-700 dark:bg-navy-900/95 dark:text-slate-100 dark:hover:bg-slate-800"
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

      <MapContainer
        center={DEFAULT_CENTER}
        zoom={10}
        scrollWheelZoom={true}
        className="h-full w-full"
      >
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
          url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
          maxZoom={18}
        />

        <div className="pointer-events-auto absolute bottom-6 left-3 z-[400]">
          <ZoomToStudyAreaButton />
        </div>

        <MapClickHandler onSelectCoords={onSelectCoords} />

        {showStudyArea &&
          polygonFeatures.map((feat, idx) => (
            <GeoJSON
              key={`aoi-${idx}`}
              data={feat as unknown as GeoJSON.GeoJsonObject}
              style={() => aoiStyle}
              onEachFeature={onEachPolygon}
            />
          ))}

        {showReferencePoints &&
          pointFeatures.map((feat, idx) => {
            const coords = feat.geometry.coordinates as [number, number];
            if (!Array.isArray(coords) || coords.length < 2) return null;
            const [lon, lat] = coords;
            const props = feat.properties || {};
            const name = String(props.name || "Reference Point");
            const sid = String(props.station_id || "Unknown");
            return (
              <CircleMarker
                key={`ref-${sid}-${idx}`}
                center={[lat, lon]}
                radius={6}
                pathOptions={{
                  color: "#475569",
                  weight: 2,
                  fillColor: "#94a3b8",
                  fillOpacity: 0.8,
                }}
              >
                <Popup>
                  <div className="text-xs">
                    <p className="font-semibold">
                      {name} ({sid})
                    </p>
                    <p className="text-amber-700">
                      Unverified Reference Point (Approximate Locality)
                    </p>
                    <p className="font-mono text-[11px]">
                      {lat.toFixed(4)}, {lon.toFixed(4)}
                    </p>
                  </div>
                </Popup>
              </CircleMarker>
            );
          })}

        {selectedCoords && (
          <CircleMarker
            center={[selectedCoords.lat, selectedCoords.lon]}
            radius={8}
            pathOptions={{
              color: "#0284c7",
              weight: 2.5,
              fillColor: "#38bdf8",
              fillOpacity: 0.9,
            }}
          >
            <Popup>
              <div className="text-xs">
                <p className="font-semibold">Selected Point</p>
                <p className="font-mono text-[11px]">
                  {selectedCoords.lat.toFixed(4)}, {selectedCoords.lon.toFixed(4)}
                </p>
              </div>
            </Popup>
          </CircleMarker>
        )}
      </MapContainer>
    </div>
  );
}
