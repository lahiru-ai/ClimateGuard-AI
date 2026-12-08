"use client";

import React from "react";
import type {
  FloodAssessmentResponse,
  LandslideAssessmentResponse,
} from "@/lib/types";
import {
  EvidenceBadge,
  InfoToggletip,
  RiskBadge,
  SectionCard,
} from "./StatusPrimitives";
import { useExperience } from "@/components/ExperienceContext";
import { AiExplainButton } from "@/components/AiExplainButton";
import { explainRiskIndicator } from "@/lib/glossary-data";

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
  const { viewMode } = useExperience();
  const indicators = Object.values(result.indicators || {});

  const contextSummary = `${hazardTitle} Prototype Assessment for station ${
    result.station_id
  }. Risk Category: ${result.risk_category}. Evidence Quality: ${
    result.evidence_quality
  } (${result.evidence_quality_reason}). Provisional Composite Index: ${
    result.provisional_composite_index !== null
      ? result.provisional_composite_index.toFixed(3)
      : "Unavailable"
  }. Official Warning: ${
    result.is_official_warning ? "Yes" : "No (Prototype Only)"
  }. Data Freshness: ${result.data_freshness}. Indicators: ${indicators
    .map(
      (i) =>
        `${i.name.replace(/_/g, " ")}=${
          i.available && i.score !== null ? i.score.toFixed(2) : "Unavailable"
        }`
    )
    .join(", ")}.`;

  return (
    <div className="space-y-4">
      <SectionCard
        title={`${hazardTitle} — Prototype Assessment Result`}
        subtitle={`Assessment ID: ${result.assessment_id} • Station: ${result.station_id}`}
        rightSlot={
          <div className="flex flex-wrap items-center gap-2">
            <RiskBadge category={result.risk_category} />
            <EvidenceBadge quality={result.evidence_quality} />
            <AiExplainButton
              label="What does this risk level mean?"
              questionPrompt={`Explain this ${hazardTitle.toLowerCase()} risk category and evidence quality in plain language. Clearly state that this is a prototype susceptibility estimate, not an official disaster warning or guarantee.`}
              contextSummary={contextSummary}
            />
          </div>
        }
      >
        <div className="grid gap-3 text-xs sm:grid-cols-2 lg:grid-cols-4">
          <div className="rounded-xl border border-slate-200 p-3 dark:border-borderblue dark:bg-navy-900/60">
            <p className="text-slate-500 dark:text-ink-secondary">Official Warning</p>
            <p className="mt-1 font-semibold text-slate-900 dark:text-ink-primary">
              {result.is_official_warning ? "Yes" : "No (Prototype Only)"}
            </p>
          </div>
          <div className="rounded-xl border border-slate-200 p-3 dark:border-borderblue dark:bg-navy-900/60">
            <p className="flex items-center gap-1 text-slate-500 dark:text-ink-secondary">
              <span>Provisional Index</span>
              <InfoToggletip
                label="Provisional Index"
                content="An uncalibrated research score (0 to 1) combining available indicators. It is not a probability of disaster."
              />
            </p>
            <p className="mt-1 font-semibold text-slate-900 dark:text-ink-primary">
              {result.provisional_composite_index !== null
                ? result.provisional_composite_index.toFixed(3)
                : "Unavailable"}
            </p>
          </div>
          <div className="rounded-xl border border-slate-200 p-3 dark:border-borderblue dark:bg-navy-900/60">
            <p className="text-slate-500 dark:text-ink-secondary">Data Freshness</p>
            <p className="mt-1 font-semibold capitalize text-slate-900 dark:text-ink-primary">
              {result.data_freshness}
            </p>
          </div>
          <div className="rounded-xl border border-slate-200 p-3 dark:border-borderblue dark:bg-navy-900/60">
            <p className="flex items-center gap-1 text-slate-500 dark:text-ink-secondary">
              <span>Model Uncertainty</span>
              <InfoToggletip
                label="Model Uncertainty"
                content="How much actual conditions may differ from this estimate due to missing inputs or model approximations."
              />
            </p>
            <p className="mt-1 font-semibold text-slate-900 dark:text-ink-primary">
              {result.uncertainty_report.model_uncertainty_level}
            </p>
          </div>
        </div>

        <p className="mt-3 text-xs text-slate-600 dark:text-ink-primary">
          {result.input_basis_note}
        </p>
        <p className="mt-1 text-xs text-slate-500 dark:text-ink-secondary">
          <strong>Evidence Quality Reason:</strong> {result.evidence_quality_reason}
        </p>

        {isLandslideResponse(result) && (
          <div className="mt-4 rounded-xl border border-slate-200 bg-softbg p-3.5 text-xs dark:border-borderblue dark:bg-navy-900/70">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="font-semibold text-slate-800 dark:text-ink-primary">
                NBRO Rainfall Reference Check (Informational Only)
              </span>
              <span className="rounded-lg border border-slate-300 px-2 py-0.5 font-mono text-[11px] dark:border-borderblue">
                {result.nbro_reference_check.criterion_level}
              </span>
            </div>
            <p className="mt-1 text-slate-600 dark:text-ink-secondary">
              {result.nbro_reference_check.criterion_description}
            </p>
            {viewMode !== "simple" && (
              <p className="mt-1 text-[11px] text-slate-500 dark:text-ink-secondary">
                Source: {result.nbro_reference_check.source} —{" "}
                {result.nbro_reference_check.scope_and_limitations}
              </p>
            )}
          </div>
        )}
      </SectionCard>

      <SectionCard
        title="Explainable Risk Indicators"
        subtitle="What each indicator means, what your result shows, and why it matters"
      >
        <div className="grid gap-3 md:grid-cols-2">
          {indicators.map((ind) => {
            const plain = explainRiskIndicator(
              ind.name,
              ind.score,
              ind.available
            );
            return (
              <div
                key={ind.name}
                className="space-y-2 rounded-2xl border border-slate-200/90 bg-softbg/60 p-4 text-xs dark:border-borderblue dark:bg-navy-900/60"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-bold capitalize text-slate-900 dark:text-white">
                    {ind.name.replace(/_/g, " ")}
                  </span>
                  <span className="rounded-lg bg-ocean-500/10 px-2 py-0.5 font-mono text-xs font-semibold text-ocean-700 dark:text-skytech-300">
                    {ind.available && ind.score !== null
                      ? ind.score.toFixed(3)
                      : "Unavailable"}
                  </span>
                </div>

                <p className="text-slate-700 dark:text-ink-primary">
                  <strong>Meaning:</strong> {plain.whatItMeans}
                </p>
                <p className="text-slate-600 dark:text-ink-secondary">
                  <strong>Result:</strong> {plain.whatResultIndicates}
                </p>
                <p className="text-slate-600 dark:text-ink-secondary">
                  <strong>Why it matters:</strong> {plain.whyItMatters}
                </p>
                <p className="rounded-lg border border-ocean-200/70 bg-ocean-50/70 px-2.5 py-1.5 text-[11px] text-ocean-900 dark:border-borderblue dark:bg-navy-950/60 dark:text-skytech-300">
                  <strong>Guidance:</strong> {plain.guidance}
                </p>

                {viewMode !== "simple" && (
                  <div className="border-t border-slate-200 pt-2 text-[11px] text-slate-500 dark:border-borderblue dark:text-ink-secondary">
                    <p>Source: {ind.data_source}</p>
                    <p className="mt-0.5">Limitations: {ind.limitations}</p>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </SectionCard>

      {viewMode !== "simple" && (
        <SectionCard
          title="Feature Availability & Uncertainty"
          subtitle="Explicitly separates available inputs, missing inputs, and unreliability reasons"
        >
          <div className="grid gap-4 text-xs md:grid-cols-2">
            <div>
              <p className="font-semibold text-slate-800 dark:text-ink-primary">
                Available Features ({result.available_features.length})
              </p>
              <p className="mt-1 text-slate-600 dark:text-ink-secondary">
                {result.available_features.length > 0
                  ? result.available_features.join(", ")
                  : "None"}
              </p>
            </div>
            <div>
              <p className="font-semibold text-slate-800 dark:text-ink-primary">
                Missing Features ({result.missing_features.length})
              </p>
              <p className="mt-1 text-slate-600 dark:text-ink-secondary">
                {result.missing_features.length > 0
                  ? result.missing_features.join(", ")
                  : "None"}
              </p>
            </div>
          </div>
          {viewMode === "advanced" && (
            <ul className="mt-3 list-disc space-y-1 pl-4 text-[11px] text-slate-500 dark:text-ink-secondary">
              {result.uncertainty_report.unreliability_reasons.map(
                (reason, idx) => (
                  <li key={idx}>{reason}</li>
                )
              )}
            </ul>
          )}
        </SectionCard>
      )}
    </div>
  );
}
