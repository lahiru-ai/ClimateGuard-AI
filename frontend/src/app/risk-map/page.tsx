import React from "react";
import { EmptyStateCard, SectionCard } from "@/components/StatusPrimitives";

export default function RiskMapPage() {
  return (
    <SectionCard
      title="Interactive GIS Risk Map (Scheduled for Day 9)"
      subtitle="Leaflet + OpenStreetMap visualization for Kalu Ganga approximate study area"
    >
      <EmptyStateCard
        title="Interactive GIS Map Not Yet Implemented"
        message="Day 9 will integrate Leaflet, OpenStreetMap basemaps, the approximate Kalu Ganga AOI boundary (explicitly labelled unverified), and reference station markers without inventing hazard layers."
      />
    </SectionCard>
  );
}
