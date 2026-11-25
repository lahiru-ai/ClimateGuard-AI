import React from "react";
import { EmptyStateCard, SectionCard } from "@/components/StatusPrimitives";

export default function RainfallAnalyticsPage() {
  return (
    <SectionCard
      title="Rainfall Analytics & Historical Baselines"
      subtitle="CHIRPS, NASA GPM IMERG, and Open-Meteo ERA5 time-series inspection"
    >
      <EmptyStateCard
        title="Historical dataset not yet connected"
        message="No local historical rainfall archives (CHIRPS, GPM IMERG, or ERA5) exist in data/historical/. No synthetic or fabricated rainfall charts are displayed."
      />
    </SectionCard>
  );
}
