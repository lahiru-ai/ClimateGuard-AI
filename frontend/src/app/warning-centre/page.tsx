import React from "react";
import { EmptyStateCard, SectionCard } from "@/components/StatusPrimitives";

const AUTHORITIES = [
  {
    agency: "Disaster Management Centre (DMC)",
    role: "National emergency coordination, situation reports, and evacuation directives",
    url: "https://www.dmc.gov.lk/",
  },
  {
    agency: "National Building Research Organisation (NBRO)",
    role: "Official landslide early warnings (DSD-level) and slope hazard zonation",
    url: "https://www.nbro.gov.lk/",
  },
  {
    agency: "Department of Meteorology, Sri Lanka",
    role: "Official weather forecasts, heavy rainfall advisories, and cyclone bulletins",
    url: "https://www.meteo.gov.lk/",
  },
  {
    agency: "Department of Irrigation (Hydrology Division)",
    role: "Official Kalu Ganga river-gauge water levels and flood stage alerts",
    url: "https://www.irrigation.gov.lk/",
  },
];

export default function WarningCentrePage() {
  return (
    <div className="space-y-5">
      <SectionCard
        title="Official Sri Lankan Disaster Authorities"
        subtitle="ClimateGuard AI prototype outputs are strictly separated from official government warnings"
      >
        <div className="grid gap-3 md:grid-cols-2">
          {AUTHORITIES.map((a) => (
            <div
              key={a.agency}
              className="rounded-lg border border-slate-200 p-4 text-xs dark:border-slate-800"
            >
              <p className="font-semibold text-slate-900 dark:text-slate-100">
                {a.agency}
              </p>
              <p className="mt-1 text-slate-600 dark:text-slate-400">
                {a.role}
              </p>
              <p className="mt-2 font-mono text-[11px] text-sky-600 dark:text-sky-400">
                {a.url}
              </p>
            </div>
          ))}
        </div>
      </SectionCard>

      <SectionCard
        title="Live Official Warning Feed"
        subtitle="Real-time bulletin ingestion scheduled for Day 10"
      >
        <EmptyStateCard
          title="No live official warning feed connected"
          message="Live DMC / NBRO bulletin synchronization is not yet implemented. Do not treat prototype assessments as official warnings."
        />
      </SectionCard>
    </div>
  );
}
