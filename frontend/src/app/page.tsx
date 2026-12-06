"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { climateGuardApi, ApiClientError } from "@/lib/api-client";
import type {
  DataAvailabilityResponse,
  HealthResponse,
  ProjectInfoResponse,
} from "@/lib/types";
import {
  ApiErrorBanner,
  EmptyStateCard,
  EvidenceBadge,
  RiskBadge,
  SectionCard,
} from "@/components/StatusPrimitives";
import { WeatherMonitoringSection } from "@/components/WeatherMonitoringSection";

export default function OverviewPage() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [info, setInfo] = useState<ProjectInfoResponse | null>(null);
  const [availability, setAvailability] =
    useState<DataAvailabilityResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);

    Promise.all([
      climateGuardApi.getHealth(),
      climateGuardApi.getInfo(),
      climateGuardApi.getDataAvailability(),
    ])
      .then(([h, i, a]) => {
        if (!active) return;
        setHealth(h);
        setInfo(i);
        setAvailability(a);
      })
      .catch((err: unknown) => {
        if (!active) return;
        const msg =
          err instanceof ApiClientError
            ? err.message
            : "Unable to reach ClimateGuard AI backend.";
        setError(msg);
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
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {[1, 2, 3, 4, 5, 6].map((n) => (
          <div
            key={n}
            className="h-36 animate-pulse rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-navy-900"
          />
        ))}
      </div>
    );
  }

  return (
    <div className="space-y-5">
      {error && <ApiErrorBanner message={error} />}

      {/* Top Overview Grid */}
      <div className="grid gap-4 md:grid-cols-2">
        <SectionCard
          title="Flood Risk Overview"
          subtitle="Prototype assessment status (not an official flood warning)"
          rightSlot={<RiskBadge category="Insufficient Data" />}
        >
          <EmptyStateCard
            title="No live flood assessment executed"
            message="Submit observed or test rainfall inputs on the Flood Assessment page to evaluate the 4 flood indicators."
          />
          <div className="mt-3 flex justify-end">
            <Link
              href="/flood-assessment"
              className="text-xs font-medium text-sky-600 hover:underline dark:text-sky-400"
            >
              Open Flood Assessment →
            </Link>
          </div>
        </SectionCard>

        <SectionCard
          title="Landslide Risk Overview"
          subtitle="Prototype assessment status (not an official NBRO warning)"
          rightSlot={<RiskBadge category="Insufficient Data" />}
        >
          <EmptyStateCard
            title="No live landslide assessment executed"
            message="Submit observed or test rainfall inputs on the Landslide Assessment page to evaluate the 6 landslide indicators and NBRO reference criteria."
          />
          <div className="mt-3 flex justify-end">
            <Link
              href="/landslide-assessment"
              className="text-xs font-medium text-sky-600 hover:underline dark:text-sky-400"
            >
              Open Landslide Assessment →
            </Link>
          </div>
        </SectionCard>
      </div>

      {/* Metadata & Evidence Row */}
      <div className="grid gap-4 md:grid-cols-3">
        <SectionCard
          title="Latest Assessment Timestamp"
          subtitle="Backend clock & assessment epoch"
        >
          <p className="font-mono text-xs text-slate-800 dark:text-slate-200">
            {health ? health.timestamp : "Unavailable (API offline)"}
          </p>
          <p className="mt-2 text-[11px] text-slate-500 dark:text-slate-400">
            {health ? health.note : "Connect the FastAPI backend to view live status."}
          </p>
        </SectionCard>

        <SectionCard
          title="Evidence Quality"
          subtitle="Distinct from flood or landslide probability"
          rightSlot={<EvidenceBadge quality="Insufficient" />}
        >
          <p className="text-xs text-slate-600 dark:text-slate-300">
            Real Copernicus DEM rasters, verified HydroSHEDS river networks, and
            historical disaster archives are not yet ingested locally.
          </p>
        </SectionCard>

        <SectionCard
          title="Historical Rainfall Archives"
          subtitle="CHIRPS / GPM IMERG / ERA5 baseline status"
        >
          <EmptyStateCard
            title="Historical dataset not yet connected"
            message="No local historical rainfall archives (CHIRPS, GPM IMERG, or ERA5) exist in data/historical/. See Weather Monitoring below for live Open-Meteo NWP estimates."
          />
        </SectionCard>
      </div>

      {/* Automated Open-Meteo Weather Monitoring */}
      <WeatherMonitoringSection />

      {/* Data Availability & Official Warning Separation */}
      <div className="grid gap-4 lg:grid-cols-2">
        <SectionCard
          title="Data Availability Summary"
          subtitle="Honest local inventory from GET /api/v1/data/availability"
        >
          {availability ? (
            <div className="space-y-3 text-xs">
              <div className="flex items-center justify-between rounded-lg border border-slate-200 p-2.5 dark:border-slate-800">
                <span className="text-slate-600 dark:text-slate-300">
                  Locally Available Datasets
                </span>
                <span className="font-mono font-semibold text-emerald-600 dark:text-emerald-400">
                  {availability.locally_available_datasets.length}
                </span>
              </div>
              <div className="flex items-center justify-between rounded-lg border border-slate-200 p-2.5 dark:border-slate-800">
                <span className="text-slate-600 dark:text-slate-300">
                  Missing Local Datasets
                </span>
                <span className="font-mono font-semibold text-amber-600 dark:text-amber-400">
                  {availability.missing_datasets.length}
                </span>
              </div>
              <div className="flex items-center justify-between rounded-lg border border-slate-200 p-2.5 dark:border-slate-800">
                <span className="text-slate-600 dark:text-slate-300">
                  Verified Watershed Boundary
                </span>
                <span className="font-mono font-semibold text-slate-800 dark:text-slate-200">
                  {availability.geographic_coverage.is_verified_watershed
                    ? "Yes"
                    : "No (Approximate AOI)"}
                </span>
              </div>
              <Link
                href="/data-sources"
                className="inline-block text-xs font-medium text-sky-600 hover:underline dark:text-sky-400"
              >
                Inspect full dataset register →
              </Link>
            </div>
          ) : (
            <EmptyStateCard
              title="Data inventory unavailable"
              message="Backend API must be online to inspect local dataset availability."
            />
          )}
        </SectionCard>

        <SectionCard
          title="Official Warning Information"
          subtitle="Separated from ClimateGuard AI prototype outputs"
        >
          <div className="space-y-2.5 text-xs text-slate-600 dark:text-slate-300">
            <p>
              This platform <strong>never</strong> issues official public flood
              or landslide warnings. For authoritative advisories and evacuation
              orders in Sri Lanka, consult:
            </p>
            <ul className="list-disc space-y-1 pl-4 text-slate-500 dark:text-slate-400">
              <li>Disaster Management Centre (DMC) — dmc.gov.lk</li>
              <li>National Building Research Organisation (NBRO) — nbro.gov.lk</li>
              <li>Department of Meteorology — meteo.gov.lk</li>
              <li>Department of Irrigation (Hydrology) — irrigation.gov.lk</li>
            </ul>
            <Link
              href="/warning-centre"
              className="inline-block pt-1 text-xs font-medium text-sky-600 hover:underline dark:text-sky-400"
            >
              Open Official Warning Centre →
            </Link>
          </div>
        </SectionCard>
      </div>

      {/* Prototype Limitations */}
      <SectionCard
        title="Prototype Limitations & Governance"
        subtitle={info?.prototype_status || "research_and_demonstration_prototype_unvalidated"}
      >
        <p className="text-xs text-slate-600 dark:text-slate-300">
          {info?.official_warning_disclaimer ||
            "ClimateGuard AI is an unvalidated research prototype. Composite indices use provisional uncalibrated weights and do not represent calibrated flood or landslide probabilities."}
        </p>
      </SectionCard>
    </div>
  );
}
