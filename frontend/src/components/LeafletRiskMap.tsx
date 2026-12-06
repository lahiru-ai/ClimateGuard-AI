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
import { Globe2, LocateFixed, Maximize2, Minimize2 } from "lucide-react";
import type { GeoJSONFeature, DistrictsResponse } from "@/lib/types";

const SRI_LANKA_BOUNDS: LatLngBoundsExpression = [
  [5.85, 79.45],
  [9.9, 81.95],
];

const KALU_GANGA_BOUNDS: LatLngBoundsExpression = [
  [6.4, 79.9],
  [6.95, 80.7],
];

const DEFAULT_CENTER: [number, number] = [7.87, 80.7];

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

function MapViewportController({
  focusBounds,
}: {
  focusBounds?: LatLngBoundsExpression | null;
}) {
  const map = useMap();
  useEffect(() => {
    if (focusBounds) {
      map.fitBounds(focusBounds, { padding: [24, 24] });
    }
  }, [focusBounds, map]);
  return null;
}

function MapZoomButtons() {
  const map = useMap();
  return (
    <div className="flex flex-wrap gap-1.5">
      <button
        type="button"
        onClick={() => map.fitBounds(SRI_LANKA_BOUNDS, { padding: [20, 20] })}
        className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white/95 px-2.5 py-1.5 text-xs font-medium text-slate-800 shadow-sm hover:bg-slate-100 dark:border-slate-700 dark:bg-navy-900/95 dark:text-slate-100 dark:hover:bg-slate-800"
        title="Zoom to All Sri Lanka"
      >
        <Globe2 className="h-3.5 w-3.5 text-emerald-500" />
        <span>Sri Lanka</span>
      </button>
      <button
        type="button"
        onClick={() => map.fitBounds(KALU_GANGA_BOUNDS, { padding: [24, 24] })}
        className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white/95 px-2.5 py-1.5 text-xs font-medium text-slate-800 shadow-sm hover:bg-slate-100 dark:border-slate-700 dark:bg-navy-900/95 dark:text-slate-100 dark:hover:bg-slate-800"
        title="Zoom to Kalu Ganga Research Area"
      >
        <LocateFixed className="h-3.5 w-3.5 text-sky-500" />
        <span>Kalu Ganga</span>
      </button>
    </div>
  );
}

export interface LeafletRiskMapProps {
  nationalBoundaryFeatures?: GeoJSONFeature[];
  showNationalBoundary?: boolean;
  districtFeatures?: DistrictsResponse["features"];
  showDistricts?: boolean;
  selectedDistrictName?: string | null;
  onSelectDistrict?: (districtName: string) => void;
  focusBounds?: LatLngBoundsExpression | null;
  studyAreaFeatures: GeoJSONFeature[];
  showStudyArea: boolean;
  showReferencePoints: boolean;
  riverFeatures?: GeoJSONFeature[];
  verifiedRiverFeatures?: GeoJSONFeature[];
  candidateWatershedFeatures?: GeoJSONFeature[];
  showRivers?: boolean;
  showCandidateWatershed?: boolean;
  selectedCoords: { lat: number; lon: number } | null;
  onSelectCoords: (lat: number, lon: number) => void;
}

export default function LeafletRiskMap({
  nationalBoundaryFeatures = [],
  showNationalBoundary = true,
  districtFeatures = [],
  showDistricts = true,
  selectedDistrictName = null,
  onSelectDistrict,
  focusBounds = null,
  studyAreaFeatures,
  showStudyArea,
  showReferencePoints,
  riverFeatures = [],
  verifiedRiverFeatures = [],
  candidateWatershedFeatures = [],
  showRivers = true,
  showCandidateWatershed = true,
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
      className={`relative isolate z-0 overflow-hidden rounded-xl border border-slate-200 bg-slate-100 dark:border-slate-800 dark:bg-navy-950 ${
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
        zoom={7}
        scrollWheelZoom={true}
        className="h-full w-full"
      >
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
          url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
          maxZoom={18}
        />

        <div className="pointer-events-auto absolute bottom-6 left-3 z-[400]">
          <MapZoomButtons />
        </div>

        <MapViewportController focusBounds={focusBounds} />
        <MapClickHandler onSelectCoords={onSelectCoords} />

        {showNationalBoundary &&
          nationalBoundaryFeatures.map((feat, idx) => (
            <GeoJSON
              key={`nat-${idx}`}
              data={feat as unknown as GeoJSON.GeoJsonObject}
              style={() => ({
                color: "#10b981",
                weight: 2.0,
                fillColor: "#10b981",
                fillOpacity: 0.02,
              })}
            />
          ))}

        {showDistricts &&
          districtFeatures.map((feat, idx) => {
            const p = feat.properties;
            const isSelected = selectedDistrictName === p.adm2_name;
            const isKalu = p.research_area_status === "kalu_ganga_research_area";
            return (
              <GeoJSON
                key={`dist-${p.adm2_pcode}-${isSelected ? "sel" : idx}`}
                data={feat as unknown as GeoJSON.GeoJsonObject}
                style={() => ({
                  color: isSelected ? "#f59e0b" : isKalu ? "#0ea5e9" : "#64748b",
                  weight: isSelected ? 2.6 : 1.1,
                  fillColor: isSelected ? "#f59e0b" : isKalu ? "#0ea5e9" : "#94a3b8",
                  fillOpacity: isSelected ? 0.14 : isKalu ? 0.06 : 0.03,
                })}
                onEachFeature={(_, layer) => {
                  layer.bindPopup(
                    `<div style="font-size:12px;">
                      <strong>${p.adm2_name} District</strong> (${p.adm1_name} Province)<br/>
                      <span style="color:#64748b;">Administrative Boundary (NOT a Watershed)</span><br/>
                      DEM / CHIRPS: ${p.has_local_dem_coverage ? "Partial Kalu Ganga AOI" : "Unavailable"}<br/>
                      DesInventar (1974–2019): ${p.has_local_desinventar_coverage ? "Available" : "Unavailable"}<br/>
                      Live NWP Weather: Available (~9–11 km)
                    </div>`
                  );
                  if (onSelectDistrict) {
                    layer.on("click", () => onSelectDistrict(p.adm2_name));
                  }
                }}
              />
            );
          })}

        {showCandidateWatershed &&
          candidateWatershedFeatures.map((feat, idx) => (
            <GeoJSON
              key={`hb-${idx}`}
              data={feat as unknown as GeoJSON.GeoJsonObject}
              style={() => ({
                color: "#8b5cf6",
                weight: 1.8,
                dashArray: "4 4",
                fillColor: "#8b5cf6",
                fillOpacity: 0.05,
              })}
            />
          ))}

        {showStudyArea &&
          polygonFeatures.map((feat, idx) => (
            <GeoJSON
              key={`aoi-${idx}`}
              data={feat as unknown as GeoJSON.GeoJsonObject}
              style={() => aoiStyle}
              onEachFeature={onEachPolygon}
            />
          ))}

        {showRivers &&
          riverFeatures.map((feat, idx) => (
            <GeoJSON
              key={`cand-river-${idx}`}
              data={feat as unknown as GeoJSON.GeoJsonObject}
              style={() => ({ color: "#06b6d4", weight: 2.0, opacity: 0.85 })}
            />
          ))}

        {showRivers &&
          verifiedRiverFeatures.map((feat, idx) => (
            <GeoJSON
              key={`ver-river-${idx}`}
              data={feat as unknown as GeoJSON.GeoJsonObject}
              style={() => ({ color: "#10b981", weight: 2.8, opacity: 0.95 })}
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
