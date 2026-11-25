"use client";

import React, { useEffect, useState } from "react";
import { climateGuardApi, ApiClientError } from "@/lib/api-client";
import type { DataAvailabilityResponse } from "@/lib/types";
import {
  ApiErrorBanner,
  EmptyStateCard,
  SectionCard,
} from "@/components/StatusPrimitives";

export default function DataSourcesPage() {
  const [data, setData] = useState<DataAvailabilityResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    climateGuardApi
      .getDataAvailability()
      .then((res) => {
        if (active) setData(res);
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
      <div className="h-48 animate-pulse rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-navy-900" />
    );
  }

  return (
    <div className="space-y-5">
      {error && <ApiErrorBanner message={error} />}

      {!data && !error && (
        <EmptyStateCard
          title="No dataset inventory returned"
          message="The backend returned an empty response."
        />
      )}

      {data && (
        <>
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
