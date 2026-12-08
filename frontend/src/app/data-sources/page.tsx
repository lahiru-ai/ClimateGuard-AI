"use client";

import React, { useEffect, useState } from "react";
import { Database } from "lucide-react";
import { climateGuardApi, ApiClientError } from "@/lib/api-client";
import type {
  DataAvailabilityResponse,
  RiverNetworkResponse,
  TerrainSummaryResponse,
} from "@/lib/types";
import {
  ApiErrorBanner,
  EmptyStateCard,
  PageIntroBanner,
  SectionCard,
  SkeletonCard,
} from "@/components/StatusPrimitives";

export default function DataSourcesPage() {
  const [data, setData] = useState<DataAvailabilityResponse | null>(null);
  const [terrain, setTerrain] = useState<TerrainSummaryResponse | null>(null);
  const [rivers, setRivers] = useState<RiverNetworkResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    Promise.all([
      climateGuardApi.getDataAvailability(),
      climateGuardApi.getTerrainSummary().catch(() => null),
      climateGuardApi.getRiverNetwork().catch(() => null),
    ])
      .then(([res, ter, riv]) => {
        if (active) {
          setData(res);
          setTerrain(ter);
          setRivers(riv);
        }
      })
      .catch((err: unknown) => {
        if (active) {
          setError(
            err instanceof ApiClientError
              ? err.message
              : "Failed to load data availability."
          );
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  if (loading) {
    return (
      <div className="space-y-5">
        <SkeletonCard lines={3} />
        <SkeletonCard lines={4} />
      </div>
    );
  }

  return (
    <div className="space-y-5">
      <PageIntroBanner
        icon={<Database className="h-3.5 w-3.5" aria-hidden="true" />}
        eyebrow="TRANSPARENCY & PROVENANCE"
        title="Data Sources & Availability Registry"
        description="Inspect every locally ingested GIS layer, DEM terrain derivative, and upstream weather feed. Missing datasets are reported explicitly — never fabricated."
      />
      {error && <ApiErrorBanner message={error} />}

      {!data && !error && (
        <EmptyStateCard
          title="No dataset inventory returned"
          message="The backend returned an empty response."
        />
      )}

      {data && (
        <>
          {terrain && (
            <SectionCard
              title="DEM-Derived Terrain Intelligence Status"
              subtitle="Copernicus DEM GLO-30 / SRTM terrain derivatives (elevation, slope, aspect, flow accumulation, TWI)"
              rightSlot={
                <span className="rounded border border-slate-300 px-2 py-0.5 font-mono text-[10px] text-slate-700 dark:border-slate-700 dark:text-slate-300">
                  {terrain.terrain_data_quality}
                </span>
              }
            >
              <div className="space-y-3 text-xs">
                <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-4">
                  <div className="rounded-lg border border-slate-200 p-2.5 dark:border-slate-800">
                    <span className="block text-[11px] text-slate-500">DEM Source</span>
                    <span className="font-medium text-slate-800 dark:text-slate-200">
                      {terrain.dem_source || "Unavailable"}
                    </span>
                  </div>
                  <div className="rounded-lg border border-slate-200 p-2.5 dark:border-slate-800">
                    <span className="block text-[11px] text-slate-500">Resolution & CRS</span>
                    <span className="font-mono text-slate-800 dark:text-slate-200">
                      {terrain.resolution || "Unavailable"}
                      {terrain.crs ? ` (${terrain.crs})` : ""}
                    </span>
                  </div>
                  <div className="rounded-lg border border-slate-200 p-2.5 dark:border-slate-800">
                    <span className="block text-[11px] text-slate-500">Flow Acc / TWI</span>
                    <span className="font-mono text-slate-800 dark:text-slate-200">
                      {terrain.flow_accumulation_available ? "DEM-derived" : "Unavailable"} /{" "}
                      {terrain.twi_available ? "DEM-derived" : "Unavailable"}
                    </span>
                    <span className="mt-0.5 block break-all font-mono text-[10px] text-slate-500">
                      {terrain.hydrological_derivatives_status || "UNVALIDATED"}
                    </span>
                  </div>
                  <div className="rounded-lg border border-slate-200 p-2.5 dark:border-slate-800">
                    <span className="block text-[11px] text-slate-500">Processed At</span>
                    <span className="break-all font-mono text-slate-800 dark:text-slate-200">
                      {terrain.processing_timestamp}
                    </span>
                  </div>
                </div>

                {!terrain.dem_available && terrain.missing_reasons.length > 0 && (
                  <EmptyStateCard
                    title="DEM-derived terrain features unavailable"
                    message={terrain.missing_reasons.join(" ")}
                  />
                )}

                {terrain.dem_available && (
                  <div className="overflow-x-auto">
                    <table className="w-full border-collapse text-left text-xs">
                      <thead>
                        <tr className="border-b border-slate-200 text-[11px] text-slate-500 dark:border-slate-800">
                          <th className="py-1.5 pr-3 font-medium">Station</th>
                          <th className="py-1.5 pr-3 font-medium">Elevation (m)</th>
                          <th className="py-1.5 pr-3 font-medium">Slope (°)</th>
                          <th className="py-1.5 pr-3 font-medium">Aspect (°)</th>
                          <th className="py-1.5 pr-3 font-medium">TWI</th>
                          <th className="py-1.5 font-medium">Quality</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100 dark:divide-slate-800/70">
                        {terrain.stations.map((st) => (
                          <tr key={st.station_id}>
                            <td className="py-1.5 pr-3 font-mono">{st.station_id}</td>
                            <td className="py-1.5 pr-3 font-mono">
                              {st.elevation_m !== null ? st.elevation_m : "Unavailable"}
                            </td>
                            <td className="py-1.5 pr-3 font-mono">
                              {st.slope_degrees !== null ? st.slope_degrees : "Unavailable"}
                            </td>
                            <td className="py-1.5 pr-3 font-mono">
                              {st.aspect_degrees !== null ? st.aspect_degrees : "Unavailable"}
                            </td>
                            <td className="py-1.5 pr-3 font-mono">
                              {st.twi !== null ? st.twi : "Unavailable"}
                            </td>
                            <td className="py-1.5 font-mono text-[11px]">{st.terrain_data_quality}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            </SectionCard>
          )}

          {rivers && (
            <SectionCard
              title="River Network & Watershed Boundary Status"
              subtitle="Authoritative hydrography & EPSG:32644 proximity status"
              rightSlot={
                <span className="rounded border border-slate-300 px-2 py-0.5 font-mono text-[10px] text-slate-700 dark:border-slate-700 dark:text-slate-300">
                  {rivers.processing_status}
                </span>
              }
            >
              <div className="space-y-2.5 text-xs">
                <div className="grid gap-2.5 sm:grid-cols-3">
                  <div className="rounded-lg border border-slate-200 p-2.5 dark:border-slate-800">
                    <span className="block text-[11px] text-slate-500">River Network</span>
                    <span className="font-mono text-slate-800 dark:text-slate-200">
                      {rivers.river_network_available ? rivers.river_data_source : "Unavailable"}
                    </span>
                    <span className="mt-0.5 block font-mono text-[10px] text-slate-500">
                      Provenance: {rivers.river_provenance} | Res:{" "}
                      {rivers.source_resolution || "N/A"} | Verified:{" "}
                      {rivers.is_verified_river_geometry ? "Yes" : "No"}
                    </span>
                  </div>
                  <div className="rounded-lg border border-slate-200 p-2.5 dark:border-slate-800">
                    <span className="block text-[11px] text-slate-500">Watershed Boundary</span>
                    <span className="font-mono text-slate-800 dark:text-slate-200">
                      {rivers.watershed_boundary_verified
                        ? "Verified Watershed"
                        : "Unverified Approximate AOI"}
                    </span>
                  </div>
                  <div className="rounded-lg border border-slate-200 p-2.5 dark:border-slate-800">
                    <span className="block text-[11px] text-slate-500">Projected CRS</span>
                    <span className="font-mono text-slate-800 dark:text-slate-200">
                      {rivers.projected_crs}
                    </span>
                  </div>
                </div>
                {!rivers.river_network_available && rivers.missing_reasons.length > 0 && (
                  <EmptyStateCard
                    title="Authoritative river network unavailable"
                    message={rivers.missing_reasons.join(" ")}
                  />
                )}
              </div>
            </SectionCard>
          )}

          <SectionCard
            title="Missing Local Datasets"
            subtitle="Datasets documented in research reports but not yet downloaded locally"
          >
            <div className="space-y-2 text-xs">
              {data.missing_datasets.map((m) => (
                <div
                  key={m.name}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-amber-200 bg-amber-50/50 p-3 dark:border-amber-900/50 dark:bg-amber-950/20"
                >
                  <div>
                    <p className="font-semibold text-slate-900 dark:text-slate-100">
                      {m.name}
                    </p>
                    <p className="mt-0.5 text-slate-600 dark:text-slate-400">
                      {m.reason}
                    </p>
                  </div>
                  <span className="rounded border border-amber-300 px-2 py-0.5 font-mono text-[10px] text-amber-800 dark:border-amber-800 dark:text-amber-300">
                    {m.status}
                  </span>
                </div>
              ))}
            </div>
          </SectionCard>

          <SectionCard
            title="Registered Data Catalog Sources"
            subtitle="Documented provenance, tier classification, and licensing"
          >
            <div className="grid gap-3 md:grid-cols-2">
              {data.registered_catalog_sources.map((src) => (
                <div
                  key={src.id}
                  className="rounded-lg border border-slate-200 p-3 text-xs dark:border-slate-800"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold text-slate-900 dark:text-slate-100">
                      {src.name}
                    </span>
                    <span className="rounded bg-slate-100 px-2 py-0.5 font-mono text-[10px] dark:bg-slate-800">
                      {src.tier}
                    </span>
                  </div>
                  <p className="mt-1 text-slate-600 dark:text-slate-400">
                    {src.source_organization} • {src.license_type}
                  </p>
                  <p className="mt-1 text-[11px] text-slate-500 dark:text-slate-400">
                    Resolution: {src.spatial_resolution} ({src.temporal_resolution})
                  </p>
                </div>
              ))}
            </div>
          </SectionCard>
        </>
      )}
    </div>
  );
}
