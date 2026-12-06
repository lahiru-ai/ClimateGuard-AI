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
import { LocateFixed, Maximize2, Minimize2 } from "lucide-react";

const SRI_LANKA_BOUNDS: LatLngBoundsExpression = [
  [5.85, 79.5],
  [9.9, 81.95],
];

const SRI_LANKA_CENTER: [number, number] = [7.8731, 80.7718];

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
      className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700/80 bg-navy-900/95 px-2.5 py-1.5 text-xs font-medium text-slate-100 shadow-sm backdrop-blur hover:bg-slate-800"
      title="Reset view to Sri Lanka"
    >
      <LocateFixed className="h-3.5 w-3.5 text-sky-400" />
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

  return (
    <div
      ref={containerRef}
      className={`relative isolate z-0 overflow-hidden rounded-xl border border-slate-800 bg-navy-950 ${
        isFullscreen ? "h-screen w-screen" : "h-[460px] w-full"
      }`}
    >
      {/* Floating Map Controls */}
      <div className="pointer-events-none absolute right-3 top-3 z-[400] flex items-center gap-2">
        <div className="pointer-events-auto flex items-center gap-2">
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

      {/* Bottom-left instruction pill */}
      <div className="pointer-events-none absolute bottom-3 left-3 z-[400] rounded-lg border border-slate-700/80 bg-navy-900/90 px-3 py-1.5 text-[11px] text-slate-300 shadow-sm backdrop-blur">
        Click any land location in Sri Lanka to inspect its 24-hour model forecast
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
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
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
              color: "#38bdf8",
              weight: 2.5,
              fillColor: "#0284c7",
              fillOpacity: 0.75,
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
                <p className="mt-1 text-[11px] text-sky-700">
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
