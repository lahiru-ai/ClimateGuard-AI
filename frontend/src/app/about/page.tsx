"use client";

import React, { useEffect, useState } from "react";
import { climateGuardApi, ApiClientError } from "@/lib/api-client";
import type { ProjectInfoResponse } from "@/lib/types";
import { ApiErrorBanner, SectionCard } from "@/components/StatusPrimitives";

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
    <div className="space-y-5">
      {error && <ApiErrorBanner message={error} />}

      <SectionCard
        title="About ClimateGuard AI"
        subtitle={info?.prototype_status || "Research & Demonstration Prototype"}
      >
        <div className="space-y-3 text-xs text-slate-600 dark:text-slate-300">
          <p>
            {info?.description ||
              "ClimateGuard AI is an open-source disaster risk intelligence prototype focusing on selected areas of Sri Lanka's Kalu Ganga basin (Ratnapura and Kalutara districts)."}
          </p>
          <p>
            <strong>Study Area:</strong>{" "}
            {info?.study_area ||
              "Selected areas of the Kalu Ganga Basin (Approximate AOI)"}
          </p>
          <p>
            <strong>Core Scientific Principles:</strong> Zero fabricated
            datasets, strict provenance tiering, causal feature engineering
            without future leakage, explicit uncertainty reporting, and strict
            separation from official government emergency directives.
          </p>
        </div>
      </SectionCard>
    </div>
  );
}
