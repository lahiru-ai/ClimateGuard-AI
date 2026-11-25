import type { Metadata } from "next";
import "./globals.css";
import { AppShell } from "@/components/AppShell";

export const metadata: Metadata = {
  title: "ClimateGuard AI — Sri Lanka Disaster Risk Research Prototype",
  description:
    "Explainable, confidence-aware flood and landslide risk intelligence prototype for the Kalu Ganga basin, Sri Lanka.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="dark">
      <body>
        <AppShell>{children}</AppShell>
      </body>
    </html>
  );
}
