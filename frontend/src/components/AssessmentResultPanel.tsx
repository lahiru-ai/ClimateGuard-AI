"use client";

import React from "react";
import type {
  FloodAssessmentResponse,
  LandslideAssessmentResponse,
} from "@/lib/types";
import { EvidenceBadge, RiskBadge, SectionCard } from "./StatusPrimitives";

function isLandslideResponse(
  res: FloodAssessmentResponse | LandslideAssessmentResponse
): res is LandslideAssessmentResponse {
  return "nbro_reference_check" in res;
}

export function AssessmentResultPanel({
  result,
  hazardTitle,
}: {
  result: FloodAssessmentResponse | LandslideAssessmentResponse;
  hazardTitle: string;
}) {
  const indicators = Object.values(result.indicators || {});

  return (
    <div className="space-y-4">
      <SectionCard
        title={`${hazardTitle} — Prototype Assessment Result`}
        subtitle={`Assessment ID: ${result.assessment_id} • Station: ${result.station_id}`}
        rightSlot={
          <div className="flex flex-wrap items-center gap-2">
            <RiskBadge category={result.risk_category} />
            <EvidenceBadge quality={result.evidence_quality} />
          </div>
        }
      >
        <div className="grid gap-3 text-xs sm:grid-cols-2 lg:grid-cols-4">
          <div className="rounded-lg border border-slate-200 p-3 dark:border-slate-800">
            <p className="text-slate-500 dark:text-slate-400">Official Warning</p>
            <p className="mt-1 font-semibold text-slate-900 dark:text-slate-100">
              {result.is_official_warning ? "Yes" : "No (Prototype Only)"}
            </p>
          </div>
          <div className="rounded-lg border border-slate-200 p-3 dark:border-slate-800">
            <p className="text-slate-500 dark:text-slate-400">
              Provisional Index (Uncalibrated)
            </p>
            <p className="mt-1 font-semibold text-slate-900 dark:text-slate-100">
              {result.provisional_composite_index !== null
                ? result.provisional_composite_index.toFixed(3)
                : "Unavailable"}
            </p>
          </div>
          <div className="rounded-lg border border-slate-200 p-3 dark:border-slate-800">
            <p className="text-slate-500 dark:text-slate-400">Data Freshness</p>
            <p className="mt-1 font-semibold capitalize text-slate-900 dark:text-slate-100">
              {result.data_freshness}
            </p>
          </div>
          <div className="rounded-lg border border-slate-200 p-3 dark:border-slate-800">
            <p className="text-slate-500 dark:text-slate-400">Model Uncertainty</p>
            <p className="mt-1 font-semibold text-slate-900 dark:text-slate-100">
              {result.uncertainty_report.model_uncertainty_level}
            </p>
          </div>
        </div>

        <p className="mt-3 text-xs text-slate-600 dark:text-slate-300">
          {result.input_basis_note}
        </p>
        <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
          <strong>Evidence Quality Reason:</strong> {result.evidence_quality_reason}
        </p>

        {isLandslideResponse(result) && (
          <div className="mt-4 rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs dark:border-slate-800 dark:bg-navy-950/60">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="font-semibold text-slate-800 dark:text-slate-200">
                NBRO Rainfall Reference Check (Informational Only)
              </span>
              <span className="rounded border border-slate-300 px-2 py-0.5 font-mono text-[11px] dark:border-slate-700">
                {result.nbro_reference_check.criterion_level}
              </span>
            </div>
            <p className="mt-1 text-slate-600 dark:text-slate-300">
              {result.nbro_reference_check.criterion_description}
            </p>
            <p className="mt-1 text-[11px] text-slate-500 dark:text-slate-400">
              Source: {result.nbro_reference_check.source} —{" "}
              {result.nbro_reference_check.scope_and_limitations}
            </p>
          </div>
        )}
      </SectionCard>

      <SectionCard
        title="Separate Explainable Indicators"
        subtitle="Individual physical & contextual indicators (not collapsed into a probability)"
      >
        <div className="grid gap-3 md:grid-cols-2">
          {indicators.map((ind) => (
            <div
              key={ind.name}
              className="rounded-lg border border-slate-200 p-3 text-xs dark:border-slate-800"
            >
              <div className="flex items-center justify-between gap-2">
                <span className="font-semibold capitalize text-slate-900 dark:text-slate-100">
                  {ind.name.replace(/_/g, " ")}
                </span>
                <span className="font-mono text-xs text-slate-700 dark:text-slate-300">
                  {ind.available && ind.score !== null
                    ? ind.score.toFixed(3)
                    : "Unavailable"}
                </span>
              </div>
              <p className="mt-1 text-[11px] text-slate-500 dark:text-slate-400">
                Source: {ind.data_source}
              </p>
              <p className="mt-1 text-[11px] text-slate-500 dark:text-slate-400">
                {ind.limitations}
              </p>
            </div>
          ))}
        </div>
      </SectionCard>

      <SectionCard
        title="Feature Availability & Uncertainty"
        subtitle="Explicitly separates available inputs, missing inputs, and unreliability reasons"
      >
        <div className="grid gap-4 text-xs md:grid-cols-2">
          <div>
            <p className="font-semibold text-slate-800 dark:text-slate-200">
              Available Features ({result.available_features.length})
            </p>
            <p className="mt-1 text-slate-600 dark:text-slate-400">
              {result.available_features.length > 0
                ? result.available_features.join(", ")
                : "None"}
            </p>
          </div>
          <div>
            <p className="font-semibold text-slate-800 dark:text-slate-200">
              Missing Features ({result.missing_features.length})
            </p>
            <p className="mt-1 text-slate-600 dark:text-slate-400">
              {result.missing_features.length > 0
                ? result.missing_features.join(", ")
                : "None"}
            </p>
          </div>
        </div>
        <ul className="mt-3 list-disc space-y-1 pl-4 text-[11px] text-slate-500 dark:text-slate-400">
          {result.uncertainty_report.unreliability_reasons.map((reason, idx) => (
            <li key={idx}>{reason}</li>
          ))}
        </ul>
      </SectionCard>
    </div>
  );
}
