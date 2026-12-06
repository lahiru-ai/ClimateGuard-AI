"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Activity,
  Bell,
  BellRing,
  Bot,
  ChevronRight,
  CloudRain,
  Compass,
  Database,
  Droplets,
  Info,
  LayoutDashboard,
  Map,
  Menu,
  Moon,
  Mountain,
  Route,
  ShieldCheck,
  Sun,
  X,
} from "lucide-react";
import { climateGuardApi } from "@/lib/api-client";
import type { HealthResponse } from "@/lib/types";
import { PrototypeDisclaimerBanner } from "./StatusPrimitives";

interface NavItem {
  label: string;
  href: string;
  icon: React.ComponentType<{ className?: string }>;
  category: string;
  badge?: string;
}

const NAV_GROUPS: { title: string; items: NavItem[] }[] = [
  {
    title: "Intelligence",
    items: [
      { label: "Overview", href: "/", icon: LayoutDashboard, category: "Intelligence" },
      { label: "Risk Map", href: "/risk-map", icon: Map, category: "Intelligence" },
      { label: "AI Assistant", href: "/assistant", icon: Bot, category: "Intelligence", badge: "EN/SI/TA" },
    ],
  },
  {
    title: "Weather & Routing",
    items: [
      { label: "Weather Explorer", href: "/weather-explorer", icon: Compass, category: "Weather & Routing" },
      { label: "Journey Weather", href: "/journey-weather", icon: Route, category: "Weather & Routing" },
      { label: "Rainfall Analytics", href: "/rainfall-analytics", icon: CloudRain, category: "Weather & Routing" },
    ],
  },
  {
    title: "Hazard Assessment",
    items: [
      { label: "Flood Assessment", href: "/flood-assessment", icon: Droplets, category: "Hazard Assessment" },
      { label: "Landslide Assessment", href: "/landslide-assessment", icon: Mountain, category: "Hazard Assessment" },
    ],
  },
  {
    title: "Alerts & System",
    items: [
      { label: "Warning Centre", href: "/warning-centre", icon: BellRing, category: "Alerts & System" },
      { label: "Notifications", href: "/notifications", icon: Bell, category: "Alerts & System" },
      { label: "Data Sources", href: "/data-sources", icon: Database, category: "Alerts & System" },
      { label: "About ClimateGuard AI", href: "/about", icon: Info, category: "Alerts & System" },
    ],
  },
];

const ALL_NAV_ITEMS = NAV_GROUPS.flatMap((g) => g.items);

function applyColorScheme(stored: string | null) {
  const meta = document.querySelector('meta[name="color-scheme"]');
  if (meta) {
    meta.setAttribute("content", stored || "light dark");
  }
  const sysDark = window.matchMedia("(prefers-color-scheme: dark)").matches;
  const resolvedDark = stored === "dark" || (stored !== "light" && sysDark);
  document.documentElement.classList.toggle("dark", resolvedDark);
  return resolvedDark;
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [isDark, setIsDark] = useState(false);
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [apiStatus, setApiStatus] = useState<"checking" | "online" | "offline">(
    "checking"
  );

  useEffect(() => {
    const sync = () => {
      try {
        const stored = localStorage.getItem("color-scheme");
        setIsDark(applyColorScheme(stored));
      } catch {
        setIsDark(applyColorScheme(null));
      }
    };

    sync();

    const mq = window.matchMedia("(prefers-color-scheme: dark)");
    const handleMediaChange = () => sync();
    const handleStorage = (e: StorageEvent) => {
      if (e.key === "color-scheme") sync();
    };

    mq.addEventListener("change", handleMediaChange);
    window.addEventListener("storage", handleStorage);
    return () => {
      mq.removeEventListener("change", handleMediaChange);
      window.removeEventListener("storage", handleStorage);
    };
  }, []);

  const handleToggleTheme = () => {
    const sysDark = window.matchMedia("(prefers-color-scheme: dark)").matches;
    const targetDark = !isDark;
    const targetScheme = targetDark ? "dark" : "light";

    try {
      if (targetDark === sysDark) {
        localStorage.removeItem("color-scheme");
        setIsDark(applyColorScheme(null));
      } else {
        localStorage.setItem("color-scheme", targetScheme);
        setIsDark(applyColorScheme(targetScheme));
      }
    } catch {
      setIsDark(applyColorScheme(targetScheme));
    }
  };

  useEffect(() => {
    let active = true;
    climateGuardApi
      .getHealth()
      .then((res) => {
        if (!active) return;
        setHealth(res);
        setApiStatus(res.operational ? "online" : "offline");
      })
      .catch(() => {
        if (!active) return;
        setHealth(null);
        setApiStatus("offline");
      });
    return () => {
      active = false;
    };
  }, []);

  const currentNav =
    ALL_NAV_ITEMS.find((item) => item.href === pathname) || ALL_NAV_ITEMS[0];

  return (
    <div className="flex min-h-[100dvh] bg-softbg text-slate-900 dark:bg-darkbg dark:text-slate-100">
      <a href="#main-content" className="skip-link visually-hidden">
        Skip to main content
      </a>

      {/* Mobile backdrop */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-30 bg-black/50 backdrop-blur-[2px] lg:hidden"
          onClick={() => setSidebarOpen(false)}
          aria-hidden="true"
        />
      )}

      {/* Sidebar */}
      <aside
        aria-label="Sidebar"
        className={`fixed inset-y-0 left-0 z-40 flex w-64 flex-col border-r border-slate-200/90 bg-white transition-transform duration-200 dark:border-slate-800/90 dark:bg-navy-900 lg:sticky lg:top-0 lg:h-[100dvh] lg:shrink-0 lg:translate-x-0 ${
          sidebarOpen ? "translate-x-0 shadow-2xl" : "-translate-x-full"
        }`}
      >
        <div className="flex h-16 items-center justify-between border-b border-slate-200/80 px-4 dark:border-slate-800/80">
          <Link
            href="/"
            className="flex items-center gap-2.5 rounded-lg p-1 transition-opacity hover:opacity-90"
          >
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-forest-900 to-climate-500 text-white shadow-sm">
              <ShieldCheck className="h-5 w-5" aria-hidden="true" />
            </div>
            <div>
              <p className="text-sm font-bold tracking-tight text-forest-900 dark:text-white">
                ClimateGuard AI
              </p>
              <p className="text-[11px] font-medium text-climate-600 dark:text-skytech-400">
                Climate &amp; Risk Intelligence
              </p>
            </div>
          </Link>
          <button
            type="button"
            onClick={() => setSidebarOpen(false)}
            className="inline-flex min-h-[40px] min-w-[40px] items-center justify-center rounded-lg text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800 lg:hidden"
            aria-label="Close navigation menu"
          >
            <X className="h-5 w-5" aria-hidden="true" />
          </button>
        </div>

        <nav
          aria-label="Primary"
          className="flex-1 space-y-5 overflow-y-auto px-3 py-4"
        >
          {NAV_GROUPS.map((group) => (
            <div key={group.title}>
              <p className="mb-1.5 px-3 text-[10px] font-bold uppercase tracking-wider text-slate-400 dark:text-slate-500">
                {group.title}
              </p>
              <ul className="space-y-0.5">
                {group.items.map((item) => {
                  const Icon = item.icon;
                  const isActive = pathname === item.href;

                  return (
                    <li key={item.href}>
                      <Link
                        href={item.href}
                        onClick={() => setSidebarOpen(false)}
                        aria-current={isActive ? "page" : undefined}
                        className={`group flex min-h-[38px] items-center justify-between rounded-xl px-3 py-2 text-xs font-medium transition-all duration-150 ${
                          isActive
                            ? "bg-forest-900 text-white shadow-sm dark:bg-climate-500/20 dark:text-skytech-400 dark:ring-1 dark:ring-climate-500/40"
                            : "text-slate-600 hover:bg-forest-50 hover:text-forest-900 dark:text-slate-300 dark:hover:bg-navy-800 dark:hover:text-white"
                        }`}
                      >
                        <span className="flex items-center gap-2.5">
                          <Icon
                            className={`h-4 w-4 shrink-0 transition-transform duration-150 group-hover:scale-105 ${
                              isActive
                                ? "text-skytech-400 dark:text-skytech-400"
                                : "text-slate-400 group-hover:text-climate-600 dark:text-slate-400 dark:group-hover:text-skytech-400"
                            }`}
                            aria-hidden="true"
                          />
                          <span>{item.label}</span>
                        </span>
                        {item.badge && (
                          <span
                            className={`rounded-md px-1.5 py-0.5 text-[10px] font-semibold ${
                              isActive
                                ? "bg-white/15 text-white dark:bg-skytech-500/20 dark:text-skytech-300"
                                : "bg-slate-100 text-slate-500 dark:bg-slate-800 dark:text-slate-400"
                            }`}
                          >
                            {item.badge}
                          </span>
                        )}
                      </Link>
                    </li>
                  );
                })}
              </ul>
            </div>
          ))}
        </nav>

        <div className="border-t border-slate-200/80 bg-softbg/60 p-4 text-[11px] text-slate-500 dark:border-slate-800/80 dark:bg-navy-950/50 dark:text-slate-400">
          <p className="font-semibold text-forest-900 dark:text-slate-200">
            Geographic Scope
          </p>
          <p className="mt-0.5">Sri Lanka (Kalu Ganga Basin Focus)</p>
          <p className="mt-2 font-mono text-[10px] opacity-80">
            {health ? `API v${health.application_version}` : "API version unknown"}
          </p>
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-20 flex h-16 items-center justify-between border-b border-slate-200/80 bg-white/90 px-4 backdrop-blur-md dark:border-slate-800/80 dark:bg-navy-900/90 sm:px-6">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setSidebarOpen(true)}
              className="inline-flex min-h-[40px] min-w-[40px] items-center justify-center rounded-lg text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800 lg:hidden"
              aria-label="Open navigation menu"
            >
              <Menu className="h-5 w-5" aria-hidden="true" />
            </button>
            <div>
              <div className="hidden items-center gap-1 text-[11px] font-medium text-slate-400 dark:text-slate-500 sm:flex">
                <span>ClimateGuard</span>
                <ChevronRight className="h-3 w-3" aria-hidden="true" />
                <span>{currentNav.category}</span>
              </div>
              <h1 className="text-base font-bold tracking-tight text-forest-900 dark:text-white">
                {currentNav.label}
              </h1>
            </div>
          </div>

          <div className="flex items-center gap-2.5">
            <div
              className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-medium ${
                apiStatus === "online"
                  ? "border-emerald-200 bg-emerald-50 text-emerald-800 dark:border-emerald-800 dark:bg-emerald-950/50 dark:text-emerald-300"
                  : apiStatus === "offline"
                  ? "border-rose-200 bg-rose-50 text-rose-800 dark:border-rose-800 dark:bg-rose-950/50 dark:text-rose-300"
                  : "border-slate-200 bg-slate-100 text-slate-600 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300"
              }`}
            >
              <Activity className="h-3.5 w-3.5" aria-hidden="true" />
              <span className="hidden sm:inline">
                {apiStatus === "online"
                  ? "API Connected"
                  : apiStatus === "offline"
                  ? "API Unavailable"
                  : "Checking API..."}
              </span>
              <span className="sm:hidden">
                {apiStatus === "online"
                  ? "Online"
                  : apiStatus === "offline"
                  ? "Offline"
                  : "..."}
              </span>
            </div>

            <button
              type="button"
              onClick={handleToggleTheme}
              aria-label={isDark ? "Switch to light theme" : "Switch to dark theme"}
              className="inline-flex min-h-[40px] min-w-[40px] items-center justify-center rounded-xl border border-slate-200 bg-white text-slate-600 transition-colors hover:bg-forest-50 hover:text-forest-900 dark:border-slate-700 dark:bg-navy-800 dark:text-slate-300 dark:hover:bg-navy-700 dark:hover:text-white"
            >
              {isDark ? (
                <Sun className="h-4 w-4 text-amber-400" aria-hidden="true" />
              ) : (
                <Moon className="h-4 w-4 text-forest-900" aria-hidden="true" />
              )}
            </button>
          </div>
        </header>

        <main
          id="main-content"
          tabIndex={-1}
          className="mx-auto w-full max-w-7xl flex-1 space-y-5 p-4 focus:outline-none sm:p-6"
        >
          <PrototypeDisclaimerBanner />
          {children}
        </main>
      </div>
    </div>
  );
}
