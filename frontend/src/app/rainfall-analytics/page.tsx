"use client";

import React from "react";
import Link from "next/link";
import { ArrowRight, CloudRain, Compass, Database, Layers } from "lucide-react";
import { EmptyStateCard, InfoToggletip, SectionCard } from "@/components/StatusPrimitives";
import { SafeEnvironmentalImage } from "@/components/WeatherAnimations";
import { AiExplainButton } from "@/components/AiExplainButton";

const ARCHIVE_SOURCES = [
  {
    name: "CHIRPS v3",
    resolution: "0.05° (~5.5 km) Daily",
    role: "Long-term quasi-global rainfall climatology & anomaly baselines",
    status: "Awaiting local ingestion",
  },
  {
    name: "NASA GPM IMERG",
    resolution: "0.1° Half-Hourly / Daily",
    role: "High-frequency satellite precipitation for extreme storm events",
    status: "Awaiting local ingestion",
  },
  {
    name: "Open-Meteo ERA5",
    resolution: "Hourly Reanalysis",
    role: "Consistent historical atmospheric & soil moisture reanalysis",
    status: "Awaiting local ingestion",
  },
];

export default function RainfallAnalyticsPage() {
  return (
    <div className="space-y-6">
      {/* Atmospheric Banner */}
      <section className="cg-animate-enter relative overflow-hidden rounded-2xl border border-forest-800/30 bg-navy-900 p-6 text-white shadow-card">
        <SafeEnvironmentalImage
          src="/images/weather-storm.svg"
          alt="Monsoon rain clouds over Sri Lanka highlands"
          decorative
          className="absolute inset-0 h-full w-full object-cover opacity-75"
        />
        <div className="absolute inset-0 bg-gradient-to-r from-navy-950/90 via-navy-900/75 to-transparent" />
        <div className="relative z-10 max-w-2xl space-y-2.5">
          <div className="inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/10 px-3 py-1 text-[11px] font-semibold text-skytech-400">
            <CloudRain className="h-3.5 w-3.5" aria-hidden="true" />
            <span>HISTORICAL ARCHIVE STATUS</span>
          </div>
          <h2 className="text-xl font-bold tracking-tight sm:text-2xl">
            Rainfall Analytics &amp; Historical Baselines
          </h2>
          <p className="text-xs leading-relaxed text-slate-200 sm:text-sm">
            ClimateGuard AI strictly refuses to fabricate historical rainfall charts.
            Once local CHIRPS, NASA GPM IMERG, or ERA5 archives are ingested into{" "}
            <code className="rounded bg-white/10 px-1.5 py-0.5 font-mono text-[11px]">
              data/historical/
            </code>
            , time-series percentile baselines will appear here automatically.
          </p>
        </div>
      </section>

      <SectionCard
        title="Archive Connection Status"
        subtitle="CHIRPS, NASA GPM IMERG, and Open-Meteo ERA5 time-series inspection"
        rightSlot={
          <div className="flex items-center gap-2">
            <InfoToggletip
              label="Rainfall Analytics"
              content="Historical rainfall archives compare today's rain against 20–40 year averages (anomalies) to show whether conditions are unusually wet or dry."
            />
            <AiExplainButton
              label="Explain rainfall"
              questionPrompt="Explain how historical rainfall archives (CHIRPS, NASA GPM IMERG, ERA5) work and what is currently connected in ClimateGuard AI."
              contextSummary="Historical rainfall archive status: No local historical rainfall datasets (CHIRPS v3, NASA GPM IMERG, or Open-Meteo ERA5) are currently ingested in data/historical/. Live 72-hour NWP forecasts are available in Weather Explorer."
            />
          </div>
        }
      >
        <EmptyStateCard
          title="Historical dataset not yet connected"
          message="No local historical rainfall archives (CHIRPS, GPM IMERG, or ERA5) exist in data/historical/. No synthetic or fabricated rainfall charts are displayed."
          action={
            <div className="flex flex-wrap justify-center gap-2.5">
              <Link
                href="/weather-explorer"
                className="inline-flex min-h-[38px] items-center gap-1.5 rounded-xl bg-forest-900 px-3.5 py-2 text-xs font-semibold text-white hover:bg-forest-800 dark:bg-climate-500 dark:hover:bg-climate-600"
              >
                <Compass className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Explore Live NWP Forecast</span>
              </Link>
              <Link
                href="/data-sources"
                className="inline-flex min-h-[38px] items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-navy-800 dark:text-slate-200 dark:hover:bg-navy-700"
              >
                <Database className="h-3.5 w-3.5" aria-hidden="true" />
                <span>View Data Sources</span>
                <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
              </Link>
            </div>
          }
        />
      </SectionCard>

      <div className="grid gap-4 md:grid-cols-3">
        {ARCHIVE_SOURCES.map((src) => (
          <SectionCard
            key={src.name}
            title={src.name}
            subtitle={src.resolution}
            rightSlot={<Layers className="h-4 w-4 text-skytech-500" aria-hidden="true" />}
          >
            <p className="text-xs leading-relaxed text-slate-600 dark:text-slate-300">
              {src.role}
            </p>
            <p className="mt-3 inline-flex rounded-full border border-amber-200 bg-amber-50 px-2.5 py-0.5 text-[11px] font-medium text-warn dark:border-amber-900/60 dark:bg-amber-950/30">
              {src.status}
            </p>
          </SectionCard>
        ))}
      </div>
    </div>
  );
}
