"use client";

import React, { useEffect, useRef, useState } from "react";
import {
  CircleMarker,
  MapContainer,
  Popup,
  TileLayer,
  useMap,
  useMapEvents,
} from "react-leaflet";
import type { LatLngBoundsExpression } from "leaflet";
import "leaflet/dist/leaflet.css";
import { Layers, LocateFixed, Maximize2, Minimize2 } from "lucide-react";

const SRI_LANKA_BOUNDS: LatLngBoundsExpression = [
  [5.85, 79.5],
  [9.9, 81.95],
];

const SRI_LANKA_CENTER: [number, number] = [7.8731, 80.7718];

type MapLayerKey = "standard" | "terrain" | "dark";

const MAP_LAYERS: Record<
  MapLayerKey,
  { label: string; url: string; attribution: string }
> = {
  standard: {
    label: "Streets",
    url: "https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png",
    attribution:
      '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
  },
  terrain: {
    label: "Terrain",
    url: "https://{s}.tile.opentopomap.org/{z}/{x}/{y}.png",
    attribution:
      '&copy; <a href="https://opentopomap.org">OpenTopoMap</a> (<a href="https://creativecommons.org/licenses/by-sa/3.0/">CC-BY-SA</a>)',
  },
  dark: {
    label: "Dark",
    url: "https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png",
    attribution:
      '&copy; <a href="https://www.openstreetmap.org/copyright">OSM</a> &copy; <a href="https://carto.com/attributions">CARTO</a>',
  },
};

function MapClickHandler({
  onSelectLocation,
}: {
  onSelectLocation: (lat: number, lon: number) => void;
}) {
  useMapEvents({
    click(e) {
      onSelectLocation(
        Number(e.latlng.lat.toFixed(4)),
        Number(e.latlng.lng.toFixed(4))
      );
    },
  });
  return null;
}

function MapViewSync({
  selectedLocation,
  panSeq,
}: {
  selectedLocation: { lat: number; lon: number } | null;
  panSeq: number;
}) {
  const map = useMap();
  const prevSeqRef = useRef(panSeq);

  useEffect(() => {
    if (selectedLocation && panSeq !== prevSeqRef.current) {
      prevSeqRef.current = panSeq;
      map.flyTo([selectedLocation.lat, selectedLocation.lon], 10, {
        duration: 0.7,
      });
    }
  }, [map, selectedLocation, panSeq]);

  return null;
}

function ResetSriLankaViewButton() {
  const map = useMap();
  return (
    <button
      type="button"
      onClick={() => map.fitBounds(SRI_LANKA_BOUNDS, { padding: [18, 18] })}
      className="inline-flex min-h-[32px] items-center gap-1.5 rounded-xl border border-slate-300/80 bg-white/95 px-2.5 py-1 text-xs font-semibold text-slate-800 shadow-sm backdrop-blur transition-colors hover:bg-slate-50 dark:border-slate-700/80 dark:bg-navy-900/95 dark:text-ink-primary dark:hover:bg-navy-800"
      title="Reset view to Sri Lanka"
    >
      <LocateFixed className="h-3.5 w-3.5 text-climate-500 dark:text-skytech-400" aria-hidden="true" />
      <span>Sri Lanka View</span>
    </button>
  );
}

export interface SriLankaWeatherMapProps {
  selectedLocation: { lat: number; lon: number; label?: string | null } | null;
  panSeq: number;
  onSelectLocation: (lat: number, lon: number) => void;
}

export default function SriLankaWeatherMap({
  selectedLocation,
  panSeq,
  onSelectLocation,
}: SriLankaWeatherMapProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [isFullscreen, setIsFullscreen] = useState(false);
  const [layerKey, setLayerKey] = useState<MapLayerKey>("standard");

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

  const activeLayer = MAP_LAYERS[layerKey];

  return (
    <div
      ref={containerRef}
      className={`relative isolate z-0 overflow-hidden rounded-2xl border border-slate-200 bg-slate-100 dark:border-slate-800 dark:bg-navy-950 ${
        isFullscreen ? "h-screen w-screen" : "h-[440px] w-full"
      }`}
    >
      {/* Floating Top-Right Map Controls */}
      <div className="pointer-events-none absolute right-3 top-3 z-[400] flex flex-wrap items-center justify-end gap-2">
        <div
          role="group"
          aria-label="Map base layer"
          className="pointer-events-auto inline-flex items-center gap-1 rounded-xl border border-slate-300/80 bg-white/95 p-1 shadow-sm backdrop-blur dark:border-slate-700/80 dark:bg-navy-900/95"
        >
          <Layers className="ml-1.5 h-3.5 w-3.5 text-slate-400" aria-hidden="true" />
          {(Object.keys(MAP_LAYERS) as MapLayerKey[]).map((key) => (
            <button
              key={key}
              type="button"
              onClick={() => setLayerKey(key)}
              aria-pressed={layerKey === key}
              className={`rounded-lg px-2 py-1 text-[11px] font-semibold transition-colors ${
                layerKey === key
                  ? "bg-forest-900 text-white dark:bg-climate-500 dark:text-navy-950"
                  : "text-slate-600 hover:text-slate-900 dark:text-ink-secondary dark:hover:text-white"
              }`}
            >
              {MAP_LAYERS[key].label}
            </button>
          ))}
        </div>

        <button
          type="button"
          onClick={toggleFullscreen}
          className="pointer-events-auto inline-flex min-h-[32px] items-center gap-1.5 rounded-xl border border-slate-300/80 bg-white/95 px-2.5 py-1 text-xs font-semibold text-slate-800 shadow-sm backdrop-blur transition-colors hover:bg-slate-50 dark:border-slate-700/80 dark:bg-navy-900/95 dark:text-ink-primary dark:hover:bg-navy-800"
          aria-label={isFullscreen ? "Exit fullscreen" : "Enter fullscreen"}
        >
          {isFullscreen ? (
            <Minimize2 className="h-3.5 w-3.5" aria-hidden="true" />
          ) : (
            <Maximize2 className="h-3.5 w-3.5" aria-hidden="true" />
          )}
          <span className="hidden sm:inline">
            {isFullscreen ? "Exit" : "Fullscreen"}
          </span>
        </button>
      </div>

      {/* Bottom-left instruction pill */}
      <div className="pointer-events-none absolute bottom-3 left-3 z-[400] rounded-xl border border-slate-300/80 bg-white/90 px-3 py-1.5 text-[11px] font-medium text-slate-700 shadow-sm backdrop-blur dark:border-slate-700/80 dark:bg-navy-900/90 dark:text-ink-secondary">
        Click any land location in Sri Lanka to inspect its forecast
      </div>

      <MapContainer
        center={SRI_LANKA_CENTER}
        zoom={7}
        minZoom={6}
        maxZoom={15}
        zoomControl={true}
        scrollWheelZoom={true}
        className="h-full w-full"
      >
        <TileLayer
          key={layerKey}
          attribution={activeLayer.attribution}
          url={activeLayer.url}
        />

        <div className="pointer-events-none absolute left-12 top-3 z-[400]">
          <div className="pointer-events-auto">
            <ResetSriLankaViewButton />
          </div>
        </div>

        <MapClickHandler onSelectLocation={onSelectLocation} />
        <MapViewSync selectedLocation={selectedLocation} panSeq={panSeq} />

        {selectedLocation && (
          <CircleMarker
            center={[selectedLocation.lat, selectedLocation.lon]}
            radius={9}
            pathOptions={{
              color: "#65E5F5",
              weight: 3,
              fillColor: "#168BDE",
              fillOpacity: 0.85,
            }}
          >
            <Popup>
              <div className="text-xs leading-relaxed">
                <p className="font-semibold text-slate-900">
                  {selectedLocation.label || "Selected Location"}
                </p>
                <p className="font-mono text-slate-600">
                  {selectedLocation.lat.toFixed(4)}°N,{" "}
                  {selectedLocation.lon.toFixed(4)}°E
                </p>
                <p className="mt-1 text-[11px] text-ocean-600">
                  Model-estimated forecast target
                </p>
              </div>
            </Popup>
          </CircleMarker>
        )}
      </MapContainer>
    </div>
  );
}
