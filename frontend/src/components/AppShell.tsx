"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Activity,
  Bell,
  BellRing,
  BookOpen,
  Bot,
  ChevronRight,
  CloudRain,
  Compass,
  Database,
  Droplets,
  HelpCircle,
  Info,
  LayoutDashboard,
  Map,
  Menu,
  Moon,
  Mountain,
  PanelLeftClose,
  PanelLeftOpen,
  Route,
  ShieldCheck,
  Sun,
  X,
} from "lucide-react";
import { climateGuardApi } from "@/lib/api-client";
import type { HealthResponse } from "@/lib/types";
import { PrototypeDisclaimerBanner } from "./StatusPrimitives";
import {
  ExperienceProvider,
  useExperience,
} from "@/components/ExperienceContext";
import {
  GlossaryModal,
  OnboardingModal,
} from "@/components/OnboardingAndGlossary";
import {
  VIEW_MODE_LABELS,
  type ExperienceViewMode,
} from "@/lib/glossary-data";

interface NavItem {
  label: string;
  href: string;
  icon: React.ComponentType<{ className?: string }>;
  category: string;
  badge?: string;
  description: string;
}

const NAV_GROUPS: { title: string; items: NavItem[] }[] = [
  {
    title: "Intelligence",
    items: [
      {
        label: "Overview",
        href: "/",
        icon: LayoutDashboard,
        category: "Intelligence",
        description: "Platform summary and live weather monitoring",
      },
      {
        label: "Risk Map",
        href: "/risk-map",
        icon: Map,
        category: "Intelligence",
        description: "Interactive Sri Lanka GIS & hazard map",
      },
      {
        label: "AI Assistant",
        href: "/assistant",
        icon: Bot,
        category: "Intelligence",
        badge: "EN/SI/TA",
        description: "Multilingual climate & hazard Q&A",
      },
    ],
  },
  {
    title: "Weather & Routing",
    items: [
      {
        label: "Weather Explorer",
        href: "/weather-explorer",
        icon: Compass,
        category: "Weather & Routing",
        description: "Live hourly & multi-day forecasts across Sri Lanka",
      },
      {
        label: "Journey Weather",
        href: "/journey-weather",
        icon: Route,
        category: "Weather & Routing",
        description: "Route-aware weather & travel risk timeline",
      },
      {
        label: "Rainfall Analytics",
        href: "/rainfall-analytics",
        icon: CloudRain,
        category: "Weather & Routing",
        description: "Historical precipitation archives & baselines",
      },
    ],
  },
  {
    title: "Hazard Assessment",
    items: [
      {
        label: "Flood Assessment",
        href: "/flood-assessment",
        icon: Droplets,
        category: "Hazard Assessment",
        description: "Explainable flood indicator analysis",
      },
      {
        label: "Landslide Assessment",
        href: "/landslide-assessment",
        icon: Mountain,
        category: "Hazard Assessment",
        description: "Slope & NBRO threshold reference assessment",
      },
    ],
  },
  {
    title: "Alerts & System",
    items: [
      {
        label: "Warning Centre",
        href: "/warning-centre",
        icon: BellRing,
        category: "Alerts & System",
        description: "Official DMC, NBRO & Met bulletins",
      },
      {
        label: "Notifications",
        href: "/notifications",
        icon: Bell,
        category: "Alerts & System",
        description: "Custom alert subscriptions & delivery log",
      },
      {
        label: "Data Sources",
        href: "/data-sources",
        icon: Database,
        category: "Alerts & System",
        description: "Dataset provenance & availability registry",
      },
      {
        label: "About ClimateGuard AI",
        href: "/about",
        icon: Info,
        category: "Alerts & System",
        description: "Architecture, scope & safety principles",
      },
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
  return (
    <ExperienceProvider>
      <AppShellInner>{children}</AppShellInner>
      <OnboardingModal />
      <GlossaryModal />
    </ExperienceProvider>
  );
}

function AppShellInner({ children }: { children: React.ReactNode }) {
  const {
    viewMode,
    setViewMode,
    language,
    setLanguage,
    openGlossary,
    openOnboarding,
  } = useExperience();
  const pathname = usePathname();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [isDark, setIsDark] = useState(false);
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [apiStatus, setApiStatus] = useState<"checking" | "online" | "offline">(
    "checking"
  );
  const [activeAlertCount, setActiveAlertCount] = useState<number>(0);

  useEffect(() => {
    try {
      const savedCollapsed = localStorage.getItem("cg-sidebar-collapsed");
      if (savedCollapsed === "true") {
        setSidebarCollapsed(true);
      }
    } catch {
      // ignore storage errors
    }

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

  useEffect(() => {
    if (!sidebarOpen) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setSidebarOpen(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [sidebarOpen]);

  const handleToggleCollapse = () => {
    setSidebarCollapsed((prev) => {
      const next = !prev;
      try {
        localStorage.setItem("cg-sidebar-collapsed", String(next));
      } catch {
        // ignore
      }
      return next;
    });
  };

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

    climateGuardApi
      .getWarningsSummary()
      .then((sum) => {
        if (!active) return;
        setActiveAlertCount(sum.status_counts?.active ?? 0);
      })
      .catch(() => {
        // non-blocking
      });

    return () => {
      active = false;
    };
  }, []);

  const currentNav =
    ALL_NAV_ITEMS.find((item) => item.href === pathname) || ALL_NAV_ITEMS[0];

  return (
    <div className="flex min-h-[100dvh] bg-softbg text-slate-900 dark:bg-darkbg dark:text-ink-primary">
      <a href="#main-content" className="skip-link visually-hidden">
        Skip to main content
      </a>

      {/* Mobile backdrop */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-30 bg-black/60 backdrop-blur-[2px] lg:hidden"
          onClick={() => setSidebarOpen(false)}
          aria-hidden="true"
        />
      )}

      {/* Sidebar */}
      <aside
        aria-label="Sidebar"
        className={`fixed inset-y-0 left-0 z-40 flex flex-col border-r border-slate-200/90 bg-white transition-[transform,width] duration-200 dark:border-borderblue dark:bg-navy-900 lg:sticky lg:top-0 lg:h-[100dvh] lg:shrink-0 lg:translate-x-0 ${
          sidebarOpen ? "translate-x-0 shadow-2xl" : "-translate-x-full"
        } ${sidebarCollapsed ? "lg:w-[76px]" : "w-64"}`}
      >
        <div
          className={`flex h-16 items-center border-b border-slate-200/80 px-3.5 dark:border-borderblue ${
            sidebarCollapsed ? "lg:justify-center" : "justify-between"
          }`}
        >
          <Link
            href="/"
            className="flex items-center gap-2.5 rounded-xl p-1 transition-opacity hover:opacity-90"
            title="ClimateGuard AI Overview"
          >
            <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-ocean-500 via-skytech-500 to-skytech-400 text-white shadow-glow-blue">
              <ShieldCheck className="h-5 w-5" aria-hidden="true" />
            </div>
            <div className={sidebarCollapsed ? "lg:hidden" : ""}>
              <p className="text-sm font-bold tracking-tight text-slate-900 dark:text-ink-primary">
                ClimateGuard AI
              </p>
              <p className="text-[11px] font-medium text-ocean-500 dark:text-skytech-400">
                Climate Intelligence
              </p>
            </div>
          </Link>

          <button
            type="button"
            onClick={() => setSidebarOpen(false)}
            className="inline-flex min-h-[40px] min-w-[40px] items-center justify-center rounded-lg text-slate-500 hover:bg-slate-100 dark:text-ink-secondary dark:hover:bg-navy-800 lg:hidden"
            aria-label="Close navigation menu"
          >
            <X className="h-5 w-5" aria-hidden="true" />
          </button>
        </div>

        <nav
          aria-label="Primary"
          className="flex-1 space-y-5 overflow-y-auto px-2.5 py-4"
        >
          {NAV_GROUPS.map((group) => (
            <div key={group.title}>
              <p
                className={`mb-1.5 px-3 text-[10px] font-bold uppercase tracking-wider text-slate-400 dark:text-slate-500 ${
                  sidebarCollapsed ? "lg:sr-only" : ""
                }`}
              >
                {group.title}
              </p>
              <ul className="space-y-1">
                {group.items.map((item) => {
                  const Icon = item.icon;
                  const isActive = pathname === item.href;

                  return (
                    <li key={item.href}>
                      <Link
                        href={item.href}
                        onClick={() => setSidebarOpen(false)}
                        aria-current={isActive ? "page" : undefined}
                        title={
                          sidebarCollapsed
                            ? `${item.label} — ${item.description}`
                            : item.description
                        }
                        className={`group relative flex min-h-[40px] items-center rounded-xl px-3 py-2 text-xs font-medium transition-all duration-150 ${
                          sidebarCollapsed
                            ? "lg:justify-center lg:px-0"
                            : "justify-between"
                        } ${
                          isActive
                            ? "bg-ocean-500 text-white shadow-sm dark:bg-ocean-500/20 dark:text-skytech-300 dark:ring-1 dark:ring-skytech-500/40"
                            : "text-slate-600 hover:bg-ocean-50 hover:text-ocean-700 dark:text-ink-secondary dark:hover:bg-navy-800 dark:hover:text-ink-primary"
                        }`}
                      >
                        {isActive && (
                          <span
                            aria-hidden="true"
                            className="absolute left-0 top-2 bottom-2 w-1 rounded-r-full bg-skytech-400"
                          />
                        )}
                        <span className="flex items-center gap-2.5">
                          <Icon
                            className={`h-4 w-4 shrink-0 transition-transform duration-150 group-hover:scale-110 ${
                              isActive
                                ? "text-white dark:text-skytech-400"
                                : "text-slate-400 group-hover:text-ocean-500 dark:text-ink-secondary dark:group-hover:text-skytech-400"
                            }`}
                            aria-hidden="true"
                          />
                          <span className={sidebarCollapsed ? "lg:hidden" : ""}>
                            {item.label}
                          </span>
                        </span>
                        {item.badge && (
                          <span
                            className={`rounded-md px-1.5 py-0.5 text-[10px] font-semibold ${
                              sidebarCollapsed ? "lg:hidden" : ""
                            } ${
                              isActive
                                ? "bg-white/15 text-white dark:bg-skytech-500/20 dark:text-skytech-300"
                                : "bg-slate-100 text-slate-600 dark:bg-navy-800 dark:text-ink-secondary"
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

        <div className="border-t border-slate-200/80 bg-softbg/70 p-3 dark:border-slate-800/80 dark:bg-navy-950/60">
          {!sidebarCollapsed && (
            <div className="mb-2.5 px-1 text-[11px] text-slate-500 dark:text-ink-secondary">
              <p className="font-semibold text-slate-800 dark:text-ink-primary">
                Geographic Scope
              </p>
              <p className="mt-0.5">Sri Lanka (Kalu Ganga Basin Focus)</p>
              <p className="mt-1 font-mono text-[10px] opacity-80">
                {health ? `API v${health.application_version}` : "API version unknown"}
              </p>
            </div>
          )}
          <button
            type="button"
            onClick={handleToggleCollapse}
            aria-expanded={!sidebarCollapsed}
            aria-label={sidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"}
            title={sidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"}
            className={`hidden min-h-[36px] w-full items-center gap-2 rounded-xl border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-600 transition-colors hover:bg-slate-50 hover:text-slate-900 dark:border-slate-800 dark:bg-navy-800 dark:text-ink-secondary dark:hover:bg-navy-700 dark:hover:text-white lg:flex ${
              sidebarCollapsed ? "justify-center px-0" : "justify-between"
            }`}
          >
            {!sidebarCollapsed && <span>Collapse Sidebar</span>}
            {sidebarCollapsed ? (
              <PanelLeftOpen className="h-4 w-4" aria-hidden="true" />
            ) : (
              <PanelLeftClose className="h-4 w-4" aria-hidden="true" />
            )}
          </button>
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-20 flex h-16 items-center justify-between border-b border-slate-200/80 bg-white/90 px-4 backdrop-blur-md dark:border-slate-800/80 dark:bg-navy-900/90 sm:px-6">
          <div className="flex min-w-0 items-center gap-3">
            <button
              type="button"
              onClick={() => setSidebarOpen(true)}
              className="inline-flex min-h-[40px] min-w-[40px] items-center justify-center rounded-xl text-slate-600 hover:bg-slate-100 dark:text-ink-secondary dark:hover:bg-navy-800 lg:hidden"
              aria-label="Open navigation menu"
            >
              <Menu className="h-5 w-5" aria-hidden="true" />
            </button>
            <div className="min-w-0">
              <div className="hidden items-center gap-1 text-[11px] font-medium text-slate-400 dark:text-ink-secondary sm:flex">
                <Link href="/" className="hover:text-climate-500">
                  ClimateGuard
                </Link>
                <ChevronRight className="h-3 w-3" aria-hidden="true" />
                <span>{currentNav.category}</span>
                <ChevronRight className="h-3 w-3" aria-hidden="true" />
                <span className="text-slate-600 dark:text-ink-primary">
                  {currentNav.label}
                </span>
              </div>
              <h1 className="truncate text-base font-bold tracking-tight text-slate-900 dark:text-white">
                {currentNav.label}
              </h1>
            </div>
          </div>

          <div className="flex items-center gap-1.5 sm:gap-2">
            {/* Progressive Disclosure View Switcher */}
            <div
              role="group"
              aria-label="Information detail level"
              className="hidden items-center rounded-xl border border-slate-200 bg-softbg p-0.5 dark:border-borderblue dark:bg-navy-950 md:inline-flex"
            >
              {(["simple", "detailed", "advanced"] as ExperienceViewMode[]).map(
                (mode) => {
                  const active = viewMode === mode;
                  return (
                    <button
                      key={mode}
                      type="button"
                      onClick={() => setViewMode(mode)}
                      aria-pressed={active}
                      title={VIEW_MODE_LABELS[mode].description[language]}
                      className={`min-h-[30px] rounded-lg px-2.5 py-1 text-[11px] font-semibold transition-colors ${
                        active
                          ? "bg-ocean-500 text-white shadow-sm"
                          : "text-slate-600 hover:text-slate-900 dark:text-ink-secondary dark:hover:text-white"
                      }`}
                    >
                      {VIEW_MODE_LABELS[mode].label[language]}
                    </button>
                  );
                }
              )}
            </div>

            <button
              type="button"
              onClick={openGlossary}
              aria-label="Open climate and weather glossary"
              title="Climate & Weather Glossary (EN / සිං / தமி)"
              className="inline-flex min-h-[38px] items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-2.5 text-xs font-semibold text-slate-600 transition-colors hover:bg-slate-50 hover:text-slate-900 dark:border-borderblue dark:bg-navy-800 dark:text-ink-secondary dark:hover:bg-navy-700 dark:hover:text-white"
            >
              <BookOpen className="h-4 w-4 text-ocean-500 dark:text-skytech-400" aria-hidden="true" />
              <span className="hidden xl:inline">Glossary</span>
            </button>

            <button
              type="button"
              onClick={openOnboarding}
              aria-label="Open quick start guide"
              title="Quick Start Guide"
              className="inline-flex min-h-[38px] min-w-[38px] items-center justify-center rounded-xl border border-slate-200 bg-white text-slate-600 transition-colors hover:bg-slate-50 hover:text-slate-900 dark:border-borderblue dark:bg-navy-800 dark:text-ink-secondary dark:hover:bg-navy-700 dark:hover:text-white"
            >
              <HelpCircle className="h-4 w-4" aria-hidden="true" />
            </button>

            <label className="sr-only" htmlFor="cg-global-lang">
              Language
            </label>
            <select
              id="cg-global-lang"
              value={language}
              onChange={(e) =>
                setLanguage(e.target.value as "en" | "si" | "ta")
              }
              title="Select language (English / Sinhala / Tamil)"
              className="min-h-[38px] rounded-xl border border-slate-200 bg-white px-2 text-xs font-semibold text-slate-700 transition-colors hover:bg-slate-50 dark:border-borderblue dark:bg-navy-800 dark:text-ink-primary"
            >
              <option value="en">EN</option>
              <option value="si">සිං</option>
              <option value="ta">தமி</option>
            </select>

            <div
              className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs font-medium ${
                apiStatus === "online"
                  ? "border-emerald-200 bg-emerald-50 text-emerald-800 dark:border-emerald-800/70 dark:bg-emerald-950/50 dark:text-emerald-300"
                  : apiStatus === "offline"
                  ? "border-rose-200 bg-rose-50 text-rose-800 dark:border-rose-800/70 dark:bg-rose-950/50 dark:text-rose-300"
                  : "border-slate-200 bg-slate-100 text-slate-600 dark:border-slate-700 dark:bg-navy-800 dark:text-ink-secondary"
              }`}
              title={
                apiStatus === "online"
                  ? "FastAPI backend connected"
                  : apiStatus === "offline"
                  ? "FastAPI backend unreachable"
                  : "Checking backend connection"
              }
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

            <Link
              href="/notifications"
              aria-label={
                activeAlertCount > 0
                  ? `Notifications and alerts (${activeAlertCount} active warnings)`
                  : "Notifications and alerts"
              }
              title="Notifications & Alert Subscriptions"
              className="relative inline-flex min-h-[40px] min-w-[40px] items-center justify-center rounded-xl border border-slate-200 bg-white text-slate-600 transition-colors hover:bg-slate-50 hover:text-slate-900 dark:border-slate-700 dark:bg-navy-800 dark:text-ink-secondary dark:hover:bg-navy-700 dark:hover:text-white"
            >
              <Bell className="h-4 w-4" aria-hidden="true" />
              {activeAlertCount > 0 && (
                <span
                  aria-hidden="true"
                  className="absolute right-2 top-2 h-2 w-2 rounded-full bg-warn ring-2 ring-white dark:ring-navy-800"
                />
              )}
            </Link>

            <button
              type="button"
              onClick={handleToggleTheme}
              aria-label={isDark ? "Switch to light theme" : "Switch to dark theme"}
              title={isDark ? "Switch to light theme" : "Switch to dark theme"}
              className="inline-flex min-h-[40px] min-w-[40px] items-center justify-center rounded-xl border border-slate-200 bg-white text-slate-600 transition-colors hover:bg-slate-50 hover:text-slate-900 dark:border-slate-700 dark:bg-navy-800 dark:text-ink-secondary dark:hover:bg-navy-700 dark:hover:text-white"
            >
              {isDark ? (
                <Sun className="h-4 w-4 text-warn" aria-hidden="true" />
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
          {/* Mobile View Mode Switcher */}
          <div className="flex items-center justify-between gap-2 rounded-2xl border border-slate-200/80 bg-white px-3 py-2 text-xs dark:border-borderblue dark:bg-navy-800 md:hidden">
            <span className="font-semibold text-slate-600 dark:text-ink-secondary">
              Detail Level:
            </span>
            <div
              role="group"
              aria-label="Mobile information detail level"
              className="inline-flex rounded-xl border border-slate-200 bg-softbg p-0.5 dark:border-borderblue dark:bg-navy-950"
            >
              {(["simple", "detailed", "advanced"] as ExperienceViewMode[]).map(
                (mode) => {
                  const active = viewMode === mode;
                  return (
                    <button
                      key={mode}
                      type="button"
                      onClick={() => setViewMode(mode)}
                      aria-pressed={active}
                      className={`min-h-[28px] rounded-lg px-2.5 py-0.5 text-[11px] font-semibold transition-colors ${
                        active
                          ? "bg-ocean-500 text-white shadow-sm"
                          : "text-slate-600 dark:text-ink-secondary"
                      }`}
                    >
                      {VIEW_MODE_LABELS[mode].label[language]}
                    </button>
                  );
                }
              )}
            </div>
          </div>
          <PrototypeDisclaimerBanner />
          {children}
        </main>
      </div>
    </div>
  );
}
