"use client";

import React, { useEffect, useState } from "react";
import { BellRing, ExternalLink, PhoneCall } from "lucide-react";
import { climateGuardApi, ApiClientError } from "@/lib/api-client";
import type {
  OfficialSourceInfo,
  OfficialWarningRecord,
  WarningsSummaryResponse,
} from "@/lib/types";
import {
  ApiErrorBanner,
  EmptyStateCard,
  PageIntroBanner,
  SectionCard,
} from "@/components/StatusPrimitives";
import { AiExplainButton } from "@/components/AiExplainButton";

export default function WarningCentrePage() {
  const [summary, setSummary] = useState<WarningsSummaryResponse | null>(null);
  const [warnings, setWarnings] = useState<OfficialWarningRecord[]>([]);
  const [sources, setSources] = useState<OfficialSourceInfo[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Filters
  const [hazardFilter, setHazardFilter] = useState("");
  const [authorityFilter, setAuthorityFilter] = useState("");
  const [districtFilter, setDistrictFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);

    Promise.all([
      climateGuardApi.getWarningsSummary(),
      climateGuardApi.listWarnings({
        hazard_type: hazardFilter || undefined,
        issuing_authority: authorityFilter || undefined,
        district: districtFilter || undefined,
        status: statusFilter || undefined,
      }),
    ])
      .then(([sum, list]) => {
        if (!active) return;
        setSummary(sum);
        setWarnings(list.warnings);
        setSources(list.sources);
      })
      .catch((err: unknown) => {
        if (!active) return;
        setError(
          err instanceof ApiClientError
            ? err.message
            : "Unable to load official warning directory from backend."
        );
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [hazardFilter, authorityFilter, districtFilter, statusFilter]);

  return (
    <div className="space-y-5">
      <PageIntroBanner
        icon={<BellRing className="h-3.5 w-3.5" aria-hidden="true" />}
        eyebrow="OFFICIAL AUTHORITY BULLETINS"
        title="Sri Lanka Warning Centre"
        description="Inspect verified bulletins from the Disaster Management Centre (DMC), National Building Research Organisation (NBRO), and Department of Meteorology — kept strictly separate from prototype AI estimates."
        actions={
          <AiExplainButton
            label="Explain this environmental warning"
            variant="primary"
            questionPrompt="Explain how to read official Sri Lankan environmental warnings (DMC, NBRO, Department of Meteorology) and summarize the currently displayed warning status."
            contextSummary={`Official Warning Status Counts: Active=${summary?.status_counts?.active ?? 0}, Expired=${summary?.status_counts?.expired ?? 0}, Withdrawn=${summary?.status_counts?.withdrawn ?? 0}. Displayed warnings: ${warnings.length > 0 ? warnings.slice(0, 3).map((w) => `${w.issuing_authority} ${w.hazard_type} (${w.warning_level || "bulletin"}): ${w.official_warning_title}`).join("; ") : "No active local bulletins stored right now."}`}
          />
        }
      />
      {error && <ApiErrorBanner title="Warning Centre API Error" message={error} />}

      {/* Emergency Hotline & Separation Banner */}
      <div className="grid gap-4 md:grid-cols-3">
        <div className="flex items-center gap-3 rounded-xl border border-rose-200 bg-rose-50/70 p-4 text-xs dark:border-rose-900/60 dark:bg-rose-950/30">
          <PhoneCall className="h-5 w-5 shrink-0 text-rose-600 dark:text-rose-400" />
          <div>
            <p className="font-semibold text-rose-900 dark:text-rose-200">
              Sri Lanka DMC Emergency Hotline: 117
            </p>
            <p className="mt-0.5 text-rose-800/80 dark:text-rose-300/80">
              24/7 Toll-Free National Emergency Operations Centre
            </p>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-4 text-xs dark:border-slate-800 dark:bg-navy-900 md:col-span-2">
          <p className="font-semibold text-slate-900 dark:text-slate-100">
            Strict Separation: Official Government Bulletins vs. Prototype Assessments
          </p>
          <p className="mt-1 text-slate-600 dark:text-slate-400">
            This centre displays verified official Sri Lankan authority bulletins verbatim with original
            links and validity windows. ClimateGuard AI never alters official warning levels or issues evacuation orders.
          </p>
        </div>
      </div>

      {/* Status Overview Counts */}
      <SectionCard
        title="Official Warning Status Overview"
        subtitle={
          summary?.latest_retrieval_timestamp
            ? `Latest retrieval: ${summary.latest_retrieval_timestamp}`
            : "No verified bulletins currently stored locally"
        }
      >
        <div className="grid grid-cols-2 gap-3 text-xs sm:grid-cols-4">
          {[
            { label: "Active", key: "active" },
            { label: "Expired", key: "expired" },
            { label: "Withdrawn", key: "withdrawn" },
            { label: "Unknown Validity", key: "unknown" },
          ].map((item) => (
            <div
              key={item.key}
              className="rounded-lg border border-slate-200 p-3 dark:border-slate-800"
            >
              <p className="text-slate-500 dark:text-slate-400">{item.label}</p>
              <p className="mt-1 font-mono text-lg font-semibold text-slate-900 dark:text-white">
                {summary ? summary.status_counts[item.key] ?? 0 : "—"}
              </p>
            </div>
          ))}
        </div>
      </SectionCard>

      {/* Filters */}
      <SectionCard
        title="Filter Official Bulletins"
        subtitle="Prioritizes Kalu Ganga Basin, Kuda Ganga, Ratnapura, and Kalutara when identified in official bulletins"
      >
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <select
            value={hazardFilter}
            onChange={(e) => setHazardFilter(e.target.value)}
            aria-label="Filter by hazard"
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs dark:border-slate-700 dark:bg-navy-950"
          >
            <option value="">All Hazards</option>
            <option value="flood">Flood</option>
            <option value="landslide">Landslide</option>
            <option value="severe_weather">Severe Weather</option>
            <option value="other">Other</option>
          </select>

          <select
            value={authorityFilter}
            onChange={(e) => setAuthorityFilter(e.target.value)}
            aria-label="Filter by issuing authority"
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs dark:border-slate-700 dark:bg-navy-950"
          >
            <option value="">All Authorities</option>
            <option value="DMC">Disaster Management Centre (DMC)</option>
            <option value="Irrigation">Department of Irrigation</option>
            <option value="Meteorology">Department of Meteorology</option>
            <option value="NBRO">NBRO</option>
          </select>

          <select
            value={districtFilter}
            onChange={(e) => setDistrictFilter(e.target.value)}
            aria-label="Filter by district"
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs dark:border-slate-700 dark:bg-navy-950"
          >
            <option value="">All Districts</option>
            <option value="Ratnapura">Ratnapura</option>
            <option value="Kalutara">Kalutara</option>
          </select>

          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            aria-label="Filter by warning status"
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs dark:border-slate-700 dark:bg-navy-950"
          >
            <option value="">All Statuses</option>
            <option value="active">Active</option>
            <option value="expired">Expired</option>
            <option value="withdrawn">Withdrawn</option>
            <option value="unknown">Unknown</option>
          </select>
        </div>
      </SectionCard>

      {/* Warning Cards or Honest Empty State */}
      <SectionCard
        title="Official Bulletins"
        subtitle={`${warnings.length} bulletin(s) matching current filters`}
      >
        {loading ? (
          <div className="h-28 animate-pulse rounded-lg bg-slate-200 dark:bg-slate-800" />
        ) : warnings.length === 0 ? (
          <EmptyStateCard
            title="No verified official bulletins stored locally"
            message="No official warnings have been fabricated. Use the verified Sri Lankan authority portals below to check live bulletins."
          />
        ) : (
          <div className="space-y-3">
            {warnings.map((w) => (
              <div
                key={w.warning_id}
                className="rounded-lg border border-slate-200 p-4 text-xs dark:border-slate-800"
              >
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <p className="font-semibold text-slate-900 dark:text-slate-100">
                      {w.official_warning_title}
                    </p>
                    <p className="mt-0.5 text-slate-500 dark:text-slate-400">
                      {w.issuing_authority} • {w.hazard_type} • Original Language:{" "}
                      <span className="uppercase">{w.original_language}</span>
                    </p>
                  </div>
                  <span className="rounded border border-slate-300 px-2 py-0.5 font-mono text-[10px] uppercase dark:border-slate-700">
                    {w.status} ({w.verification_status})
                  </span>
                </div>
                <p className="mt-2 text-slate-600 dark:text-slate-300">
                  <strong>Affected Areas:</strong>{" "}
                  {[...w.affected_river_basins, ...w.affected_districts, ...w.affected_dsds].join(", ") ||
                    "Unspecified"}
                </p>
                <p className="mt-1 text-[11px] text-slate-500 dark:text-slate-400">
                  Issued: {w.issued_timestamp} • Valid Until:{" "}
                  {w.valid_until_timestamp || "Not specified in bulletin"}
                </p>
                <a
                  href={w.original_bulletin_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="mt-2 inline-flex items-center gap-1 font-medium text-sky-600 hover:underline dark:text-sky-400"
                >
                  <span>View Official Source ({w.publication_format})</span>
                  <ExternalLink className="h-3 w-3" />
                </a>
              </div>
            ))}
          </div>
        )}
      </SectionCard>

      {/* Official Authority Directory */}
      <SectionCard
        title="Authoritative Sri Lankan Disaster Warning Sources"
        subtitle="Direct portals, archive URLs, supported languages, and emergency contacts"
      >
        <div className="grid gap-3 md:grid-cols-2">
          {sources.map((src) => (
            <div
              key={src.authority_id}
              className="rounded-lg border border-slate-200 p-4 text-xs dark:border-slate-800"
            >
              <div className="flex items-start justify-between gap-2">
                <p className="font-semibold text-slate-900 dark:text-slate-100">
                  {src.authority_name}
                </p>
                <span className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[10px] dark:bg-slate-800">
                  {src.languages_supported.join(" / ").toUpperCase()}
                </span>
              </div>
              <p className="mt-1 text-slate-600 dark:text-slate-400">
                {src.automated_access_status}
              </p>
              <p className="mt-1 text-[11px] text-slate-500 dark:text-slate-400">
                <strong>Contact:</strong> {src.emergency_contact}
              </p>
              <div className="mt-2 flex flex-wrap gap-3">
                <a
                  href={src.portal_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1 text-sky-600 hover:underline dark:text-sky-400"
                >
                  <span>Portal</span>
                  <ExternalLink className="h-3 w-3" />
                </a>
                {src.archive_urls.map((u, i) => (
                  <a
                    key={u}
                    href={u}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1 text-sky-600 hover:underline dark:text-sky-400"
                  >
                    <span>Archive {i + 1}</span>
                    <ExternalLink className="h-3 w-3" />
                  </a>
                ))}
              </div>
            </div>
          ))}
        </div>
      </SectionCard>
    </div>
  );
}
