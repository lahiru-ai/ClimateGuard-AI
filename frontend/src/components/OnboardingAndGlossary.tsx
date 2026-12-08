"use client";

import React, { useEffect, useId, useMemo, useRef, useState } from "react";
import Link from "next/link";
import {
  ArrowLeft,
  ArrowRight,
  BookOpen,
  Bot,
  Compass,
  Route,
  Search,
  ShieldAlert,
  Sparkles,
  X,
} from "lucide-react";
import {
  GLOSSARY_ENTRIES,
  type GlossaryEntry,
  type SupportedLanguage,
} from "@/lib/glossary-data";
import { useExperience } from "@/components/ExperienceContext";

const ONBOARDING_STEPS = [
  {
    title: "Welcome to ClimateGuard AI",
    icon: Sparkles,
    summary:
      "ClimateGuard AI helps you understand Sri Lanka's weather forecasts, rainfall patterns, and flood/landslide risks in plain language.",
    tip: "Start in Simple View for clear everyday explanations, or switch to Detailed or Advanced View anytime from the top bar.",
    href: "/",
    linkLabel: "Go to Overview",
  },
  {
    title: "Explore Live Weather & 3D Scenes",
    icon: Compass,
    summary:
      "Search any Sri Lankan town or click on the map in Weather Explorer to see live 3D weather animations, hourly cards, and multi-day outlooks.",
    tip: "Hover or tap any (?) icon next to a weather term for an instant plain-English explanation.",
    href: "/weather-explorer",
    linkLabel: "Open Weather Explorer",
  },
  {
    title: "Understand Climate & Hazard Risks",
    icon: ShieldAlert,
    summary:
      "Flood and Landslide Assessments show separate risk indicators, evidence quality, and official DMC/NBRO warnings — never hiding uncertainty.",
    tip: "Prototype risk scores are for awareness only. Always follow official DMC (117), NBRO, and Met Department directives.",
    href: "/flood-assessment",
    linkLabel: "View Flood Assessment",
  },
  {
    title: "Plan Weather-Safe Journeys",
    icon: Route,
    summary:
      "Enter your origin and destination in Journey Weather to see forecasted rain, wind, and temperature along your route at your estimated arrival times.",
    tip: "Use the 'What should I know before travelling?' AI button for a quick pre-trip summary.",
    href: "/journey-weather",
    linkLabel: "Plan a Journey",
  },
  {
    title: "Ask the Trilingual AI Assistant",
    icon: Bot,
    summary:
      "Click 'Explain' buttons on any forecast, chart, or warning — or chat directly in English, සිංහල, or தமிழ்.",
    tip: "The AI uses your actual displayed data and never invents measurements or warnings.",
    href: "/assistant",
    linkLabel: "Open AI Assistant",
  },
];

export function OnboardingModal() {
  const { onboardingOpen, closeOnboarding } = useExperience();
  const [step, setStep] = useState(0);
  const dialogRef = useRef<HTMLDialogElement>(null);
  const titleId = useId();

  useEffect(() => {
    const dlg = dialogRef.current;
    if (!dlg) return;
    if (onboardingOpen && !dlg.open) {
      setStep(0);
      dlg.showModal();
    } else if (!onboardingOpen && dlg.open) {
      dlg.close();
    }
  }, [onboardingOpen]);

  const current = ONBOARDING_STEPS[step];
  const Icon = current.icon;

  return (
    <dialog
      ref={dialogRef}
      aria-labelledby={titleId}
      onCancel={(e) => {
        e.preventDefault();
        closeOnboarding(true);
      }}
      className="cg-dialog w-full max-w-lg rounded-3xl border border-slate-200 bg-white p-6 text-slate-900 shadow-2xl dark:border-borderblue dark:bg-navy-800 dark:text-ink-primary"
    >
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <div className="flex h-10 w-10 items-center justify-center rounded-2xl bg-ocean-500/15 text-ocean-600 dark:text-skytech-400">
            <Icon className="h-5 w-5" aria-hidden="true" />
          </div>
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-wider text-ocean-600 dark:text-skytech-400">
              Quick Guide · Step {step + 1} of {ONBOARDING_STEPS.length}
            </p>
            <h2 id={titleId} className="text-base font-bold tracking-tight">
              {current.title}
            </h2>
          </div>
        </div>
        <button
          type="button"
          onClick={() => closeOnboarding(true)}
          aria-label="Skip quick guide"
          className="inline-flex h-8 w-8 items-center justify-center rounded-xl text-slate-400 hover:bg-slate-100 hover:text-slate-700 dark:hover:bg-navy-700 dark:hover:text-white"
        >
          <X className="h-4 w-4" aria-hidden="true" />
        </button>
      </div>

      <p className="mt-4 text-xs leading-relaxed text-slate-600 dark:text-ink-secondary sm:text-sm">
        {current.summary}
      </p>

      <div className="mt-4 rounded-2xl border border-ocean-200/70 bg-ocean-50/70 p-3.5 text-xs leading-relaxed text-ocean-900 dark:border-borderblue dark:bg-navy-900/80 dark:text-skytech-300">
        <strong>Tip:</strong> {current.tip}
      </div>

      {/* Step Dots */}
      <div className="mt-5 flex items-center justify-center gap-1.5" aria-hidden="true">
        {ONBOARDING_STEPS.map((_, idx) => (
          <span
            key={idx}
            className={`h-1.5 rounded-full transition-all ${
              idx === step
                ? "w-6 bg-ocean-500 dark:bg-skytech-400"
                : "w-1.5 bg-slate-300 dark:bg-navy-700"
            }`}
          />
        ))}
      </div>

      <div className="mt-5 flex flex-wrap items-center justify-between gap-2 border-t border-slate-200 pt-4 dark:border-borderblue">
        <button
          type="button"
          onClick={() => closeOnboarding(true)}
          className="min-h-[36px] rounded-xl px-3 py-1.5 text-xs font-semibold text-slate-500 hover:bg-slate-100 hover:text-slate-800 dark:text-ink-secondary dark:hover:bg-navy-700 dark:hover:text-white"
        >
          Skip Tour
        </button>

        <div className="flex items-center gap-2">
          {step > 0 && (
            <button
              type="button"
              onClick={() => setStep((s) => s - 1)}
              className="inline-flex min-h-[36px] items-center gap-1 rounded-xl border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 dark:border-borderblue dark:bg-navy-900 dark:text-ink-primary dark:hover:bg-navy-700"
            >
              <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Back</span>
            </button>
          )}

          <Link
            href={current.href}
            onClick={() => closeOnboarding(true)}
            className="inline-flex min-h-[36px] items-center rounded-xl border border-ocean-300 bg-ocean-50 px-3 py-1.5 text-xs font-semibold text-ocean-700 hover:bg-ocean-100 dark:border-skytech-500/40 dark:bg-ocean-500/15 dark:text-skytech-300"
          >
            {current.linkLabel}
          </Link>

          {step < ONBOARDING_STEPS.length - 1 ? (
            <button
              type="button"
              onClick={() => setStep((s) => s + 1)}
              className="inline-flex min-h-[36px] items-center gap-1 rounded-xl bg-ocean-500 px-4 py-1.5 text-xs font-semibold text-white hover:bg-skytech-500"
            >
              <span>Next</span>
              <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
            </button>
          ) : (
            <button
              type="button"
              onClick={() => closeOnboarding(true)}
              className="inline-flex min-h-[36px] items-center rounded-xl bg-ocean-500 px-4 py-1.5 text-xs font-semibold text-white hover:bg-skytech-500"
            >
              Get Started
            </button>
          )}
        </div>
      </div>
    </dialog>
  );
}

export function GlossaryModal() {
  const { glossaryOpen, closeGlossary, language, setLanguage } = useExperience();
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState<string>("All");
  const dialogRef = useRef<HTMLDialogElement>(null);
  const titleId = useId();
  const searchId = useId();

  useEffect(() => {
    const dlg = dialogRef.current;
    if (!dlg) return;
    if (glossaryOpen && !dlg.open) {
      dlg.showModal();
    } else if (!glossaryOpen && dlg.open) {
      dlg.close();
    }
  }, [glossaryOpen]);

  const categories = ["All", "Weather", "Rainfall & Hydro", "Hazard & Risk", "Data & AI"];

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return GLOSSARY_ENTRIES.filter((entry: GlossaryEntry) => {
      if (category !== "All" && entry.category !== category) return false;
      if (!q) return true;
      return (
        entry.term.en.toLowerCase().includes(q) ||
        entry.term.si.toLowerCase().includes(q) ||
        entry.term.ta.toLowerCase().includes(q) ||
        entry.plainSummary[language].toLowerCase().includes(q) ||
        entry.detail[language].toLowerCase().includes(q)
      );
    });
  }, [query, category, language]);

  return (
    <dialog
      ref={dialogRef}
      aria-labelledby={titleId}
      onCancel={(e) => {
        e.preventDefault();
        closeGlossary();
      }}
      className="cg-dialog w-full max-w-2xl rounded-3xl border border-slate-200 bg-white p-5 text-slate-900 shadow-2xl dark:border-borderblue dark:bg-navy-800 dark:text-ink-primary sm:p-6"
    >
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-ocean-500/15 text-ocean-600 dark:text-skytech-400">
            <BookOpen className="h-5 w-5" aria-hidden="true" />
          </div>
          <div>
            <h2 id={titleId} className="text-base font-bold tracking-tight">
              Climate &amp; Weather Glossary
            </h2>
            <p className="text-xs text-slate-500 dark:text-ink-secondary">
              Plain-language definitions in English, සිංහල, and தமிழ்
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={closeGlossary}
          aria-label="Close glossary"
          className="inline-flex h-8 w-8 items-center justify-center rounded-xl text-slate-400 hover:bg-slate-100 hover:text-slate-700 dark:hover:bg-navy-700 dark:hover:text-white"
        >
          <X className="h-4 w-4" aria-hidden="true" />
        </button>
      </div>

      {/* Search & Language Bar */}
      <div className="mt-4 flex flex-col gap-3 sm:flex-row sm:items-center">
        <div className="relative flex-1">
          <label htmlFor={searchId} className="visually-hidden">
            Search glossary terms
          </label>
          <Search
            className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400"
            aria-hidden="true"
          />
          <input
            id={searchId}
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search terms (e.g. humidity, TWI, rainfall, uncertainty)..."
            className="min-h-[38px] w-full rounded-xl border border-slate-300 bg-softbg py-1.5 pl-9 pr-3 text-xs text-slate-900 placeholder-slate-400 focus:border-ocean-500 focus:bg-white focus:outline-none dark:border-borderblue dark:bg-navy-900 dark:text-white"
          />
        </div>

        <div
          role="group"
          aria-label="Glossary language"
          className="inline-flex rounded-xl border border-slate-200 bg-softbg p-1 dark:border-borderblue dark:bg-navy-900"
        >
          {(
            [
              { code: "en", label: "EN" },
              { code: "si", label: "සිං" },
              { code: "ta", label: "தமி" },
            ] as Array<{ code: SupportedLanguage; label: string }>
          ).map((item) => (
            <button
              key={item.code}
              type="button"
              onClick={() => setLanguage(item.code)}
              aria-pressed={language === item.code}
              className={`min-h-[28px] rounded-lg px-2.5 text-xs font-semibold transition-colors ${
                language === item.code
                  ? "bg-ocean-500 text-white"
                  : "text-slate-600 hover:text-slate-900 dark:text-ink-secondary dark:hover:text-white"
              }`}
            >
              {item.label}
            </button>
          ))}
        </div>
      </div>

      {/* Category Filter */}
      <div className="mt-3 flex flex-wrap gap-1.5">
        {categories.map((cat) => (
          <button
            key={cat}
            type="button"
            onClick={() => setCategory(cat)}
            aria-pressed={category === cat}
            className={`rounded-full border px-2.5 py-1 text-[11px] font-semibold transition-colors ${
              category === cat
                ? "border-ocean-500 bg-ocean-500/15 text-ocean-700 dark:border-skytech-400 dark:text-skytech-300"
                : "border-slate-200 bg-softbg text-slate-600 hover:text-slate-900 dark:border-borderblue dark:bg-navy-900 dark:text-ink-secondary"
            }`}
          >
            {cat}
          </button>
        ))}
      </div>

      {/* Entries List */}
      <div className="mt-4 max-h-[55vh] space-y-2.5 overflow-y-auto pr-1">
        {filtered.length === 0 ? (
          <p className="py-8 text-center text-xs text-slate-500 dark:text-ink-secondary">
            No glossary terms matched &ldquo;{query}&rdquo;.
          </p>
        ) : (
          filtered.map((entry) => (
            <div
              key={entry.id}
              className="rounded-2xl border border-slate-200/90 bg-softbg/70 p-3.5 dark:border-borderblue dark:bg-navy-900/80"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-xs font-bold text-slate-900 dark:text-white sm:text-sm">
                  {entry.term[language]}
                  {language !== "en" && (
                    <span className="ml-1.5 font-normal text-slate-500 dark:text-ink-secondary">
                      ({entry.term.en})
                    </span>
                  )}
                </h3>
                <span className="rounded-full bg-ocean-500/10 px-2 py-0.5 text-[10px] font-semibold text-ocean-600 dark:text-skytech-300">
                  {entry.category}
                </span>
              </div>
              <p className="mt-1 text-xs font-medium text-ocean-700 dark:text-skytech-300">
                {entry.plainSummary[language]}
              </p>
              <p className="mt-1 text-[11px] leading-relaxed text-slate-600 dark:text-ink-secondary">
                {entry.detail[language]}
              </p>
            </div>
          ))
        )}
      </div>
    </dialog>
  );
}
