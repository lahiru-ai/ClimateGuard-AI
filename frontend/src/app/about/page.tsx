"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  ArrowRight,
  Cpu,
  Database,
  Globe2,
  ShieldCheck,
} from "lucide-react";
import { climateGuardApi, ApiClientError } from "@/lib/api-client";
import type { ProjectInfoResponse } from "@/lib/types";
import { ApiErrorBanner, SectionCard } from "@/components/StatusPrimitives";
import { SafeEnvironmentalImage } from "@/components/WeatherAnimations";

export default function AboutPage() {
  const [info, setInfo] = useState<ProjectInfoResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    climateGuardApi
      .getInfo()
      .then((res) => {
        if (active) setInfo(res);
      })
      .catch((err: unknown) => {
        if (active) {
          setError(
            err instanceof ApiClientError
              ? err.message
              : "Failed to load project info."
          );
        }
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <div className="space-y-6">
      {error && <ApiErrorBanner message={error} />}

      {/* Environmental Hero */}
      <section className="cg-animate-enter relative overflow-hidden rounded-2xl border border-forest-800/30 bg-forest-900 p-6 text-white shadow-card sm:p-8">
        <SafeEnvironmentalImage
          src="/images/sustainability-earth.svg"
          alt="Environmental monitoring network over forested terrain"
          decorative
          className="absolute inset-0 h-full w-full object-cover opacity-85"
        />
        <div className="absolute inset-0 bg-gradient-to-r from-forest-950/90 via-forest-900/70 to-transparent" />
        <div className="relative z-10 max-w-2xl space-y-3">
          <div className="inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/10 px-3 py-1 text-[11px] font-semibold text-climate-400">
            <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
            <span>SCIENTIFIC INTEGRITY &amp; TRANSPARENCY</span>
          </div>
          <h2 className="text-xl font-bold tracking-tight sm:text-2xl">
            About ClimateGuard AI
          </h2>
          <p className="text-xs leading-relaxed text-slate-200 sm:text-sm">
            {info?.description ||
              "ClimateGuard AI is an open-source disaster risk intelligence prototype focusing on selected areas of Sri Lanka's Kalu Ganga basin (Ratnapura and Kalutara districts)."}
          </p>
        </div>
      </section>

      <div className="grid gap-4 md:grid-cols-3">
        <SectionCard
          title="Study Area"
          subtitle="Geographic Scope"
          rightSlot={<Globe2 className="h-4 w-4 text-climate-500" aria-hidden="true" />}
        >
          <p className="text-xs leading-relaxed text-slate-600 dark:text-slate-300">
            {info?.study_area ||
              "Selected areas of the Kalu Ganga Basin (Approximate AOI covering Ratnapura and Kalutara districts)."}
          </p>
        </SectionCard>

        <SectionCard
          title="Zero-Fabrication Policy"
          subtitle="Strict Provenance Tiering"
          rightSlot={<Database className="h-4 w-4 text-skytech-500" aria-hidden="true" />}
        >
          <p className="text-xs leading-relaxed text-slate-600 dark:text-slate-300">
            Every telemetry metric, terrain derivative, and dataset inventory
            item is labeled with its exact provenance (model-estimated, forecast,
            historical, or synthetic test) and never fabricated when offline.
          </p>
        </SectionCard>

        <SectionCard
          title="Explainable AI & Safety"
          subtitle={info?.prototype_status || "Research Prototype"}
          rightSlot={<Cpu className="h-4 w-4 text-warn" aria-hidden="true" />}
        >
          <p className="text-xs leading-relaxed text-slate-600 dark:text-slate-300">
            Causal feature engineering without future leakage, explicit
            uncertainty reporting, and strict separation from official government
            emergency directives (DMC, NBRO, Met Dept).
          </p>
        </SectionCard>
      </div>

      <SectionCard
        title="Explore Platform Modules"
        subtitle="Jump directly to live weather, risk mapping, or trilingual guidance"
      >
        <div className="flex flex-wrap gap-3">
          <Link
            href="/data-sources"
            className="inline-flex min-h-[38px] items-center gap-1.5 rounded-xl bg-forest-900 px-4 py-2 text-xs font-semibold text-white hover:bg-forest-800 dark:bg-climate-500 dark:hover:bg-climate-600"
          >
            <span>Inspect Data Sources</span>
            <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
          </Link>
          <Link
            href="/warning-centre"
            className="inline-flex min-h-[38px] items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-navy-800 dark:text-slate-200 dark:hover:bg-navy-700"
          >
            <span>Official Warning Centre</span>
            <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
          </Link>
        </div>
      </SectionCard>
    </div>
  );
}
