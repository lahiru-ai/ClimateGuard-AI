"use client";

import React, { useEffect, useRef, useState } from "react";
import { Bot, Plus, Send, Sparkles, Trash2, User } from "lucide-react";
import { climateGuardApi, ApiClientError } from "@/lib/api-client";
import type {
  AssistantHealthResponse,
  AssistantSourceReference,
} from "@/lib/types";
import {
  ApiErrorBanner,
  ConfirmDialog,
  InfoToggletip,
  PageIntroBanner,
  SectionCard,
} from "@/components/StatusPrimitives";
import { useExperience } from "@/components/ExperienceContext";

interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  language?: string;
  providerStatus?: string;
  sources?: AssistantSourceReference[];
  disclaimer?: string;
  timestamp: string;
}

const DEFAULT_SUGGESTIONS = [
  "What is the current flood risk information for the study area?",
  "Explain the difference between a flood risk assessment and an official flood warning.",
  "What should I do during heavy rainfall?",
  "Explain landslide risk factors in Sinhala.",
  "How can I understand an official warning?",
  "What data sources does ClimateGuard AI use?",
];

export default function AssistantPage() {
  const { activePageContext } = useExperience();
  const [includePageContext, setIncludePageContext] = useState(true);
  const [health, setHealth] = useState<AssistantHealthResponse | null>(null);
  const [suggestions, setSuggestions] = useState<string[]>(DEFAULT_SUGGESTIONS);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [language, setLanguage] = useState<"auto" | "en" | "si" | "ta">("auto");
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [confirmClearOpen, setConfirmClearOpen] = useState(false);
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let active = true;
    Promise.all([
      climateGuardApi.getAssistantHealth(),
      climateGuardApi.getAssistantSuggestions(),
    ])
      .then(([h, s]) => {
        if (!active) return;
        setHealth(h);
        if (s.suggestions?.length) setSuggestions(s.suggestions);
      })
      .catch(() => {
        // Keep default suggestions if API is offline; send errors are shown on chat submit
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  const sendMessage = async (text: string) => {
    const trimmed = text.trim();
    if (!trimmed || loading) return;

    setError(null);
    const userMsg: ChatMessage = {
      id: `u-${Date.now()}`,
      role: "user",
      content: trimmed,
      timestamp: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, userMsg]);
    setInput("");
    setLoading(true);

    try {
      const messageWithContext =
        includePageContext && activePageContext
          ? `${trimmed}\n\n[User's current page context — ${activePageContext.title} (${activePageContext.route})]: ${activePageContext.summary}`
          : trimmed;
      const res = await climateGuardApi.chatWithAssistant({
        message: messageWithContext,
        preferred_language: language,
        conversation_id: conversationId,
      });
      setConversationId(res.conversation_id);
      const botMsg: ChatMessage = {
        id: `a-${Date.now()}`,
        role: "assistant",
        content: res.assistant_message,
        language: res.detected_language,
        providerStatus: res.provider_status,
        sources: res.sources_used,
        disclaimer: res.disclaimer,
        timestamp: res.timestamp,
      };
      setMessages((prev) => [...prev, botMsg]);
    } catch (err: unknown) {
      setError(
        err instanceof ApiClientError
          ? err.message
          : "Failed to reach assistant endpoint."
      );
    } finally {
      setLoading(false);
    }
  };

  const handleNewConversation = () => {
    setConversationId(null);
    setMessages([]);
    setError(null);
  };

  return (
    <div className="space-y-5">
      <PageIntroBanner
        icon={<Bot className="h-3.5 w-3.5" aria-hidden="true" />}
        eyebrow="TRILINGUAL CLIMATE ASSISTANT"
        title="Ask ClimateGuard AI in English, සිංහල, or தமிழ்"
        description="Get plain-language explanations of flood and landslide indicators, official DMC/NBRO warnings, and dataset provenance — grounded strictly in verified platform sources."
      />

      {error && (
        <ApiErrorBanner title="Assistant Request Error" message={error} />
      )}

      <SectionCard
        title="Multilingual Disaster Information Assistant"
        subtitle="Grounded in verified ClimateGuard AI sources • DMC Emergency Hotline: 117"
        rightSlot={
          <div className="flex flex-wrap items-center gap-2">
            <span
              className={`rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${
                health?.llm_available
                  ? "border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-300"
                  : "border-amber-200 bg-amber-50 text-amber-800 dark:border-amber-800 dark:bg-amber-950/40 dark:text-amber-300"
              }`}
            >
              {health?.llm_available
                ? `Local LLM: ${health.model_name}`
                : "Verified FAQ Fallback Ready"}
            </span>
            <InfoToggletip
              label="Assistant Grounding"
              content="Responses use verified Sri Lankan hazard documentation and platform telemetry. When a local LLM is offline, the assistant falls back to curated multilingual FAQ knowledge."
            />
          </div>
        }
      >
        {/* Active Page Context Indicator */}
        {activePageContext && (
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-ocean-200/80 bg-ocean-50/70 px-3 py-2 text-[11px] text-slate-700 dark:border-borderblue dark:bg-navy-900/80 dark:text-ink-secondary">
            <div className="min-w-0 flex-1">
              <span className="font-semibold text-ocean-700 dark:text-skytech-300">
                Viewing Context ({activePageContext.title}):
              </span>{" "}
              <span className="truncate">{activePageContext.summary}</span>
            </div>
            <label className="inline-flex shrink-0 cursor-pointer items-center gap-1.5 font-medium">
              <input
                type="checkbox"
                checked={includePageContext}
                onChange={(e) => setIncludePageContext(e.target.checked)}
                className="rounded border-slate-300"
              />
              <span>Include in chat</span>
            </label>
          </div>
        )}

        {/* Controls Row */}
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 pb-3 dark:border-slate-800">
          <div className="flex items-center gap-2 text-xs">
            <label
              htmlFor="assistant-lang"
              className="font-semibold text-slate-700 dark:text-ink-primary"
            >
              Language:
            </label>
            <select
              id="assistant-lang"
              value={language}
              onChange={(e) =>
                setLanguage(e.target.value as "auto" | "en" | "si" | "ta")
              }
              className="min-h-[34px] rounded-xl border border-slate-300 bg-softbg px-2.5 py-1 text-xs text-slate-900 dark:border-slate-700 dark:bg-navy-900 dark:text-white"
            >
              <option value="auto">Auto-detect</option>
              <option value="en">English</option>
              <option value="si">සිංහල (Sinhala)</option>
              <option value="ta">தமிழ் (Tamil)</option>
            </select>
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={handleNewConversation}
              className="inline-flex min-h-[34px] items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3 py-1 text-xs font-semibold text-slate-700 transition-colors hover:bg-slate-50 dark:border-slate-700 dark:bg-navy-900 dark:text-ink-primary dark:hover:bg-navy-700"
            >
              <Plus className="h-3.5 w-3.5" aria-hidden="true" />
              <span>New Chat</span>
            </button>
            <button
              type="button"
              disabled={messages.length === 0}
              onClick={() => setConfirmClearOpen(true)}
              className="inline-flex min-h-[34px] items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3 py-1 text-xs font-semibold text-slate-700 transition-colors hover:bg-rose-50 hover:text-rose-700 disabled:opacity-40 dark:border-slate-700 dark:bg-navy-900 dark:text-ink-primary dark:hover:bg-rose-950/40 dark:hover:text-rose-300"
            >
              <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Clear</span>
            </button>
          </div>
        </div>

        {/* Suggested Questions */}
        {messages.length === 0 && (
          <div className="mb-4">
            <p className="mb-2 flex items-center gap-1.5 text-[11px] font-semibold text-slate-500 dark:text-ink-secondary">
              <Sparkles className="h-3.5 w-3.5 text-climate-500" aria-hidden="true" />
              <span>Suggested Questions</span>
            </p>
            <div className="flex flex-wrap gap-2">
              {suggestions.map((q) => (
                <button
                  key={q}
                  type="button"
                  onClick={() => void sendMessage(q)}
                  className="rounded-xl border border-slate-200 bg-softbg px-3 py-2 text-left text-xs font-medium text-slate-700 transition-colors hover:border-climate-500/60 hover:bg-forest-50/70 dark:border-slate-800 dark:bg-navy-900 dark:text-ink-primary dark:hover:border-skytech-400/60 dark:hover:bg-navy-700"
                >
                  {q}
                </button>
              ))}
            </div>
          </div>
        )}

        {/* Message History */}
        <div className="h-[400px] space-y-3 overflow-y-auto rounded-2xl border border-slate-200 bg-softbg/70 p-4 dark:border-slate-800 dark:bg-navy-950/70">
          {messages.length === 0 && (
            <div className="flex h-full flex-col items-center justify-center text-center">
              <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-climate-500/15 text-climate-600 dark:text-skytech-400">
                <Bot className="h-6 w-6" aria-hidden="true" />
              </div>
              <p className="max-w-md text-xs leading-relaxed text-slate-500 dark:text-ink-secondary">
                Ask a question in English, සිංහල, or தமிழ் about flood and landslide factors, official warnings, or ClimateGuard AI data sources.
              </p>
            </div>
          )}

          {messages.map((m) => (
            <div
              key={m.id}
              className={`flex gap-2.5 ${
                m.role === "user" ? "justify-end" : "justify-start"
              }`}
            >
              {m.role === "assistant" && (
                <div className="mt-1 flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-climate-500/15 text-climate-600 dark:text-skytech-400">
                  <Bot className="h-4 w-4" aria-hidden="true" />
                </div>
              )}

              <div
                className={`max-w-[85%] rounded-2xl px-4 py-3 text-xs ${
                  m.role === "user"
                    ? "bg-forest-900 text-white dark:bg-climate-500 dark:text-navy-950"
                    : "border border-slate-200 bg-white text-slate-800 shadow-sm dark:border-slate-800 dark:bg-navy-900 dark:text-ink-primary"
                }`}
              >
                <p className="whitespace-pre-wrap leading-relaxed">{m.content}</p>

                {m.role === "assistant" && m.sources && m.sources.length > 0 && (
                  <div className="mt-2.5 border-t border-slate-200 pt-2 text-[11px] text-slate-500 dark:border-slate-800 dark:text-ink-secondary">
                    <p className="font-semibold">
                      Sources &amp; Provenance ({m.providerStatus}, lang={m.language}):
                    </p>
                    <ul className="mt-1 list-disc space-y-0.5 pl-4">
                      {m.sources.map((s) => (
                        <li key={s.title}>
                          [{s.data_category}] {s.title} — {s.status}
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>

              {m.role === "user" && (
                <div className="mt-1 flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-slate-200 text-slate-700 dark:bg-navy-800 dark:text-ink-primary">
                  <User className="h-4 w-4" aria-hidden="true" />
                </div>
              )}
            </div>
          ))}

          {loading && (
            <div className="flex items-center gap-2 text-xs text-slate-500 dark:text-ink-secondary">
              <span className="inline-block h-2 w-2 animate-pulse rounded-full bg-climate-500" />
              <span>Assistant is retrieving verified context...</span>
            </div>
          )}
          <div ref={endRef} />
        </div>

        {/* Input Form */}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            void sendMessage(input);
          }}
          className="mt-3 flex gap-2"
        >
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            maxLength={1500}
            aria-label="Ask ClimateGuard AI a question"
            placeholder="Type your question in English, සිංහල, or தமிழ்..."
            className="min-h-[42px] flex-1 rounded-xl border border-slate-300 bg-softbg px-3.5 py-2 text-xs text-slate-900 placeholder-slate-400 focus:border-climate-500 focus:bg-white focus:outline-none dark:border-slate-700 dark:bg-navy-900 dark:text-white dark:focus:border-skytech-400"
          />
          <button
            type="submit"
            disabled={loading || !input.trim()}
            className="inline-flex min-h-[42px] items-center gap-1.5 rounded-xl bg-climate-500 px-4 py-2 text-xs font-semibold text-white transition-colors hover:bg-climate-600 disabled:opacity-50"
          >
            <Send className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Send</span>
          </button>
        </form>
      </SectionCard>

      <ConfirmDialog
        open={confirmClearOpen}
        title="Clear conversation history?"
        message="This will remove all messages from the current chat session. You can start a new question anytime."
        confirmLabel="Clear Chat"
        onConfirm={() => {
          setMessages([]);
          setConfirmClearOpen(false);
        }}
        onCancel={() => setConfirmClearOpen(false)}
      />
    </div>
  );
}
