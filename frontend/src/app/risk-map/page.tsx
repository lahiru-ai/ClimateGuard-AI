"use client";

import React, { useEffect, useMemo, useState } from "react";
import dynamic from "next/dynamic";
import { climateGuardApi, ApiClientError } from "@/lib/api-client";
import type {
  DataAvailabilityResponse,
  FloodAssessmentResponse,
  GeoJSONFeature,
  LandslideAssessmentResponse,
  StudyAreaResponse,
} from "@/lib/types";
import {
  ApiErrorBanner,
  EmptyStateCard,
  EvidenceBadge,
  RiskBadge,
  SectionCard,
} from "@/components/StatusPrimitives";

const LeafletRiskMap = dynamic(
  () => import("@/components/LeafletRiskMap"),
  {
    ssr: false,
    loading: () => (
      <div className="flex h-[460px] items-center justify-center rounded-xl border border-slate-200 bg-slate-100 text-xs text-slate-500 dark:border-slate-800 dark:bg-navy-900 dark:text-slate-400">
        Loading Leaflet GIS map...
      </div>
    ),
  }
);

function isInsideKaluGangaBbox(
  lat: number,
  lon: number,
  bbox?: { min_lon: number; min_lat: number; max_lon: number; max_lat: number }
): boolean {
  const b = bbox || { min_lon: 79.9, min_lat: 6.4, max_lon: 80.7, max_lat: 6.95 };
  return lat >= b.min_lat && lat <= b.max_lat && lon >= b.min_lon && lon <= b.max_lon;
}

export default function RiskMapPage() {
  const [studyArea, setStudyArea] = useState<StudyAreaResponse | null>(null);
  const [availability, setAvailability] = useState<DataAvailabilityResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [mapError, setMapError] = useState<string | null>(null);

  // Layer toggles
  const [showStudyArea, setShowStudyArea] = useState(true);
  const [showReferencePoints, setShowReferencePoints] = useState(true);

  // Coordinate selection & point assessment
  const [selectedCoords, setSelectedCoords] = useState<{ lat: number; lon: number }>({
    lat: 6.6828,
    lon: 80.4034,
  });
  const [hazardMode, setHazardMode] = useState<"flood" | "landslide">("flood");
  const [rain24h, setRain24h] = useState("");
  const [assessLoading, setAssessLoading] = useState(false);
  const [assessError, setAssessError] = useState<string | null>(null);
  const [assessment, setAssessment] = useState<
    FloodAssessmentResponse | LandslideAssessmentResponse | null
  >(null);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setMapError(null);

    Promise.all([
      climateGuardApi.getStudyArea(),
      climateGuardApi.getDataAvailability(),
    ])
      .then(([sa, av]) => {
        if (!active) return;
        if (!sa.geojson || sa.geojson.type !== "FeatureCollection" || !Array.isArray(sa.geojson.features)) {
          setMapError("Invalid GeoJSON FeatureCollection returned by backend.");
          return;
        }
        setStudyArea(sa);
        setAvailability(av);
      })
      .catch((err: unknown) => {
        if (!active) return;
        setMapError(
          err instanceof ApiClientError
            ? err.message
            : "Unable to load study-area GeoJSON from FastAPI backend."
        );
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, []);

  const features: GeoJSONFeature[] = useMemo(
    () => studyArea?.geojson?.features || [],
    [studyArea]
  );

  const withinAoi = isInsideKaluGangaBbox(
    selectedCoords.lat,
    selectedCoords.lon,
    availability?.geographic_coverage?.approximate_bbox_wgs84
  );

  const runPointAssessment = async () => {
    setAssessLoading(true);
    setAssessError(null);
    setAssessment(null);

    const parsedRain24 = rain24h.trim() ? Number(rain24h.trim()) : null;
    const payload = {
      station_id: "MAP-POINT",
      latitude: selectedCoords.lat,
      longitude: selectedCoords.lon,
      observation_time: new Date().toISOString(),
      rain_24h: parsedRain24 !== null && Number.isFinite(parsedRain24) ? parsedRain24 : null,
      rainfall_unit: "mm",
      provenance_label: "synthetic_test_data" as const,
    };

    try {
      const res =
        hazardMode === "flood"
          ? await climateGuardApi.assessFlood(payload)
          : await climateGuardApi.assessLandslide(payload);
      setAssessment(res);
    } catch (err: unknown) {
      setAssessError(
        err instanceof ApiClientError ? err.message : "Point assessment failed."
      );
    } finally {
      setAssessLoading(false);
    }
  };

  return (
    <div className="space-y-5">
      {mapError && <ApiErrorBanner title="GIS Data Load Error" message={mapError} />}

      <div className="grid gap-5 lg:grid-cols-3">
        {/* Left 2 Columns: Interactive Leaflet Map + Legend */}
        <div className="space-y-4 lg:col-span-2">
          <SectionCard
            title="Interactive Kalu Ganga Study-Area Map"
            subtitle="OpenStreetMap basemap • Click anywhere on the map to select coordinates"
          >
            {loading ? (
              <div className="h-[460px] animate-pulse rounded-xl bg-slate-200 dark:bg-slate-800" />
            ) : (
              <LeafletRiskMap
                studyAreaFeatures={features}
                showStudyArea={showStudyArea}
                showReferencePoints={showReferencePoints}
                selectedCoords={selectedCoords}
                onSelectCoords={(lat, lon) => setSelectedCoords({ lat, lon })}
              />
            )}
            <p className="mt-2 text-[11px] text-slate-500 dark:text-slate-400">
              Tiles provided by OpenStreetMap (© OpenStreetMap contributors) under OSM tile usage policy.
              This map displays an approximate, unverified study-area placeholder—not an official watershed or inundation map.
            </p>
          </SectionCard>

          {/* Map Legend */}
          <SectionCard
            title="Map Legend"
            subtitle="Informational symbology (neutral colors; never implies official warning levels)"
          >
            <div className="grid gap-3 text-xs sm:grid-cols-2 md:grid-cols-3">
              <div className="flex items-center gap-2">
                <span className="inline-block h-3 w-5 border-2 border-dashed border-sky-400 bg-sky-400/10" />
                <span>Approximate Study Area (Unverified AOI)</span>
              </div>
              <div className="flex items-center gap-2">
                <span className="inline-block h-3 w-3 rounded-full border-2 border-slate-600 bg-slate-400" />
                <span>Unverified Reference Points</span>
              </div>
              <div className="flex items-center gap-2">
                <span className="inline-block h-3 w-3 rounded-full border-2 border-sky-600 bg-sky-400" />
                <span>Selected Assessment Point</span>
              </div>
              <div className="flex items-center gap-2">
                <span className="inline-block h-3 w-3 rounded border border-emerald-500 bg-emerald-500/20" />
                <span>Verified Geo Features (None local yet)</span>
              </div>
              <div className="flex items-center gap-2">
                <span className="inline-block h-3 w-5 border border-slate-400 bg-slate-300/40 dark:bg-slate-700/40" />
                <span>Unavailable Data Layers (DEM / River / Slope)</span>
              </div>
            </div>
          </SectionCard>
        </div>

        {/* Right Column: Layer Controls + Info & Point Assessment Panel */}
        <div className="space-y-4">
          <SectionCard
            title="Map Layers"
            subtitle="Unavailable layers remain disabled until real data is ingested"
          >
            <div className="space-y-2.5 text-xs">
              <label className="flex items-center justify-between">
                <span>Base Map (OpenStreetMap)</span>
                <input type="checkbox" checked readOnly className="accent-sky-600" />
              </label>
              <label className="flex items-center justify-between">
                <span>Approximate Study Area (Unverified)</span>
                <input
                  type="checkbox"
                  checked={showStudyArea}
                  onChange={(e) => setShowStudyArea(e.target.checked)}
                  className="accent-sky-600"
                />
              </label>
              <label className="flex items-center justify-between">
                <span>Reference Points (Unverified)</span>
                <input
                  type="checkbox"
                  checked={showReferencePoints}
                  onChange={(e) => setShowReferencePoints(e.target.checked)}
                  className="accent-sky-600"
                />
              </label>

              <hr className="border-slate-200 dark:border-slate-800" />

              {[
                "River Network (No verified HydroSHEDS)",
                "Elevation (Copernicus DEM missing)",
                "Slope (Requires real DEM)",
                "Flood Risk Zones (Point assessment only)",
                "Landslide Risk Zones (Point assessment only)",
              ].map((label) => (
                <div
                  key={label}
                  className="flex items-center justify-between text-slate-400 dark:text-slate-500"
                >
                  <span>{label}</span>
                  <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] dark:bg-slate-800">
                    Unavailable
                  </span>
                </div>
              ))}
            </div>
          </SectionCard>

          <SectionCard
            title="Selected Location & Point Assessment"
            subtitle="Evaluates a single point only (never expands to a risk zone)"
          >
            <div className="space-y-3 text-xs">
              <div className="rounded-lg border border-slate-200 p-2.5 dark:border-slate-800">
                <p className="text-slate-500 dark:text-slate-400">Coordinates (WGS84)</p>
                <p className="mt-0.5 font-mono font-semibold">
                  {selectedCoords.lat.toFixed(4)}, {selectedCoords.lon.toFixed(4)}
                </p>
                <p
                  className={`mt-1 text-[11px] font-medium ${
                    withinAoi
                      ? "text-sky-600 dark:text-sky-400"
                      : "text-amber-600 dark:text-amber-400"
                  }`}
                >
                  {withinAoi
                    ? "Inside approximate Kalu Ganga AOI bounding box"
                    : "Outside supported Kalu Ganga study area"}
                </p>
              </div>

              {studyArea && (
                <div className="rounded-lg border border-slate-200 p-2.5 text-[11px] text-slate-600 dark:border-slate-800 dark:text-slate-400">
                  <p>
                    <strong>GeoJSON Area:</strong> {studyArea.validation_report.area_km2} km²
                  </p>
                  <p>
                    <strong>Verified Watershed:</strong>{" "}
                    {studyArea.validation_report.is_verified_watershed ? "Yes" : "No (Placeholder)"}
                  </p>
                </div>
              )}

              <div className="grid grid-cols-2 gap-2">
                <select
                  value={hazardMode}
                  onChange={(e) => setHazardMode(e.target.value as "flood" | "landslide")}
                  aria-label="Hazard type"
                  className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-navy-950"
                >
                  <option value="flood">Flood</option>
                  <option value="landslide">Landslide</option>
                </select>
                <input
                  type="number"
                  step="any"
                  placeholder="24h rain (mm, optional)"
                  value={rain24h}
                  onChange={(e) => setRain24h(e.target.value)}
                  className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-navy-950"
                />
              </div>

              <button
                type="button"
                onClick={runPointAssessment}
                disabled={assessLoading}
                className="w-full rounded-lg bg-sky-600 px-3 py-2 text-xs font-semibold text-white hover:bg-sky-500 disabled:opacity-50"
              >
                {assessLoading
                  ? "Running Point Assessment..."
                  : "Assess Selected Point (Synthetic Test Input)"}
              </button>

              {assessError && (
                <ApiErrorBanner title="Point Assessment Error" message={assessError} />
              )}

              {!assessment && !assessError && (
                <EmptyStateCard
                  title="No point assessment run"
                  message="Click the map and run an assessment to view indicators, evidence quality, and uncertainty."
                />
              )}

              {assessment && (
                <div className="space-y-2 rounded-lg border border-slate-200 p-3 dark:border-slate-800">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-semibold capitalize">{hazardMode} Prototype</span>
                    <RiskBadge category={assessment.risk_category} />
                  </div>
                  <EvidenceBadge quality={assessment.evidence_quality} />
                  <p className="text-[11px] text-slate-500 dark:text-slate-400">
                    <strong>Uncertainty:</strong>{" "}
                    {assessment.uncertainty_report.model_uncertainty_level} •{" "}
                    <strong>Missing:</strong>{" "}
                    {assessment.missing_features.join(", ") || "None"}
                  </p>
                  <p className="text-[11px] text-slate-500 dark:text-slate-400">
                    {assessment.disclaimer}
                  </p>
                </div>
              )}
            </div>
          </SectionCard>
        </div>
      </div>
    </div>
  );
}
