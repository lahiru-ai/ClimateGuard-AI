"use client";

import React, { useState } from "react";
import { Droplets, Mountain } from "lucide-react";
import { climateGuardApi, ApiClientError } from "@/lib/api-client";
import type {
  FloodAssessmentResponse,
  LandslideAssessmentResponse,
  RainfallProvenance,
} from "@/lib/types";
import {
  ApiErrorBanner,
  InfoToggletip,
  PageIntroBanner,
  SectionCard,
} from "./StatusPrimitives";
import { AssessmentResultPanel } from "./AssessmentResultPanel";
import { useExperience } from "./ExperienceContext";

const LOCATION_PRESETS = [
  { label: "Ratnapura (Kalu Ganga Upper)", stationId: "KG-RAT", lat: "6.6828", lon: "80.4034" },
  { label: "Kalutara (Kalu Ganga Lower)", stationId: "KG-KAL", lat: "6.5854", lon: "79.9607" },
  { label: "Colombo (Western Coast)", stationId: "COL-01", lat: "6.9271", lon: "79.8612" },
  { label: "Kandy (Central Highlands)", stationId: "KAN-01", lat: "7.2906", lon: "80.6337" },
];

export function AssessmentFormPage({ mode }: { mode: "flood" | "landslide" }) {
  const { viewMode } = useExperience();
  const [stationId, setStationId] = useState("KG-RAT");
  const [latitude, setLatitude] = useState("6.6828");
  const [longitude, setLongitude] = useState("80.4034");
  const [observationTime, setObservationTime] = useState(() =>
    new Date().toISOString()
  );
  const [rain1h, setRain1h] = useState("");
  const [rain3h, setRain3h] = useState("");
  const [rain24h, setRain24h] = useState("");
  const [rain72h, setRain72h] = useState("");
  const [soilMoisture, setSoilMoisture] = useState("");
  const [provenance, setProvenance] =
    useState<RainfallProvenance>("model_estimated");

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<
    FloodAssessmentResponse | LandslideAssessmentResponse | null
  >(null);

  const loadSyntheticFixture = () => {
    setStationId("KG-RAT");
    setLatitude("6.6828");
    setLongitude("80.4034");
    setObservationTime(new Date().toISOString());
    setRain1h("18.5");
    setRain3h("42.0");
    setRain24h("115.0");
    setRain72h("175.0");
    if (mode === "landslide") setSoilMoisture("84");
    setProvenance("synthetic_test_data");
    setError(null);
  };

  const toNumOrNull = (val: string): number | null => {
    const t = val.trim();
    if (!t) return null;
    const n = Number(t);
    return Number.isFinite(n) ? n : null;
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    setResult(null);

    const basePayload = {
      station_id: stationId.trim(),
      latitude: Number(latitude),
      longitude: Number(longitude),
      observation_time: observationTime.trim(),
      rain_1h: toNumOrNull(rain1h),
      rain_3h: toNumOrNull(rain3h),
      rain_24h: toNumOrNull(rain24h),
      rain_72h: toNumOrNull(rain72h),
      rainfall_unit: "mm",
      provenance_label: provenance,
      district: "Ratnapura",
    };

    try {
      if (mode === "flood") {
        const res = await climateGuardApi.assessFlood(basePayload);
        setResult(res);
      } else {
        const res = await climateGuardApi.assessLandslide({
          ...basePayload,
          soil_moisture_pct: toNumOrNull(soilMoisture),
        });
        setResult(res);
      }
    } catch (err: unknown) {
      setError(
        err instanceof ApiClientError
          ? err.message
          : "Assessment request failed."
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-5">
      <PageIntroBanner
        icon={
          mode === "flood" ? (
            <Droplets className="h-3.5 w-3.5" aria-hidden="true" />
          ) : (
            <Mountain className="h-3.5 w-3.5" aria-hidden="true" />
          )
        }
        eyebrow={mode === "flood" ? "HYDROLOGICAL HAZARD" : "SLOPE STABILITY HAZARD"}
        title={
          mode === "flood"
            ? "Explainable Flood Risk Assessment"
            : "Explainable Landslide Risk Assessment"
        }
        description={
          mode === "flood"
            ? "Evaluate multi-window rainfall accumulation and terrain indicators with explicit evidence quality and uncertainty reporting."
            : "Evaluate antecedent rainfall, soil moisture, and slope conditions against NBRO reference criteria with transparent uncertainty."
        }
      />
      <SectionCard
        title={
          mode === "flood"
            ? "Flood Risk Assessment Input"
            : "Landslide Risk Assessment Input"
        }
        subtitle="Submits validated inputs directly to the FastAPI assessment engine"
        rightSlot={
          <button
            type="button"
            onClick={loadSyntheticFixture}
            className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
          >
            Load Synthetic Test Fixture
          </button>
        }
      >
        <form onSubmit={handleSubmit} className="space-y-4">
          {/* Quick Location Preset for Ordinary Users */}
          <div className="flex flex-wrap items-center gap-2 rounded-xl border border-slate-200/80 bg-softbg/80 p-3 text-xs dark:border-borderblue dark:bg-navy-900/70">
            <span className="font-semibold text-slate-700 dark:text-ink-primary">
              Quick Location:
            </span>
            {LOCATION_PRESETS.map((preset) => {
              const active = stationId === preset.stationId;
              return (
                <button
                  key={preset.stationId}
                  type="button"
                  onClick={() => {
                    setStationId(preset.stationId);
                    setLatitude(preset.lat);
                    setLongitude(preset.lon);
                  }}
                  className={`rounded-full border px-3 py-1 text-[11px] font-semibold transition-colors ${
                    active
                      ? "border-ocean-500 bg-ocean-500 text-white"
                      : "border-slate-300 bg-white text-slate-700 hover:border-ocean-400 dark:border-borderblue dark:bg-navy-800 dark:text-ink-secondary dark:hover:text-white"
                  }`}
                >
                  {preset.label}
                </button>
              );
            })}
          </div>

          {viewMode === "simple" ? (
            <details className="rounded-xl border border-slate-200/80 bg-softbg/50 p-3 text-xs dark:border-borderblue dark:bg-navy-900/50">
              <summary className="cursor-pointer font-semibold text-slate-700 dark:text-ink-primary">
                Location Coordinates &amp; Technical Settings (Station: {stationId})
              </summary>
              <div className="mt-3 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                <label className="text-xs">
                  <span className="font-medium text-slate-700 dark:text-slate-300">
                    Station ID
                  </span>
                  <input
                    type="text"
                    value={stationId}
                    onChange={(e) => setStationId(e.target.value)}
                    required
                    className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs dark:border-slate-700 dark:bg-navy-950"
                  />
                </label>
                <label className="text-xs">
                  <span className="font-medium text-slate-700 dark:text-slate-300">
                    Latitude (WGS84)
                  </span>
                  <input
                    type="number"
                    step="any"
                    value={latitude}
                    onChange={(e) => setLatitude(e.target.value)}
                    required
                    className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs dark:border-slate-700 dark:bg-navy-950"
                  />
                </label>
                <label className="text-xs">
                  <span className="font-medium text-slate-700 dark:text-slate-300">
                    Longitude (WGS84)
                  </span>
                  <input
                    type="number"
                    step="any"
                    value={longitude}
                    onChange={(e) => setLongitude(e.target.value)}
                    required
                    className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs dark:border-slate-700 dark:bg-navy-950"
                  />
                </label>
                <label className="text-xs">
                  <span className="font-medium text-slate-700 dark:text-slate-300">
                    Observation Time (ISO-8601)
                  </span>
                  <input
                    type="text"
                    value={observationTime}
                    onChange={(e) => setObservationTime(e.target.value)}
                    required
                    className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs dark:border-slate-700 dark:bg-navy-950"
                  />
                </label>
                <label className="text-xs">
                  <span className="font-medium text-slate-700 dark:text-slate-300">
                    Data Source Type
                  </span>
                  <select
                    value={provenance}
                    onChange={(e) =>
                      setProvenance(e.target.value as RainfallProvenance)
                    }
                    className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs dark:border-slate-700 dark:bg-navy-950"
                  >
                    <option value="model_estimated">Model estimated</option>
                    <option value="satellite_estimated">Satellite estimated</option>
                    <option value="observed">Observed</option>
                    <option value="synthetic_test_data">Synthetic test data</option>
                  </select>
                </label>
              </div>
            </details>
          ) : null}

          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {viewMode !== "simple" && (
            <>
          <label className="text-xs">
            <span className="flex items-center gap-1 font-medium text-slate-700 dark:text-slate-300">
              <span>Station ID</span>
              <InfoToggletip
                label="Station ID"
                content="Reference station code for the selected area (for example, KG-RAT for Ratnapura)."
              />
            </span>
            <input
              type="text"
              value={stationId}
              onChange={(e) => setStationId(e.target.value)}
              required
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs dark:border-slate-700 dark:bg-navy-950"
            />
          </label>

          <label className="text-xs">
            <span className="font-medium text-slate-700 dark:text-slate-300">
              Latitude (WGS84)
            </span>
            <input
              type="number"
              step="any"
              value={latitude}
              onChange={(e) => setLatitude(e.target.value)}
              required
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs dark:border-slate-700 dark:bg-navy-950"
            />
          </label>

          <label className="text-xs">
            <span className="font-medium text-slate-700 dark:text-slate-300">
              Longitude (WGS84)
            </span>
            <input
              type="number"
              step="any"
              value={longitude}
              onChange={(e) => setLongitude(e.target.value)}
              required
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs dark:border-slate-700 dark:bg-navy-950"
            />
          </label>

          <label className="text-xs">
            <span className="font-medium text-slate-700 dark:text-slate-300">
              Observation Time (ISO-8601)
            </span>
            <input
              type="text"
              value={observationTime}
              onChange={(e) => setObservationTime(e.target.value)}
              required
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs dark:border-slate-700 dark:bg-navy-950"
            />
          </label>

          <label className="text-xs">
            <span className="font-medium text-slate-700 dark:text-slate-300">
              Provenance Label
            </span>
            <select
              value={provenance}
              onChange={(e) =>
                setProvenance(e.target.value as RainfallProvenance)
              }
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs dark:border-slate-700 dark:bg-navy-950"
            >
              <option value="model_estimated">model_estimated</option>
              <option value="satellite_estimated">satellite_estimated</option>
              <option value="observed">observed</option>
              <option value="synthetic_test_data">synthetic_test_data</option>
            </select>
          </label>
            </>
          )}

          <label className="text-xs">
            <span className="font-medium text-slate-700 dark:text-slate-300">
              1h Rainfall (mm)
            </span>
            <input
              type="number"
              step="any"
              placeholder="Optional"
              value={rain1h}
              onChange={(e) => setRain1h(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs dark:border-slate-700 dark:bg-navy-950"
            />
          </label>

          <label className="text-xs">
            <span className="font-medium text-slate-700 dark:text-slate-300">
              3h Rainfall (mm)
            </span>
            <input
              type="number"
              step="any"
              placeholder="Optional"
              value={rain3h}
              onChange={(e) => setRain3h(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs dark:border-slate-700 dark:bg-navy-950"
            />
          </label>

          <label className="text-xs">
            <span className="font-medium text-slate-700 dark:text-slate-300">
              24h Rainfall (mm)
            </span>
            <input
              type="number"
              step="any"
              placeholder="Optional"
              value={rain24h}
              onChange={(e) => setRain24h(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs dark:border-slate-700 dark:bg-navy-950"
            />
          </label>

          <label className="text-xs">
            <span className="font-medium text-slate-700 dark:text-slate-300">
              72h Rainfall (mm)
            </span>
            <input
              type="number"
              step="any"
              placeholder="Optional"
              value={rain72h}
              onChange={(e) => setRain72h(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs dark:border-slate-700 dark:bg-navy-950"
            />
          </label>

          {mode === "landslide" && (
            <label className="text-xs">
              <span className="font-medium text-slate-700 dark:text-slate-300">
                Soil Moisture (%)
              </span>
              <input
                type="number"
                step="any"
                placeholder="Optional (0-100)"
                value={soilMoisture}
                onChange={(e) => setSoilMoisture(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs dark:border-slate-700 dark:bg-navy-950"
              />
            </label>
          )}

          <div className="flex items-end sm:col-span-2 lg:col-span-3">
            <button
              type="submit"
              disabled={loading}
              className="min-h-[40px] rounded-xl bg-ocean-500 px-5 py-2 text-xs font-semibold text-white transition-colors hover:bg-skytech-500 disabled:opacity-50"
            >
              {loading ? "Running Assessment..." : `Run ${mode === "flood" ? "Flood" : "Landslide"} Assessment`}
            </button>
          </div>
          </div>
        </form>
      </SectionCard>

      {error && <ApiErrorBanner title="Assessment Request Failed" message={error} />}

      {result && (
        <AssessmentResultPanel
          result={result}
          hazardTitle={
            mode === "flood" ? "Flood Risk Engine" : "Landslide Risk Engine"
          }
        />
      )}
    </div>
  );
}
