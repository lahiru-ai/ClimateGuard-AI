"use client";

import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import dynamic from "next/dynamic";
import type { LatLngBoundsExpression } from "leaflet";
import { climateGuardApi, ApiClientError } from "@/lib/api-client";
import type {
  BasinsResponse,
  DataAvailabilityResponse,
  DistrictsResponse,
  GeoJSONFeature,
  GeographicCoverageRegistryResponse,
  NationalBoundaryResponse,
  RiskMapAssessmentPair,
  RiskMapPointResponse,
  RiverNetworkResponse,
  StudyAreaResponse,
  TerrainSummaryResponse,
  WatershedStatusResponse,
} from "@/lib/types";
import {
  ApiErrorBanner,
  EmptyStateCard,
  EvidenceBadge,
  RiskBadge,
  SectionCard,
} from "@/components/StatusPrimitives";
import { useExperience } from "@/components/ExperienceContext";
import { AiExplainButton } from "@/components/AiExplainButton";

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

interface TemporalHistoryEntry {
  id: string;
  assessmentTimestamp: string;
  latitude: number;
  longitude: number;
  mode: "live_weather" | "synthetic_test";
  rain24h: number | null;
  forecast24h: number | null;
  floodCategory: string;
  floodIndex: number | null;
  landslideCategory: string;
  landslideIndex: number | null;
  freshness: string;
  inputSignature: string;
  inputsUnchanged: boolean;
}

function isInsideKaluGangaBbox(
  lat: number,
  lon: number,
  bbox?: { min_lon: number; min_lat: number; max_lon: number; max_lat: number }
): boolean {
  const b = bbox || { min_lon: 79.9, min_lat: 6.4, max_lon: 80.7, max_lat: 6.95 };
  return lat >= b.min_lat && lat <= b.max_lat && lon >= b.min_lon && lon <= b.max_lon;
}

function fmtNum(val: number | null | undefined, unit = "", digits = 1): string {
  if (val === null || val === undefined || !Number.isFinite(val)) return "Unavailable";
  return `${val.toFixed(digits)}${unit ? ` ${unit}` : ""}`;
}

function fmtTimestamp(iso: string | null | undefined): string {
  if (!iso) return "Unavailable";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString("en-LK", {
    year: "numeric",
    month: "short",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  });
}

function FreshnessPill({ status }: { status: string }) {
  const map: Record<string, { label: string; cls: string }> = {
    fresh_live: {
      label: "Fresh (Live NWP)",
      cls: "border-emerald-300 bg-emerald-50 text-emerald-700 dark:border-emerald-800 dark:bg-emerald-950/50 dark:text-emerald-300",
    },
    fresh_cached: {
      label: "Fresh (Cached NWP)",
      cls: "border-sky-300 bg-sky-50 text-sky-700 dark:border-sky-800 dark:bg-sky-950/50 dark:text-sky-300",
    },
    stale_cached_fallback: {
      label: "Stale Cached Fallback",
      cls: "border-amber-300 bg-amber-50 text-amber-800 dark:border-amber-800 dark:bg-amber-950/50 dark:text-amber-300",
    },
    synthetic_test: {
      label: "Synthetic Test Input",
      cls: "border-violet-300 bg-violet-50 text-violet-700 dark:border-violet-800 dark:bg-violet-950/50 dark:text-violet-300",
    },
    unavailable: {
      label: "Weather Unavailable",
      cls: "border-rose-300 bg-rose-50 text-rose-700 dark:border-rose-800 dark:bg-rose-950/50 dark:text-rose-300",
    },
  };
  const cfg = map[status] || {
    label: status,
    cls: "border-slate-300 bg-slate-100 text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300",
  };
  return (
    <span className={`inline-flex items-center rounded-full border px-2 py-0.5 text-[10px] font-medium ${cfg.cls}`}>
      {cfg.label}
    </span>
  );
}

function AssessmentPairCards({
  pair,
  isForecast,
}: {
  pair: RiskMapAssessmentPair;
  isForecast: boolean;
}) {
  const { viewMode } = useExperience();
  const { flood, landslide } = pair;
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="text-[11px] font-semibold text-slate-600 dark:text-ink-secondary">
          {isForecast ? "Next 24h Model Projection" : "Current Point Assessment"}
        </span>
        <AiExplainButton
          label="What does this risk level mean?"
          questionPrompt="Explain the flood and landslide risk categories and evidence quality shown for this map point in plain language. Clearly distinguish prototype model estimates from official warnings."
          contextSummary={`Mode: ${isForecast ? "Next 24h Forecast Projection" : "Current Assessment"}. Flood Risk: ${flood.risk_category} (Evidence: ${flood.evidence_quality}, Index: ${flood.provisional_composite_index ?? "N/A"}). Landslide Risk: ${landslide.risk_category} (Evidence: ${landslide.evidence_quality}, Index: ${landslide.provisional_composite_index ?? "N/A"}).`}
        />
      </div>
      {isForecast && (
        <div className="rounded-lg border border-amber-300 bg-amber-50/70 px-3 py-2 text-[11px] text-amber-900 dark:border-amber-800/70 dark:bg-amber-950/40 dark:text-amber-200">
          <strong>Forecast Projection (Next 24h):</strong>{" "}
          {fmtTimestamp(pair.window_start)} → {fmtTimestamp(pair.window_end)}.{" "}
          Driven by Open-Meteo NWP forecast rainfall, <strong>not observed rainfall</strong>.
        </div>
      )}

      {/* Flood Card */}
      <div className="space-y-2 rounded-lg border border-slate-200 p-3 dark:border-slate-800">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="font-semibold">
            {isForecast
              ? "Flood Projection (Next 24h Model Forecast)"
              : "Flood Prototype Assessment (Current)"}
          </span>
          <RiskBadge category={flood.risk_category} />
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <EvidenceBadge quality={flood.evidence_quality} />
          <span className="font-mono text-[11px] text-slate-600 dark:text-slate-300">
            Provisional Index (0–1, Not a Probability):{" "}
            {flood.provisional_composite_index !== null
              ? flood.provisional_composite_index.toFixed(3)
              : "N/A"}
          </span>
        </div>
        {flood.reduced_capability_due_to_missing_terrain && (
          <p className="rounded bg-amber-50 px-2 py-1 text-[10px] text-amber-800 dark:bg-amber-950/40 dark:text-amber-200">
            Reduced-Capability Mode: DEM terrain unavailable here; index reflects rainfall indicators only.
          </p>
        )}
        {flood.contributing_indicators && flood.contributing_indicators.length > 0 && (
          <p className="text-[11px] text-slate-600 dark:text-slate-300">
            <strong>Contributing Indicators:</strong> {flood.contributing_indicators.join(", ")}
          </p>
        )}
        <p className="text-[11px] text-slate-500 dark:text-slate-400">
          <strong>Uncertainty:</strong> {flood.uncertainty_report.model_uncertainty_level} •{" "}
          <strong>Available:</strong> {flood.available_features.join(", ") || "None"}
        </p>
        <p className="text-[11px] text-slate-500 dark:text-slate-400">
          <strong>Missing:</strong> {flood.missing_features.join(", ") || "None"}
        </p>
        {flood.excluded_unvalidated_indicators && flood.excluded_unvalidated_indicators.length > 0 && (
          <p className="text-[11px] text-slate-500 dark:text-slate-400">
            <strong>Excluded (unvalidated):</strong>{" "}
            {flood.excluded_unvalidated_indicators.join(", ")}
          </p>
        )}
      </div>

      {/* Landslide Card */}
      <div className="space-y-2 rounded-lg border border-slate-200 p-3 dark:border-slate-800">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="font-semibold">
            {isForecast
              ? "Landslide Projection (Next 24h Model Forecast)"
              : "Landslide Prototype Assessment (Current)"}
          </span>
          <RiskBadge category={landslide.risk_category} />
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <EvidenceBadge quality={landslide.evidence_quality} />
          <span className="font-mono text-[11px] text-slate-600 dark:text-slate-300">
            Provisional Index (0–1, Not a Probability):{" "}
            {landslide.provisional_composite_index !== null
              ? landslide.provisional_composite_index.toFixed(3)
              : "N/A"}
          </span>
        </div>
        {landslide.reduced_capability_due_to_missing_terrain && (
          <p className="rounded bg-amber-50 px-2 py-1 text-[10px] text-amber-800 dark:bg-amber-950/40 dark:text-amber-200">
            Reduced-Capability Mode: DEM slope unavailable here; index reflects rainfall &amp; soil moisture only.
          </p>
        )}
        {landslide.contributing_indicators && landslide.contributing_indicators.length > 0 && (
          <p className="text-[11px] text-slate-600 dark:text-slate-300">
            <strong>Contributing Indicators:</strong> {landslide.contributing_indicators.join(", ")}
          </p>
        )}
        {viewMode !== "simple" && (
          <>
            <p className="text-[11px] text-slate-500 dark:text-slate-400">
              <strong>Uncertainty:</strong> {landslide.uncertainty_report.model_uncertainty_level} •{" "}
              <strong>Available:</strong> {landslide.available_features.join(", ") || "None"}
            </p>
            <p className="text-[11px] text-slate-500 dark:text-slate-400">
              <strong>Missing:</strong> {landslide.missing_features.join(", ") || "None"}
            </p>
          </>
        )}
      </div>

      {/* Separated Informational NBRO Rainfall Threshold Check */}
      {landslide.nbro_reference_check && (
        <div className="rounded-lg border border-slate-200 bg-slate-50/70 p-2.5 text-[11px] dark:border-slate-800 dark:bg-navy-950/50">
          <p className="font-semibold text-slate-700 dark:text-slate-200">
            Informational NBRO Rainfall Threshold Check (Not an Official Advisory)
          </p>
          <p className="mt-0.5 text-slate-600 dark:text-slate-300">
            <strong>Reference Level:</strong> {landslide.nbro_reference_check.criterion_level}
          </p>
          <p className="mt-0.5 text-[10px] text-slate-500 dark:text-slate-400">
            {landslide.nbro_reference_check.criterion_description}{" "}
            Prototype landslide categories above are separate uncalibrated research indices, not NBRO warnings.
          </p>
        </div>
      )}
    </div>
  );
}

export default function RiskMapPage() {
  const { setActivePageContext } = useExperience();
  const [studyArea, setStudyArea] = useState<StudyAreaResponse | null>(null);
  const [availability, setAvailability] = useState<DataAvailabilityResponse | null>(null);
  const [riverNetwork, setRiverNetwork] = useState<RiverNetworkResponse | null>(null);
  const [watershedStatus, setWatershedStatus] = useState<WatershedStatusResponse | null>(null);
  const [terrainSummary, setTerrainSummary] = useState<TerrainSummaryResponse | null>(null);
  const [nationalBoundary, setNationalBoundary] = useState<NationalBoundaryResponse | null>(null);
  const [districtsData, setDistrictsData] = useState<DistrictsResponse | null>(null);
  const [basinsData, setBasinsData] = useState<BasinsResponse | null>(null);
  const [coverageRegistry, setCoverageRegistry] =
    useState<GeographicCoverageRegistryResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [mapError, setMapError] = useState<string | null>(null);

  // Geographic Navigation & Layer toggles
  const [navLevel, setNavLevel] = useState<"national" | "regional" | "local">("national");
  const [selectedDistrictName, setSelectedDistrictName] = useState<string | null>(null);
  const [focusBounds, setFocusBounds] = useState<LatLngBoundsExpression | null>(null);
  const [showNationalBoundary, setShowNationalBoundary] = useState(true);
  const [showDistricts, setShowDistricts] = useState(true);
  const [showStudyArea, setShowStudyArea] = useState(true);
  const [showReferencePoints, setShowReferencePoints] = useState(true);
  const [showRivers, setShowRivers] = useState(true);
  const [showCandidateWatershed, setShowCandidateWatershed] = useState(true);

  // Coordinate selection & assessment mode
  const [selectedCoords, setSelectedCoords] = useState<{ lat: number; lon: number }>({
    lat: 6.6828,
    lon: 80.4034,
  });
  const [mode, setMode] = useState<"live_weather" | "synthetic_test">("live_weather");
  const [activeConditionTab, setActiveConditionTab] = useState<"current" | "forecast">("current");

  // Synthetic test inputs (only used when mode === "synthetic_test")
  const [synRain1h, setSynRain1h] = useState("");
  const [synRain24h, setSynRain24h] = useState("");
  const [synRain72h, setSynRain72h] = useState("");
  const [synSoilPct, setSynSoilPct] = useState("");

  // Assessment state & temporal history
  const [assessLoading, setAssessLoading] = useState(false);
  const [assessError, setAssessError] = useState<string | null>(null);
  const [assessment, setAssessment] = useState<RiskMapPointResponse | null>(null);
  const [history, setHistory] = useState<TemporalHistoryEntry[]>([]);
  const lastSigRef = useRef<string | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setMapError(null);

    Promise.all([
      climateGuardApi.getStudyArea(),
      climateGuardApi.getDataAvailability(),
      climateGuardApi.getRiverNetwork().catch(() => null),
      climateGuardApi.getWatershedStatus().catch(() => null),
      climateGuardApi.getTerrainSummary().catch(() => null),
      climateGuardApi.getNationalBoundary().catch(() => null),
      climateGuardApi.getDistricts().catch(() => null),
      climateGuardApi.getBasins().catch(() => null),
      climateGuardApi.getCoverageRegistry().catch(() => null),
    ])
      .then(([sa, av, rn, ws, ts, nb, dist, bas, reg]) => {
        if (!active) return;
        if (
          !sa.geojson ||
          sa.geojson.type !== "FeatureCollection" ||
          !Array.isArray(sa.geojson.features)
        ) {
          setMapError("Invalid GeoJSON FeatureCollection returned by backend.");
          return;
        }
        setStudyArea(sa);
        setAvailability(av);
        setRiverNetwork(rn);
        setWatershedStatus(ws);
        setTerrainSummary(ts);
        setNationalBoundary(nb);
        setDistrictsData(dist);
        setBasinsData(bas);
        setCoverageRegistry(reg);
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

  const runAssessment = useCallback(
    async (
      coords: { lat: number; lon: number },
      runMode: "live_weather" | "synthetic_test"
    ) => {
      if (abortRef.current) {
        abortRef.current.abort();
      }
      const controller = new AbortController();
      abortRef.current = controller;

      setAssessLoading(true);
      setAssessError(null);

      const parseOpt = (raw: string): number | null => {
        const trimmed = raw.trim();
        if (!trimmed) return null;
        const n = Number(trimmed);
        return Number.isFinite(n) ? n : null;
      };

      try {
        const res = await climateGuardApi.assessRiskMapPoint(
          {
            latitude: coords.lat,
            longitude: coords.lon,
            mode: runMode,
            ...(runMode === "synthetic_test"
              ? {
                  rain_1h: parseOpt(synRain1h),
                  rain_24h: parseOpt(synRain24h),
                  rain_72h: parseOpt(synRain72h),
                  soil_moisture_pct: parseOpt(synSoilPct),
                }
              : {}),
            previous_input_signature: lastSigRef.current,
          },
          controller.signal
        );

        lastSigRef.current = res.input_signature;
        setAssessment(res);
        setActivePageContext({
          route: "/risk-map",
          title: "Risk Map",
          summary: `Point (${res.location.latitude.toFixed(3)}°N, ${res.location.longitude.toFixed(3)}°E): Flood=${res.current_assessment.flood.risk_category}, Landslide=${res.current_assessment.landslide.risk_category}, Evidence=${res.current_assessment.flood.evidence_quality}`,
        });
        if (res.forecast_assessment === null && activeConditionTab === "forecast") {
          setActiveConditionTab("current");
        }

        const entry: TemporalHistoryEntry = {
          id: res.assessment_id,
          assessmentTimestamp: res.assessment_timestamp,
          latitude: res.location.latitude,
          longitude: res.location.longitude,
          mode: res.mode,
          rain24h: res.weather_summary.rain_24h_mm,
          forecast24h: res.weather_summary.forecast_next_24h_rain_mm,
          floodCategory: res.current_assessment.flood.risk_category,
          floodIndex: res.current_assessment.flood.provisional_composite_index,
          landslideCategory: res.current_assessment.landslide.risk_category,
          landslideIndex: res.current_assessment.landslide.provisional_composite_index,
          freshness: res.weather_summary.freshness_status,
          inputSignature: res.input_signature,
          inputsUnchanged: res.inputs_unchanged,
        };
        setHistory((prev) => [entry, ...prev].slice(0, 10));
      } catch (err: unknown) {
        if (err instanceof DOMException && err.name === "AbortError") {
          return;
        }
        setAssessError(
          err instanceof ApiClientError ? err.message : "Point assessment failed."
        );
      } finally {
        if (abortRef.current === controller) {
          setAssessLoading(false);
        }
      }
    },
    [synRain1h, synRain24h, synRain72h, synSoilPct, activeConditionTab]
  );

  // Automatically fetch live-weather assessment when coordinate changes in live_weather mode
  useEffect(() => {
    if (mode === "live_weather") {
      runAssessment(selectedCoords, "live_weather");
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedCoords, mode]);

  const features: GeoJSONFeature[] = useMemo(
    () => studyArea?.geojson?.features || [],
    [studyArea]
  );

  const candidateRiverFeatures: GeoJSONFeature[] = useMemo(
    () =>
      riverNetwork?.candidate_river_available &&
      Array.isArray(riverNetwork.candidate_geojson?.features)
        ? riverNetwork.candidate_geojson.features
        : [],
    [riverNetwork]
  );

  const verifiedRiverFeatures: GeoJSONFeature[] = useMemo(
    () =>
      riverNetwork?.verified_river_available &&
      Array.isArray(riverNetwork.verified_geojson?.features)
        ? riverNetwork.verified_geojson.features
        : [],
    [riverNetwork]
  );

  const candidateWatershedFeatures: GeoJSONFeature[] = useMemo(
    () =>
      watershedStatus?.candidate_watershed_available &&
      Array.isArray(watershedStatus.candidate_watershed?.geojson?.features)
        ? watershedStatus.candidate_watershed.geojson.features
        : [],
    [watershedStatus]
  );

  const withinAoi = isInsideKaluGangaBbox(
    selectedCoords.lat,
    selectedCoords.lon,
    availability?.geographic_coverage?.approximate_bbox_wgs84
  );

  const prevHistoryEntry = history.length > 1 ? history[1] : null;

  const selectedDistrictObj = useMemo(
    () =>
      districtsData?.features.find(
        (d) => d.properties.adm2_name === selectedDistrictName
      )?.properties ?? null,
    [districtsData, selectedDistrictName]
  );

  const handleSelectNationalView = () => {
    setNavLevel("national");
    setSelectedDistrictName(null);
    setFocusBounds(
      nationalBoundary?.default_viewport?.bounds ?? [
        [5.85, 79.45],
        [9.9, 81.95],
      ]
    );
  };

  const handleSelectDistrict = async (distName: string) => {
    if (!distName) {
      handleSelectNationalView();
      return;
    }
    setNavLevel("regional");
    setSelectedDistrictName(distName);
    try {
      const res = await climateGuardApi.getDistricts(distName);
      const ft = res.features[0];
      if (ft) {
        const b = ft.properties.bbox;
        setFocusBounds([
          [b[1], b[0]],
          [b[3], b[2]],
        ]);
        setSelectedCoords({
          lat: Number(ft.properties.center_lat.toFixed(4)),
          lon: Number(ft.properties.center_lon.toFixed(4)),
        });
      }
    } catch {
      const localFt = districtsData?.features.find(
        (f) => f.properties.adm2_name === distName
      );
      if (localFt) {
        const b = localFt.properties.bbox;
        setFocusBounds([
          [b[1], b[0]],
          [b[3], b[2]],
        ]);
      }
    }
  };

  const handleSelectKaluGangaBasin = () => {
    setNavLevel("regional");
    setSelectedDistrictName(null);
    const kalu = basinsData?.basins[0];
    setFocusBounds(
      kalu?.bounds ?? [
        [6.4, 79.9],
        [6.95, 80.7],
      ]
    );
  };

  const handleSelectLocalPoint = (lat: number, lon: number) => {
    setNavLevel("local");
    setSelectedCoords({ lat, lon });
    setFocusBounds([
      [lat - 0.08, lon - 0.08],
      [lat + 0.08, lon + 0.08],
    ]);
  };

  return (
    <div className="space-y-5">
      {/* Page Title & Persistent Research Disclaimer */}
      <div className="flex flex-col gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-sm dark:border-slate-800 dark:bg-navy-900">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-xl font-bold text-forest-900 dark:text-slate-100">
              Risk Map
            </h2>
            <p className="text-xs font-medium text-sky-700 dark:text-sky-300">
              Sri Lanka • National Flood &amp; Landslide Research Prototype
            </p>
          </div>
          <div className="flex flex-wrap gap-1.5 text-[11px]">
            <button
              type="button"
              onClick={handleSelectNationalView}
              className={`rounded-lg border px-2.5 py-1 font-medium transition ${
                navLevel === "national"
                  ? "border-emerald-500 bg-emerald-50 text-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-200"
                  : "border-slate-300 text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
              }`}
            >
              National: Sri Lanka
            </button>
            <button
              type="button"
              onClick={handleSelectKaluGangaBasin}
              className={`rounded-lg border px-2.5 py-1 font-medium transition ${
                navLevel === "regional" && !selectedDistrictName
                  ? "border-sky-500 bg-sky-50 text-sky-800 dark:bg-sky-950/60 dark:text-sky-200"
                  : "border-slate-300 text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
              }`}
            >
              Basin: Kalu Ganga (Candidate)
            </button>
          </div>
        </div>

        {/* 3-Level Geographic Navigation Controls */}
        <div className="grid gap-2.5 border-t border-slate-100 pt-3 text-xs sm:grid-cols-3 dark:border-slate-800">
          <div>
            <label className="mb-1 block text-[11px] font-medium text-slate-600 dark:text-slate-400">
              Regional View • Districts (ADM2 — Not Watersheds)
            </label>
            <select
              value={selectedDistrictName || ""}
              onChange={(e) => void handleSelectDistrict(e.target.value)}
              className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-slate-800 dark:border-slate-700 dark:bg-navy-950 dark:text-slate-200"
            >
              <option value="">All Sri Lanka (25 Districts)</option>
              {(districtsData?.features || []).map((f) => (
                <option key={f.properties.adm2_pcode} value={f.properties.adm2_name}>
                  {f.properties.adm2_name} ({f.properties.adm1_name})
                  {f.properties.research_area_status === "kalu_ganga_research_area"
                    ? " — Kalu Ganga Research"
                    : ""}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="mb-1 block text-[11px] font-medium text-slate-600 dark:text-slate-400">
              Regional View • River Basins
            </label>
            <select
              value={navLevel === "regional" && !selectedDistrictName ? "kalu_ganga_candidate" : ""}
              onChange={(e) => {
                if (e.target.value === "kalu_ganga_candidate") {
                  handleSelectKaluGangaBasin();
                } else {
                  handleSelectNationalView();
                }
              }}
              className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-slate-800 dark:border-slate-700 dark:bg-navy-950 dark:text-slate-200"
            >
              <option value="">National Basins: Unavailable Locally</option>
              {(basinsData?.basins || []).map((b) => (
                <option key={b.basin_id} value={b.basin_id}>
                  {b.basin_name}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="mb-1 block text-[11px] font-medium text-slate-600 dark:text-slate-400">
              Local Research View • Kalu Ganga Reference Points (9)
            </label>
            <select
              value=""
              onChange={(e) => {
                const st = terrainSummary?.stations?.find(
                  (s) => s.station_id === e.target.value
                );
                if (st) {
                  handleSelectLocalPoint(st.latitude, st.longitude);
                }
              }}
              className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-slate-800 dark:border-slate-700 dark:bg-navy-950 dark:text-slate-200"
            >
              <option value="">Jump to approximate reference point...</option>
              {(terrainSummary?.stations || []).map((s) => (
                <option key={s.station_id} value={s.station_id}>
                  {s.station_id}: {s.station_name} (Approx.)
                </option>
              ))}
            </select>
          </div>
        </div>

        {selectedDistrictObj && (
          <div className="rounded-lg border border-amber-200 bg-amber-50/70 px-3 py-2 text-[11px] text-amber-900 dark:border-amber-900/50 dark:bg-amber-950/30 dark:text-amber-200">
            <strong>{selectedDistrictObj.adm2_name} District</strong> ({selectedDistrictObj.adm1_name} Province):{" "}
            {selectedDistrictObj.limitations}
          </div>
        )}

        <p className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-[11px] text-slate-700 dark:border-slate-800 dark:bg-navy-950/60 dark:text-slate-300">
          This platform is a research prototype. Geographic coverage, data availability and risk
          classifications vary by dataset and location. Model outputs are not official disaster
          warnings or confirmation of safety.
        </p>
      </div>

      {mapError && <ApiErrorBanner title="GIS Data Load Error" message={mapError} />}

      <div className="grid gap-5 lg:grid-cols-3">
        {/* Left 2 Columns: Interactive Leaflet Map + Legend + Temporal & Historical Context */}
        <div className="min-w-0 space-y-4 lg:col-span-2">
          <SectionCard
            title="Sri Lanka &amp; Regional Research Map"
            subtitle="OpenStreetMap basemap • Default Sri Lanka extent • Click any coordinate for point-only assessment"
          >
            {loading ? (
              <div className="h-[460px] animate-pulse rounded-xl bg-slate-200 dark:bg-slate-800" />
            ) : (
              <LeafletRiskMap
                nationalBoundaryFeatures={
                  nationalBoundary?.feature_collection?.features || []
                }
                showNationalBoundary={showNationalBoundary}
                districtFeatures={districtsData?.features || []}
                showDistricts={showDistricts}
                selectedDistrictName={selectedDistrictName}
                onSelectDistrict={(name) => void handleSelectDistrict(name)}
                focusBounds={focusBounds}
                studyAreaFeatures={features}
                showStudyArea={showStudyArea}
                showReferencePoints={showReferencePoints}
                riverFeatures={candidateRiverFeatures}
                verifiedRiverFeatures={verifiedRiverFeatures}
                candidateWatershedFeatures={candidateWatershedFeatures}
                showRivers={
                  showRivers &&
                  (candidateRiverFeatures.length > 0 || verifiedRiverFeatures.length > 0)
                }
                showCandidateWatershed={
                  showCandidateWatershed && candidateWatershedFeatures.length > 0
                }
                selectedCoords={selectedCoords}
                onSelectCoords={(lat, lon) => setSelectedCoords({ lat, lon })}
              />
            )}
            <p className="mt-2 text-[11px] text-slate-500 dark:text-slate-400">
              Tiles provided by OpenStreetMap (© OpenStreetMap contributors). Point assessments
              reflect single coordinates only and never expand into area-wide risk polygons.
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
                <span className="inline-block h-0.5 w-5 bg-cyan-500" />
                <span>HydroSHEDS Candidate River (~500m, Unverified)</span>
              </div>
              <div className="flex items-center gap-2">
                <span className="inline-block h-3 w-5 border-2 border-dashed border-violet-500 bg-violet-500/10" />
                <span>HydroBASINS Candidate Watershed (L08, Unverified)</span>
              </div>
              <div className="flex items-center gap-2">
                <span className="inline-block h-3 w-3 rounded border border-emerald-500 bg-emerald-500/20" />
                <span>
                  Verified Government Hydrography (
                  {riverNetwork?.verified_river_available ? "Available" : "None local yet"})
                </span>
              </div>
            </div>
          </SectionCard>

          {/* Temporal Comparison & Session Assessment Log */}
          <SectionCard
            title="Temporal Assessment Log & Comparison"
            subtitle="Tracks how point risk responds to changing coordinates, timestamps, and weather inputs"
          >
            {history.length === 0 ? (
              <EmptyStateCard
                title="No assessments recorded in this session"
                message="Select a coordinate on the map to begin tracking temporal risk changes."
              />
            ) : (
              <div className="space-y-3 text-xs">
                {prevHistoryEntry && assessment && (
                  <div className="rounded-lg border border-slate-200 bg-slate-50 p-2.5 text-[11px] dark:border-slate-800 dark:bg-navy-950/60">
                    <p className="font-semibold text-slate-700 dark:text-slate-200">
                      Comparison vs. Previous Assessment ({fmtTimestamp(prevHistoryEntry.assessmentTimestamp)})
                    </p>
                    <p className="mt-1 text-slate-600 dark:text-slate-400">
                      Previous: ({prevHistoryEntry.latitude.toFixed(4)}, {prevHistoryEntry.longitude.toFixed(4)}) •
                      24h Rain: {fmtNum(prevHistoryEntry.rain24h, "mm")} •
                      Flood: {prevHistoryEntry.floodCategory} ({prevHistoryEntry.floodIndex?.toFixed(3) ?? "N/A"}) •
                      Landslide: {prevHistoryEntry.landslideCategory} ({prevHistoryEntry.landslideIndex?.toFixed(3) ?? "N/A"})
                    </p>
                  </div>
                )}

                <div className="overflow-x-auto">
                  <table className="w-full text-left text-[11px]">
                    <thead>
                      <tr className="border-b border-slate-200 text-slate-500 dark:border-slate-800 dark:text-slate-400">
                        <th className="py-1.5 pr-2">Time</th>
                        <th className="py-1.5 pr-2">Coords</th>
                        <th className="py-1.5 pr-2">Mode</th>
                        <th className="py-1.5 pr-2">24h Rain</th>
                        <th className="py-1.5 pr-2">24h Fcst</th>
                        <th className="py-1.5 pr-2">Flood</th>
                        <th className="py-1.5 pr-2">Landslide</th>
                        <th className="py-1.5">Status</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100 dark:divide-slate-800/70">
                      {history.map((h) => (
                        <tr key={h.id}>
                          <td className="py-1.5 pr-2 whitespace-nowrap">
                            {fmtTimestamp(h.assessmentTimestamp)}
                          </td>
                          <td className="py-1.5 pr-2 font-mono whitespace-nowrap">
                            {h.latitude.toFixed(3)}, {h.longitude.toFixed(3)}
                          </td>
                          <td className="py-1.5 pr-2 whitespace-nowrap">
                            {h.mode === "live_weather" ? "Live NWP" : "Synthetic"}
                          </td>
                          <td className="py-1.5 pr-2 whitespace-nowrap">
                            {fmtNum(h.rain24h, "mm")}
                          </td>
                          <td className="py-1.5 pr-2 whitespace-nowrap">
                            {fmtNum(h.forecast24h, "mm")}
                          </td>
                          <td className="py-1.5 pr-2 whitespace-nowrap">
                            {h.floodCategory}{" "}
                            {h.floodIndex !== null ? `(${h.floodIndex.toFixed(2)})` : ""}
                          </td>
                          <td className="py-1.5 pr-2 whitespace-nowrap">
                            {h.landslideCategory}{" "}
                            {h.landslideIndex !== null ? `(${h.landslideIndex.toFixed(2)})` : ""}
                          </td>
                          <td className="py-1.5 whitespace-nowrap">
                            {h.inputsUnchanged ? "Unchanged" : h.freshness}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </SectionCard>

          {/* Historical Context Card */}
          {assessment?.historical_context && (
            <SectionCard
              title="Historical Disaster Context (Regional Archive)"
              subtitle="Administrative-level records only; never used as point probability"
            >
              <div className="space-y-2 text-xs">
                <p className="text-slate-600 dark:text-slate-300">
                  {assessment.historical_context.summary_note}
                </p>
                {assessment.historical_context.available &&
                  assessment.historical_context.by_district && (
                    <div className="grid gap-2 sm:grid-cols-2">
                      {Object.entries(assessment.historical_context.by_district).map(
                        ([district, counts]) => (
                          <div
                            key={district}
                            className="rounded-lg border border-slate-200 p-2.5 text-[11px] dark:border-slate-800"
                          >
                            <p className="font-semibold text-slate-800 dark:text-slate-200">
                              {district} ({assessment.historical_context.period})
                            </p>
                            <p className="mt-1 text-slate-600 dark:text-slate-400">
                              {Object.entries(counts)
                                .map(([haz, c]) => `${haz}: ${c}`)
                                .join(" • ")}
                            </p>
                          </div>
                        )
                      )}
                    </div>
                  )}
                <ul className="list-disc pl-4 text-[11px] text-slate-500 dark:text-slate-400">
                  {assessment.historical_context.limitations.map((lim) => (
                    <li key={lim}>{lim}</li>
                  ))}
                </ul>
              </div>
            </SectionCard>
          )}
        </div>

        {/* Right Column: Map Layers + Selected Location & Weather-Integrated Assessment */}
        <div className="min-w-0 space-y-4">
          <SectionCard
            title="Map Layers"
            subtitle="Only scientifically supported layers are enabled; area-wide risk polygons are never fabricated"
          >
            <div className="space-y-2.5 text-xs">
              <label className="flex items-center justify-between">
                <span>Base Map (OpenStreetMap)</span>
                <input type="checkbox" checked readOnly className="accent-sky-600" />
              </label>
              <label className="flex items-center justify-between">
                <span>Sri Lanka Boundary (ADM0 — National)</span>
                <input
                  type="checkbox"
                  checked={showNationalBoundary}
                  onChange={(e) => setShowNationalBoundary(e.target.checked)}
                  className="accent-emerald-600"
                />
              </label>
              <label className="flex items-center justify-between">
                <span>Districts (ADM2 — 25 Districts)</span>
                <input
                  type="checkbox"
                  checked={showDistricts}
                  onChange={(e) => setShowDistricts(e.target.checked)}
                  className="accent-amber-600"
                />
              </label>
              <label className="flex items-center justify-between">
                <span>Kalu Ganga AOI (Unverified, Kalu Ganga Only)</span>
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
              <label className="flex items-center justify-between">
                <span>Candidate River Network (HydroSHEDS)</span>
                {riverNetwork?.candidate_river_available ? (
                  <input
                    type="checkbox"
                    checked={showRivers}
                    onChange={(e) => setShowRivers(e.target.checked)}
                    className="accent-sky-600"
                  />
                ) : (
                  <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] text-slate-500 dark:bg-slate-800">
                    Unavailable
                  </span>
                )}
              </label>
              <label className="flex items-center justify-between">
                <span>Candidate Watershed (HydroBASINS L08)</span>
                {watershedStatus?.candidate_watershed_available ? (
                  <input
                    type="checkbox"
                    checked={showCandidateWatershed}
                    onChange={(e) => setShowCandidateWatershed(e.target.checked)}
                    className="accent-sky-600"
                  />
                ) : (
                  <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] text-slate-500 dark:bg-slate-800">
                    Unavailable
                  </span>
                )}
              </label>

              <hr className="border-slate-200 dark:border-slate-800" />

              <div className="flex items-center justify-between text-slate-600 dark:text-slate-300">
                <span>Elevation &amp; Slope (Copernicus GLO-30)</span>
                <span
                  className={`rounded px-1.5 py-0.5 text-[10px] font-medium ${
                    terrainSummary?.dem_available
                      ? "bg-emerald-100 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300"
                      : "bg-slate-100 text-slate-500 dark:bg-slate-800"
                  }`}
                >
                  {terrainSummary?.dem_available ? "Point-Query" : "Unavailable"}
                </span>
              </div>

              <div className="flex items-center justify-between text-slate-500 dark:text-slate-400">
                <span>Flood &amp; Landslide Risk Zones</span>
                <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] dark:bg-slate-800">
                  Point-Only
                </span>
              </div>
              {coverageRegistry && (
                <div className="mt-2 rounded-lg border border-slate-200 bg-slate-50 p-2 text-[10px] text-slate-600 dark:border-slate-800 dark:bg-navy-950/60 dark:text-slate-300">
                  <p className="font-semibold text-slate-700 dark:text-slate-200">
                    Coverage Registry ({coverageRegistry.datasets.length} entries)
                  </p>
                  <p className="mt-0.5">
                    National: ADM0/ADM2 &amp; Live NWP • Regional: DesInventar (2 districts) •
                    Kalu Ganga Only: DEM, HydroSHEDS, CHIRPS, WorldCover
                  </p>
                </div>
              )}
            </div>
          </SectionCard>

          <SectionCard
            title="Selected Location & Point Assessment"
            subtitle="Evaluates a single point using live NWP weather + DEM terrain"
          >
            <div className="space-y-3 text-xs">
              {/* Coordinates & AOI status */}
              <div className="rounded-lg border border-slate-200 p-2.5 dark:border-slate-800">
                <div className="flex items-center justify-between">
                  <p className="text-slate-500 dark:text-slate-400">Coordinates (WGS84)</p>
                  {assessment && (
                    <FreshnessPill status={assessment.weather_summary.freshness_status} />
                  )}
                </div>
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
                    : "Outside Kalu Ganga AOI (Sri Lanka weather supported; local DEM limited to Kalu Ganga)"}
                </p>
              </div>

              {/* Mode Selector */}
              <div className="grid grid-cols-2 gap-1.5 rounded-lg bg-slate-100 p-1 dark:bg-navy-950">
                <button
                  type="button"
                  onClick={() => setMode("live_weather")}
                  className={`rounded-md px-2 py-1.5 text-[11px] font-semibold transition-colors ${
                    mode === "live_weather"
                      ? "bg-white text-sky-700 shadow-sm dark:bg-slate-800 dark:text-sky-300"
                      : "text-slate-600 hover:text-slate-900 dark:text-slate-400"
                  }`}
                >
                  Live Weather
                </button>
                <button
                  type="button"
                  onClick={() => setMode("synthetic_test")}
                  className={`rounded-md px-2 py-1.5 text-[11px] font-semibold transition-colors ${
                    mode === "synthetic_test"
                      ? "bg-white text-violet-700 shadow-sm dark:bg-slate-800 dark:text-violet-300"
                      : "text-slate-600 hover:text-slate-900 dark:text-slate-400"
                  }`}
                >
                  Synthetic Test Mode
                </button>
              </div>

              {mode === "live_weather" ? (
                <button
                  type="button"
                  onClick={() => runAssessment(selectedCoords, "live_weather")}
                  disabled={assessLoading}
                  className="w-full rounded-lg bg-sky-600 px-3 py-2 text-xs font-semibold text-white hover:bg-sky-500 disabled:opacity-50"
                >
                  {assessLoading ? "Fetching Weather & Assessing..." : "Refresh Live Assessment"}
                </button>
              ) : (
                <div className="space-y-2 rounded-lg border border-violet-200 bg-violet-50/40 p-2.5 dark:border-violet-900/60 dark:bg-violet-950/20">
                  <p className="text-[11px] font-medium text-violet-800 dark:text-violet-300">
                    Synthetic Test Inputs (Hypothetical scenario only)
                  </p>
                  <div className="grid grid-cols-2 gap-2">
                    <input
                      type="number"
                      step="any"
                      placeholder="1h rain (mm)"
                      value={synRain1h}
                      onChange={(e) => setSynRain1h(e.target.value)}
                      className="rounded-lg border border-slate-300 bg-white px-2 py-1 text-xs dark:border-slate-700 dark:bg-navy-950"
                    />
                    <input
                      type="number"
                      step="any"
                      placeholder="24h rain (mm)"
                      value={synRain24h}
                      onChange={(e) => setSynRain24h(e.target.value)}
                      className="rounded-lg border border-slate-300 bg-white px-2 py-1 text-xs dark:border-slate-700 dark:bg-navy-950"
                    />
                    <input
                      type="number"
                      step="any"
                      placeholder="72h rain (mm)"
                      value={synRain72h}
                      onChange={(e) => setSynRain72h(e.target.value)}
                      className="rounded-lg border border-slate-300 bg-white px-2 py-1 text-xs dark:border-slate-700 dark:bg-navy-950"
                    />
                    <input
                      type="number"
                      step="any"
                      placeholder="Soil moisture (%)"
                      value={synSoilPct}
                      onChange={(e) => setSynSoilPct(e.target.value)}
                      className="rounded-lg border border-slate-300 bg-white px-2 py-1 text-xs dark:border-slate-700 dark:bg-navy-950"
                    />
                  </div>
                  <button
                    type="button"
                    onClick={() => runAssessment(selectedCoords, "synthetic_test")}
                    disabled={assessLoading}
                    className="w-full rounded-lg bg-violet-600 px-3 py-2 text-xs font-semibold text-white hover:bg-violet-500 disabled:opacity-50"
                  >
                    {assessLoading
                      ? "Running Synthetic Test..."
                      : "Run Synthetic Test Assessment"}
                  </button>
                </div>
              )}

              {assessError && (
                <ApiErrorBanner title="Point Assessment Error" message={assessError} />
              )}

              {!assessment && !assessError && !assessLoading && (
                <EmptyStateCard
                  title="No point assessment run"
                  message="Click the map to retrieve live weather, DEM terrain, and risk indicators."
                />
              )}

              {assessment && (
                <div className="space-y-3">
                  {!assessment.location.within_kalu_ganga_aoi && (
                    <div className="rounded-lg border border-amber-300 bg-amber-50/80 px-2.5 py-2 text-[11px] text-amber-900 dark:border-amber-800/70 dark:bg-amber-950/40 dark:text-amber-200">
                      <strong>Regional Exploratory Assessment (Outside Kalu Ganga Study Area):</strong>{" "}
                      Local Copernicus DEM and HydroSHEDS river layers are unavailable here;
                      scores reflect NWP rainfall-only exploratory indicators, not a validated Kalu Ganga basin assessment.
                    </div>
                  )}

                  {/* Unchanged / Change banner */}
                  <div
                    className={`rounded-lg border px-2.5 py-1.5 text-[11px] ${
                      assessment.inputs_unchanged
                        ? "border-slate-200 bg-slate-50 text-slate-600 dark:border-slate-800 dark:bg-navy-950 dark:text-slate-300"
                        : "border-sky-200 bg-sky-50/70 text-sky-800 dark:border-sky-900 dark:bg-sky-950/40 dark:text-sky-200"
                    }`}
                  >
                    <strong>Status:</strong> {assessment.change_summary}
                    <div className="mt-0.5 text-[10px] opacity-80">
                      Assessed: {fmtTimestamp(assessment.assessment_timestamp)}
                    </div>
                  </div>

                  {/* Weather & Provenance Block */}
                  <div className="space-y-1.5 rounded-lg border border-slate-200 p-2.5 text-[11px] dark:border-slate-800">
                    <p className="font-semibold text-slate-800 dark:text-slate-200">
                      Weather Conditions (NWP Model Estimate)
                    </p>
                    {assessment.weather_summary.error && (
                      <p className="text-rose-600 dark:text-rose-400">
                        {assessment.weather_summary.error}
                      </p>
                    )}
                    <div className="grid grid-cols-2 gap-x-3 gap-y-1 text-slate-600 dark:text-slate-300">
                      <span>1h Rain: {fmtNum(assessment.weather_summary.rain_1h_mm, "mm")}</span>
                      <span>3h Rain: {fmtNum(assessment.weather_summary.rain_3h_mm, "mm")}</span>
                      <span>24h Rain: {fmtNum(assessment.weather_summary.rain_24h_mm, "mm")}</span>
                      <span>72h Rain: {fmtNum(assessment.weather_summary.rain_72h_mm, "mm")}</span>
                      <span>Temp: {fmtNum(assessment.weather_summary.temperature_c, "°C")}</span>
                      <span>Soil (0-3cm): {fmtNum(assessment.weather_summary.soil_moisture_pct, "%")}</span>
                      <span>
                        Next 24h Fcst:{" "}
                        {fmtNum(assessment.weather_summary.forecast_next_24h_rain_mm, "mm")}
                      </span>
                      <span>
                        Peak 1h Fcst:{" "}
                        {fmtNum(assessment.weather_summary.forecast_peak_1h_mm, "mm")}
                      </span>
                    </div>
                    <p className="text-[10px] text-slate-500 dark:text-slate-400">
                      <strong>Source:</strong> {assessment.weather_summary.data_source}
                      <br />
                      <strong>Latest Data Time:</strong>{" "}
                      {fmtTimestamp(assessment.input_data_timestamps.weather_observation_timestamp)}
                      <br />
                      <strong>Retrieved:</strong>{" "}
                      {fmtTimestamp(assessment.input_data_timestamps.weather_retrieval_timestamp)}
                    </p>
                  </div>

                  {/* Terrain & River Context */}
                  <div className="space-y-1 rounded-lg border border-slate-200 p-2.5 text-[11px] text-slate-600 dark:border-slate-800 dark:text-slate-300">
                    <p className="font-semibold text-slate-800 dark:text-slate-200">
                      Terrain &amp; River Context
                    </p>
                    <p>
                      Elevation: {fmtNum(assessment.terrain_context.elevation_m, "m")} • Slope:{" "}
                      {fmtNum(assessment.terrain_context.slope_degrees, "°")}
                    </p>
                    <p>
                      Nearest Candidate River:{" "}
                      {assessment.river_context.river_distance_available
                        ? `${fmtNum(assessment.river_context.nearest_river_distance_m, "m", 0)} (HydroSHEDS ~500m, unverified)`
                        : "Unavailable"}
                    </p>
                    <p className="text-[10px] text-slate-500 dark:text-slate-400">
                      Nearest Ref Station: {assessment.nearest_station_reference.station_name} (
                      {assessment.nearest_station_reference.distance_km} km, DB status:{" "}
                      {assessment.nearest_station_reference.data_freshness})
                    </p>
                  </div>

                  {/* Current vs Forecast Tabs */}
                  {assessment.forecast_assessment && (
                    <div className="grid grid-cols-2 gap-1.5 rounded-lg bg-slate-100 p-1 dark:bg-navy-950">
                      <button
                        type="button"
                        onClick={() => setActiveConditionTab("current")}
                        className={`rounded-md px-2 py-1 text-[11px] font-semibold ${
                          activeConditionTab === "current"
                            ? "bg-white text-slate-900 shadow-sm dark:bg-slate-800 dark:text-white"
                            : "text-slate-600 dark:text-slate-400"
                        }`}
                      >
                        Current Conditions
                      </button>
                      <button
                        type="button"
                        onClick={() => setActiveConditionTab("forecast")}
                        className={`rounded-md px-2 py-1 text-[11px] font-semibold ${
                          activeConditionTab === "forecast"
                            ? "bg-white text-amber-700 shadow-sm dark:bg-slate-800 dark:text-amber-300"
                            : "text-slate-600 dark:text-slate-400"
                        }`}
                      >
                        Next 24h Forecast
                      </button>
                    </div>
                  )}

                  {activeConditionTab === "forecast" && assessment.forecast_assessment ? (
                    <AssessmentPairCards pair={assessment.forecast_assessment} isForecast={true} />
                  ) : (
                    <AssessmentPairCards pair={assessment.current_assessment} isForecast={false} />
                  )}

                  <p className="text-[10px] text-slate-500 dark:text-slate-400">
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
