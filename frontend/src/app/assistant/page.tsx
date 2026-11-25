"use client";

import React, { useEffect, useRef, useState } from "react";
import { Bot, Plus, Send, Trash2, User } from "lucide-react";
import { climateGuardApi, ApiClientError } from "@/lib/api-client";
import type {
  AssistantHealthResponse,
  AssistantSourceReference,
} from "@/lib/types";
import { ApiErrorBanner, SectionCard } from "@/components/StatusPrimitives";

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
  const [health, setHealth] = useState<AssistantHealthResponse | null>(null);
  const [suggestions, setSuggestions] = useState<string[]>(DEFAULT_SUGGESTIONS);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [language, setLanguage] = useState<"auto" | "en" | "si" | "ta">("auto");
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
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
      const res = await climateGuardApi.chatWithAssistant({
        message: trimmed,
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
    <div className="space-y-4">
      {error && <ApiErrorBanner title="Assistant Request Error" message={error} />}

      <SectionCard
        title="Multilingual Disaster Information Assistant"
        subtitle="Grounded in verified ClimateGuard AI sources • English, සිංහල, தமிழ் • DMC Emergency Hotline: 117"
        rightSlot={
          <div className="flex flex-wrap items-center gap-2">
            <span
              className={`rounded-full border px-2.5 py-0.5 text-[11px] font-medium ${
                health?.llm_available
                  ? "border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-300"
                  : "border-amber-200 bg-amber-50 text-amber-800 dark:border-amber-800 dark:bg-amber-950/40 dark:text-amber-300"
              }`}
            >
              {health?.llm_available
                ? `Local LLM: ${health.model_name}`
                : "Local LLM Offline (Verified FAQ Fallback Ready)"}
            </span>
          </div>
        }
      >
        {/* Controls Row */}
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 pb-3 dark:border-slate-800">
          <div className="flex items-center gap-2 text-xs">
            <label htmlFor="assistant-lang" className="font-medium text-slate-600 dark:text-slate-300">
              Language:
            </label>
            <select
              id="assistant-lang"
              value={language}
              onChange={(e) =>
                setLanguage(e.target.value as "auto" | "en" | "si" | "ta")
              }
              className="rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-xs dark:border-slate-700 dark:bg-navy-950"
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
              className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
            >
              <Plus className="h-3.5 w-3.5" />
              New Chat
            </button>
            <button
              type="button"
              onClick={() => setMessages([])}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
            >
              <Trash2 className="h-3.5 w-3.5" />
              Clear
            </button>
          </div>
        </div>

        {/* Suggested Questions */}
        {messages.length === 0 && (
          <div className="mb-4">
            <p className="mb-2 text-[11px] font-medium text-slate-500 dark:text-slate-400">
              Suggested Questions:
            </p>
            <div className="flex flex-wrap gap-2">
              {suggestions.map((q) => (
                <button
                  key={q}
                  type="button"
                  onClick={() => void sendMessage(q)}
                  className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-left text-xs text-slate-700 hover:border-sky-300 hover:bg-sky-50 dark:border-slate-800 dark:bg-navy-950 dark:text-slate-300 dark:hover:border-sky-800 dark:hover:bg-sky-950/40"
                >
                  {q}
                </button>
              ))}
            </div>
          </div>
        )}

        {/* Message History */}
        <div className="h-[380px] space-y-3 overflow-y-auto rounded-xl border border-slate-200 bg-slate-50/50 p-4 dark:border-slate-800 dark:bg-navy-950/60">
          {messages.length === 0 && (
            <p className="py-12 text-center text-xs text-slate-400">
              Ask a question in English, සිංහල, or தமிழ் about flood/landslide factors, official warnings, or ClimateGuard AI data sources.
            </p>
          )}

          {messages.map((m) => (
            <div
              key={m.id}
              className={`flex gap-2.5 ${
                m.role === "user" ? "justify-end" : "justify-start"
              }`}
            >
              {m.role === "assistant" && (
                <div className="mt-1 flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-sky-600/15 text-sky-500">
                  <Bot className="h-4 w-4" />
                </div>
              )}

              <div
                className={`max-w-[85%] rounded-xl px-3.5 py-2.5 text-xs ${
                  m.role === "user"
                    ? "bg-sky-600 text-white"
                    : "border border-slate-200 bg-white text-slate-800 dark:border-slate-800 dark:bg-navy-900 dark:text-slate-200"
                }`}
              >
                <p className="whitespace-pre-wrap leading-relaxed">{m.content}</p>

                {m.role === "assistant" && m.sources && m.sources.length > 0 && (
                  <div className="mt-2.5 border-t border-slate-200 pt-2 text-[11px] text-slate-500 dark:border-slate-800 dark:text-slate-400">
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
                <div className="mt-1 flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-slate-200 text-slate-700 dark:bg-slate-800 dark:text-slate-300">
                  <User className="h-4 w-4" />
                </div>
              )}
            </div>
          ))}

          {loading && (
            <div className="text-xs text-slate-500 dark:text-slate-400">
              Assistant is retrieving verified context...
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
            placeholder="Type your question in English, සිංහල, or தமிழ்..."
            className="flex-1 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs dark:border-slate-700 dark:bg-navy-950"
          />
          <button
            type="submit"
            disabled={loading || !input.trim()}
            className="inline-flex items-center gap-1.5 rounded-lg bg-sky-600 px-4 py-2 text-xs font-semibold text-white hover:bg-sky-500 disabled:opacity-50"
          >
            <Send className="h-3.5 w-3.5" />
            Send
          </button>
        </form>
      </SectionCard>
    </div>
  );
}
