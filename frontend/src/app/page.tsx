"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  ArrowRight,
  BellRing,
  Bot,
  Clock,
  CloudRain,
  Compass,
  Database,
  Droplets,
  Map,
  Mountain,
  Route,
  ShieldCheck,
} from "lucide-react";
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
import {
  AnimatedNumber,
  AnimatedWeatherIcon,
  InfoTooltip,
  SafeEnvironmentalImage,
} from "@/components/WeatherAnimations";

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
      <div className="space-y-5">
        <div className="h-52 animate-pulse rounded-2xl bg-forest-900/20 dark:bg-navy-800" />
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {[1, 2, 3, 4, 5, 6].map((n) => (
            <div
              key={n}
              className="h-36 animate-pulse rounded-2xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-navy-900"
            />
          ))}
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {error && <ApiErrorBanner message={error} />}

      {/* Hero Welcome Banner */}
      <section className="cg-animate-enter relative overflow-hidden rounded-2xl border border-forest-800/30 bg-forest-900 text-white shadow-card">
        <SafeEnvironmentalImage
          src="/images/hero-basin.svg"
          alt="Kalu Ganga river basin and forested highlands"
          decorative
          className="absolute inset-0 h-full w-full object-cover opacity-85"
        />
        <div className="absolute inset-0 bg-gradient-to-r from-forest-950/90 via-forest-900/75 to-transparent" />

        <div className="relative z-10 flex flex-col justify-between gap-6 p-6 sm:p-8 lg:flex-row lg:items-center">
          <div className="max-w-2xl space-y-3">
            <div className="inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/10 px-3 py-1 text-[11px] font-semibold tracking-wide text-skytech-400 backdrop-blur-sm">
              <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
              <span>SRI LANKA • KALU GANGA CLIMATE INTELLIGENCE</span>
            </div>
            <h2 className="text-2xl font-bold tracking-tight text-white sm:text-3xl">
              Explainable Flood, Landslide &amp; Weather Intelligence
            </h2>
            <p className="text-xs leading-relaxed text-slate-200 sm:text-sm">
              Monitor live Open-Meteo numerical weather estimates across Sri Lanka,
              inspect terrain-aware hazard indicators, and plan weather-safe routes
              with transparent uncertainty reporting.
            </p>
            <div className="flex flex-wrap items-center gap-2.5 pt-2">
              <Link
                href="/weather-explorer"
                className="inline-flex min-h-[40px] items-center gap-2 rounded-xl bg-climate-500 px-4 py-2 text-xs font-semibold text-white shadow-sm transition-all hover:bg-climate-400"
              >
                <Compass className="h-4 w-4" aria-hidden="true" />
                <span>Explore Live Weather</span>
              </Link>
              <Link
                href="/risk-map"
                className="inline-flex min-h-[40px] items-center gap-2 rounded-xl border border-white/25 bg-white/10 px-4 py-2 text-xs font-semibold text-white backdrop-blur-sm transition-all hover:bg-white/20"
              >
                <Map className="h-4 w-4" aria-hidden="true" />
                <span>Interactive Risk Map</span>
              </Link>
              <Link
                href="/journey-weather"
                className="inline-flex min-h-[40px] items-center gap-2 rounded-xl border border-white/20 bg-forest-950/50 px-3.5 py-2 text-xs font-medium text-slate-100 backdrop-blur-sm transition-all hover:bg-forest-950/80"
              >
                <Route className="h-4 w-4 text-skytech-400" aria-hidden="true" />
                <span>Journey Weather</span>
              </Link>
              <Link
                href="/assistant"
                className="inline-flex min-h-[40px] items-center gap-2 rounded-xl border border-white/20 bg-forest-950/50 px-3.5 py-2 text-xs font-medium text-slate-100 backdrop-blur-sm transition-all hover:bg-forest-950/80"
              >
                <Bot className="h-4 w-4 text-climate-400" aria-hidden="true" />
                <span>AI Assistant</span>
              </Link>
            </div>
          </div>

          <div className="flex shrink-0 items-center gap-4 rounded-2xl border border-white/15 bg-forest-950/60 p-4 backdrop-blur-md">
            <AnimatedWeatherIcon condition="rain" className="h-12 w-12" />
            <div className="text-xs">
              <p className="font-semibold text-white">Kalu Ganga Basin</p>
              <p className="text-slate-300">9 Reference Locations</p>
              <p className="mt-1 font-mono text-[11px] text-skytech-400">
                {health?.operational ? "Telemetry Active" : "Backend Offline"}
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* Top Overview Grid: Flood & Landslide Quick-Launch */}
      <div className="grid gap-4 md:grid-cols-2">
        <SectionCard
          title="Flood Risk Overview"
          subtitle="Prototype assessment status (not an official flood warning)"
          rightSlot={<RiskBadge category="Insufficient Data" />}
        >
          <div className="flex items-start gap-3">
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-sky-50 text-skytech-600 dark:bg-sky-950/50 dark:text-skytech-400">
              <Droplets className="h-5 w-5" aria-hidden="true" />
            </div>
            <div className="flex-1">
              <EmptyStateCard
                title="No live flood assessment executed"
                message="Submit observed or test rainfall inputs on the Flood Assessment page to evaluate the 4 flood indicators."
              />
            </div>
          </div>
          <div className="mt-3 flex justify-end">
            <Link
              href="/flood-assessment"
              className="inline-flex items-center gap-1.5 text-xs font-semibold text-climate-600 hover:underline dark:text-skytech-400"
            >
              <span>Open Flood Assessment</span>
              <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
            </Link>
          </div>
        </SectionCard>

        <SectionCard
          title="Landslide Risk Overview"
          subtitle="Prototype assessment status (not an official NBRO warning)"
          rightSlot={<RiskBadge category="Insufficient Data" />}
        >
          <div className="flex items-start gap-3">
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-emerald-50 text-climate-600 dark:bg-emerald-950/50 dark:text-climate-400">
              <Mountain className="h-5 w-5" aria-hidden="true" />
            </div>
            <div className="flex-1">
              <EmptyStateCard
                title="No live landslide assessment executed"
                message="Submit observed or test rainfall inputs on the Landslide Assessment page to evaluate the 6 landslide indicators and NBRO reference criteria."
              />
            </div>
          </div>
          <div className="mt-3 flex justify-end">
            <Link
              href="/landslide-assessment"
              className="inline-flex items-center gap-1.5 text-xs font-semibold text-climate-600 hover:underline dark:text-skytech-400"
            >
              <span>Open Landslide Assessment</span>
              <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
            </Link>
          </div>
        </SectionCard>
      </div>

      {/* Metadata & Evidence Row */}
      <div className="grid gap-4 md:grid-cols-3">
        <SectionCard
          title="Latest Assessment Timestamp"
          subtitle="Backend clock & assessment epoch"
          rightSlot={<Clock className="h-4 w-4 text-slate-400" aria-hidden="true" />}
        >
          <p className="font-mono text-xs font-medium text-slate-800 dark:text-slate-200">
            {health ? health.timestamp : "Unavailable (API offline)"}
          </p>
          <p className="mt-2 text-[11px] leading-relaxed text-slate-500 dark:text-slate-400">
            {health ? health.note : "Connect the FastAPI backend to view live status."}
          </p>
        </SectionCard>

        <SectionCard
          title="Evidence Quality"
          subtitle="Distinct from flood or landslide probability"
          rightSlot={
            <div className="flex items-center gap-1.5">
              <InfoTooltip
                label="Evidence Quality"
                description="Measures completeness and provenance of local terrain, river, and rainfall datasets—never a substitute for hazard probability."
              />
              <EvidenceBadge quality="Insufficient" />
            </div>
          }
        >
          <p className="text-xs leading-relaxed text-slate-600 dark:text-slate-300">
            Real Copernicus DEM rasters, verified HydroSHEDS river networks, and
            historical disaster archives are tracked transparently in Data Sources.
          </p>
        </SectionCard>

        <SectionCard
          title="Historical Rainfall Archives"
          subtitle="CHIRPS / GPM IMERG / ERA5 baseline status"
          rightSlot={<CloudRain className="h-4 w-4 text-skytech-500" aria-hidden="true" />}
        >
          <EmptyStateCard
            title="Historical dataset not yet connected"
            message="No local historical rainfall archives exist in data/historical/. See Weather Monitoring below for live Open-Meteo NWP estimates."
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
          rightSlot={<Database className="h-4 w-4 text-climate-500" aria-hidden="true" />}
        >
          {availability ? (
            <div className="space-y-3 text-xs">
              <div className="flex items-center justify-between rounded-xl border border-slate-200/80 bg-softbg/60 p-3 dark:border-slate-800 dark:bg-navy-950/50">
                <span className="font-medium text-slate-600 dark:text-slate-300">
                  Locally Available Datasets
                </span>
                <span className="font-mono text-base font-bold text-climate-600 dark:text-climate-400">
                  <AnimatedNumber
                    value={availability.locally_available_datasets.length}
                    decimals={0}
                  />
                </span>
              </div>
              <div className="flex items-center justify-between rounded-xl border border-slate-200/80 bg-softbg/60 p-3 dark:border-slate-800 dark:bg-navy-950/50">
                <span className="font-medium text-slate-600 dark:text-slate-300">
                  Missing Local Datasets
                </span>
                <span className="font-mono text-base font-bold text-warn">
                  <AnimatedNumber
                    value={availability.missing_datasets.length}
                    decimals={0}
                  />
                </span>
              </div>
              <div className="flex items-center justify-between rounded-xl border border-slate-200/80 bg-softbg/60 p-3 dark:border-slate-800 dark:bg-navy-950/50">
                <span className="font-medium text-slate-600 dark:text-slate-300">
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
                className="inline-flex items-center gap-1.5 pt-1 text-xs font-semibold text-climate-600 hover:underline dark:text-skytech-400"
              >
                <span>Inspect full dataset register</span>
                <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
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
          rightSlot={<BellRing className="h-4 w-4 text-warn" aria-hidden="true" />}
        >
          <div className="space-y-2.5 text-xs leading-relaxed text-slate-600 dark:text-slate-300">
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
              className="inline-flex items-center gap-1.5 pt-1 text-xs font-semibold text-climate-600 hover:underline dark:text-skytech-400"
            >
              <span>Open Official Warning Centre</span>
              <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
            </Link>
          </div>
        </SectionCard>
      </div>

      {/* Prototype Limitations */}
      <SectionCard
        title="Prototype Limitations & Governance"
        subtitle={
          info?.prototype_status ||
          "research_and_demonstration_prototype_unvalidated"
        }
      >
        <p className="text-xs leading-relaxed text-slate-600 dark:text-slate-300">
          {info?.official_warning_disclaimer ||
            "ClimateGuard AI is an unvalidated research prototype. Composite indices use provisional uncalibrated weights and do not represent calibrated flood or landslide probabilities."}
        </p>
      </SectionCard>
    </div>
  );
}
