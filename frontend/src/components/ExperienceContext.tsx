"use client";

import React, { createContext, useContext, useEffect, useState } from "react";
import type {
  ExperienceViewMode,
  SupportedLanguage,
} from "@/lib/glossary-data";

export interface ActivePageContext {
  route: string;
  title: string;
  summary: string;
}

interface ExperienceContextValue {
  viewMode: ExperienceViewMode;
  setViewMode: (mode: ExperienceViewMode) => void;
  language: SupportedLanguage;
  setLanguage: (lang: SupportedLanguage) => void;
  onboardingOpen: boolean;
  openOnboarding: () => void;
  closeOnboarding: (markSeen?: boolean) => void;
  glossaryOpen: boolean;
  openGlossary: () => void;
  closeGlossary: () => void;
  activePageContext: ActivePageContext | null;
  setActivePageContext: (ctx: ActivePageContext | null) => void;
}

const ExperienceContext = createContext<ExperienceContextValue | null>(null);

const VIEW_STORAGE_KEY = "cg-experience-view";
const LANG_STORAGE_KEY = "cg-experience-lang";
const ONBOARDING_STORAGE_KEY = "cg-onboarding-seen";

export function ExperienceProvider({
  children,
}: {
  children: React.ReactNode;
}) {
  const [viewMode, setViewModeState] = useState<ExperienceViewMode>("simple");
  const [language, setLanguageState] = useState<SupportedLanguage>("en");
  const [onboardingOpen, setOnboardingOpen] = useState(false);
  const [glossaryOpen, setGlossaryOpen] = useState(false);
  const [activePageContext, setActivePageContext] =
    useState<ActivePageContext | null>(null);

  useEffect(() => {
    try {
      const savedView = localStorage.getItem(VIEW_STORAGE_KEY);
      if (
        savedView === "simple" ||
        savedView === "detailed" ||
        savedView === "advanced"
      ) {
        setViewModeState(savedView);
      }

      const savedLang = localStorage.getItem(LANG_STORAGE_KEY);
      if (savedLang === "en" || savedLang === "si" || savedLang === "ta") {
        setLanguageState(savedLang);
      }

      const seenOnboarding = localStorage.getItem(ONBOARDING_STORAGE_KEY);
      if (!seenOnboarding) {
        setOnboardingOpen(true);
      }
    } catch {
      // Ignore storage errors
    }
  }, []);

  const setViewMode = (mode: ExperienceViewMode) => {
    setViewModeState(mode);
    try {
      localStorage.setItem(VIEW_STORAGE_KEY, mode);
    } catch {
      // ignore
    }
  };

  const setLanguage = (lang: SupportedLanguage) => {
    setLanguageState(lang);
    try {
      localStorage.setItem(LANG_STORAGE_KEY, lang);
    } catch {
      // ignore
    }
  };

  const openOnboarding = () => setOnboardingOpen(true);

  const closeOnboarding = (markSeen = true) => {
    setOnboardingOpen(false);
    if (markSeen) {
      try {
        localStorage.setItem(ONBOARDING_STORAGE_KEY, "true");
      } catch {
        // ignore
      }
    }
  };

  const openGlossary = () => setGlossaryOpen(true);
  const closeGlossary = () => setGlossaryOpen(false);

  return (
    <ExperienceContext.Provider
      value={{
        viewMode,
        setViewMode,
        language,
        setLanguage,
        onboardingOpen,
        openOnboarding,
        closeOnboarding,
        glossaryOpen,
        openGlossary,
        closeGlossary,
        activePageContext,
        setActivePageContext,
      }}
    >
      {children}
    </ExperienceContext.Provider>
  );
}

export function useExperience(): ExperienceContextValue {
  const ctx = useContext(ExperienceContext);
  if (!ctx) {
    throw new Error("useExperience must be used inside ExperienceProvider");
  }
  return ctx;
}
