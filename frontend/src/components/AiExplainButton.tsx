"use client";

import React, { useEffect, useId, useRef, useState } from "react";
import Link from "next/link";
import { Bot, Loader2, RefreshCw, Sparkles, X } from "lucide-react";
import { ApiClientError, climateGuardApi } from "@/lib/api-client";
import type { AssistantChatResponse } from "@/lib/types";
import { useExperience } from "@/components/ExperienceContext";

export interface AiExplainButtonProps {
  label: string;
  questionPrompt: string;
  contextSummary: string;
  variant?: "primary" | "subtle";
  className?: string;
}

export function AiExplainButton({
  label,
  questionPrompt,
  contextSummary,
  variant = "subtle",
  className = "",
}: AiExplainButtonProps) {
  const { language } = useExperience();
  const [open, setOpen] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [response, setResponse] = useState<AssistantChatResponse | null>(null);
  const dialogRef = useRef<HTMLDialogElement>(null);
  const titleId = useId();

  useEffect(() => {
    const dlg = dialogRef.current;
    if (!dlg) return;
    if (open && !dlg.open) {
      dlg.showModal();
    } else if (!open && dlg.open) {
      dlg.close();
    }
  }, [open]);

  const fetchExplanation = async () => {
    setLoading(true);
    setError(null);
    const fullMessage = `${questionPrompt}\n\nActual displayed application data (do not invent any additional numbers or warnings):\n${contextSummary}`;
    try {
      const res = await climateGuardApi.chatWithAssistant({
        message: fullMessage,
        preferred_language: language,
      });
      setResponse(res);
    } catch (err: unknown) {
      if (err instanceof ApiClientError && !err.isNetworkError) {
        setError(err.message);
      } else {
        setError(
          "The AI Assistant is currently unreachable. You can still inspect the displayed data and open the Glossary for plain-language term definitions."
        );
      }
    } finally {
      setLoading(false);
    }
  };

  const handleOpen = () => {
    setOpen(true);
    void fetchExplanation();
  };

  return (
    <>
      <button
        type="button"
        onClick={handleOpen}
        className={`inline-flex min-h-[34px] items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-semibold transition-all ${
          variant === "primary"
            ? "bg-ocean-500 text-white shadow-sm hover:bg-skytech-500"
            : "border border-ocean-300/80 bg-ocean-50/80 text-ocean-700 hover:bg-ocean-100 dark:border-skytech-500/35 dark:bg-ocean-500/15 dark:text-skytech-300 dark:hover:bg-ocean-500/25"
        } ${className}`}
      >
        <Sparkles className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
        <span>{label}</span>
      </button>

      <dialog
        ref={dialogRef}
        aria-labelledby={titleId}
        onCancel={(e) => {
          e.preventDefault();
          setOpen(false);
        }}
        className="cg-dialog w-full max-w-xl rounded-3xl border border-slate-200 bg-white p-5 text-slate-900 shadow-2xl dark:border-borderblue dark:bg-navy-800 dark:text-ink-primary sm:p-6"
      >
        <div className="flex items-start justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-ocean-500/15 text-ocean-600 dark:text-skytech-400">
              <Bot className="h-5 w-5" aria-hidden="true" />
            </div>
            <div>
              <h3 id={titleId} className="text-sm font-bold tracking-tight">
                {label}
              </h3>
              <p className="text-[11px] text-slate-500 dark:text-ink-secondary">
                AI explanation grounded in your live displayed data
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={() => setOpen(false)}
            aria-label="Close AI explanation"
            className="inline-flex h-8 w-8 items-center justify-center rounded-xl text-slate-400 hover:bg-slate-100 hover:text-slate-700 dark:hover:bg-navy-700 dark:hover:text-white"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>

        {/* Displayed Data Snapshot */}
        <div className="mt-3 rounded-xl border border-slate-200/80 bg-softbg/80 p-3 text-[11px] text-slate-600 dark:border-borderblue dark:bg-navy-900/70 dark:text-ink-secondary">
          <p className="font-semibold text-slate-700 dark:text-ink-primary">
            Data Context Used:
          </p>
          <p className="mt-0.5 line-clamp-3 whitespace-pre-wrap">{contextSummary}</p>
        </div>

        <div className="mt-4 min-h-[120px] rounded-2xl border border-slate-200/90 bg-white p-4 text-xs dark:border-borderblue dark:bg-navy-900">
          {loading ? (
            <div className="flex h-24 items-center justify-center gap-2 text-slate-500 dark:text-ink-secondary">
              <Loader2 className="h-4 w-4 animate-spin text-ocean-500" aria-hidden="true" />
              <span>Generating plain-language explanation...</span>
            </div>
          ) : error ? (
            <div className="space-y-3 text-rose-700 dark:text-rose-300">
              <p>{error}</p>
              <button
                type="button"
                onClick={fetchExplanation}
                className="inline-flex items-center gap-1.5 rounded-xl border border-rose-300 px-3 py-1 text-xs font-semibold hover:bg-rose-50 dark:border-rose-800 dark:hover:bg-rose-950/40"
              >
                <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Retry</span>
              </button>
            </div>
          ) : response ? (
            <div className="space-y-3">
              <p className="whitespace-pre-wrap leading-relaxed text-slate-800 dark:text-ink-primary">
                {response.assistant_message}
              </p>
              {response.sources_used && response.sources_used.length > 0 && (
                <div className="border-t border-slate-200 pt-2.5 text-[11px] text-slate-500 dark:border-borderblue dark:text-ink-secondary">
                  <p className="font-semibold">
                    Sources ({response.provider_status}):
                  </p>
                  <ul className="mt-1 list-disc space-y-0.5 pl-4">
                    {response.sources_used.map((s) => (
                      <li key={s.title}>
                        [{s.data_category}] {s.title}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
              {response.disclaimer && (
                <p className="rounded-lg bg-amber-50/80 px-2.5 py-1.5 text-[11px] text-amber-900 dark:bg-amber-950/25 dark:text-amber-200">
                  {response.disclaimer}
                </p>
              )}
            </div>
          ) : null}
        </div>

        <div className="mt-4 flex flex-wrap items-center justify-between gap-2">
          <Link
            href="/assistant"
            onClick={() => setOpen(false)}
            className="text-xs font-semibold text-ocean-600 hover:underline dark:text-skytech-400"
          >
            Continue in full AI Assistant →
          </Link>
          <button
            type="button"
            onClick={() => setOpen(false)}
            className="min-h-[36px] rounded-xl bg-ocean-500 px-4 py-1.5 text-xs font-semibold text-white hover:bg-skytech-500"
          >
            Close
          </button>
        </div>
      </dialog>
    </>
  );
}
