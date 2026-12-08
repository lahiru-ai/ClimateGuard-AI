"use client";

import React, { useEffect, useState } from "react";
import { Bell, CheckCircle2, ExternalLink, KeyRound, PhoneCall } from "lucide-react";
import { climateGuardApi, ApiClientError, type NotificationAuth } from "@/lib/api-client";
import type {
  NotificationEventItem,
  UserNotificationPreferences,
} from "@/lib/types";
import {
  ApiErrorBanner,
  EmptyStateCard,
  PageIntroBanner,
  SectionCard,
} from "@/components/StatusPrimitives";
import { useExperience } from "@/components/ExperienceContext";

const DEV_USER_ID = "dev-researcher-1";
const SESSION_TOKEN_KEY = "cg_notification_bearer_token";

export default function NotificationsPage() {
  const { viewMode } = useExperience();
  const [notifications, setNotifications] = useState<NotificationEventItem[]>([]);
  const [unreadCount, setUnreadCount] = useState<number>(0);
  const [prefs, setPrefs] = useState<UserNotificationPreferences | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [authStatusNote, setAuthStatusNote] = useState<string | null>(null);
  const [saveMsg, setSaveMsg] = useState<string | null>(null);
  const [bearerInput, setBearerInput] = useState<string>("");
  const [activeToken, setActiveToken] = useState<string>("");

  const buildAuth = (tokenOverride?: string): NotificationAuth => {
    const tok = (tokenOverride !== undefined ? tokenOverride : activeToken).trim();
    return tok ? { accessToken: tok } : { userId: DEV_USER_ID };
  };

  const clearSessionToken = () => {
    setBearerInput("");
    setActiveToken("");
    if (typeof window !== "undefined") {
      window.sessionStorage.removeItem(SESSION_TOKEN_KEY);
    }
  };

  const formatApiError = (err: unknown, fallback: string): string => {
    if (err instanceof ApiClientError) {
      if (err.status === 401) {
        clearSessionToken();
        return `Authentication required or session expired (HTTP 401; session cleared): ${err.message}`;
      }
      if (err.status === 403) {
        return `Production authentication enforced (HTTP 403): ${err.message}`;
      }
      return err.message;
    }
    return fallback;
  };

  const loadAll = async (tokenOverride?: string) => {
    setLoading(true);
    setError(null);
    setAuthStatusNote(null);
    const auth = buildAuth(tokenOverride);
    try {
      const [listRes, countRes, prefRes] = await Promise.all([
        climateGuardApi.listNotifications(auth),
        climateGuardApi.getUnreadCount(auth),
        climateGuardApi.getNotificationPreferences(auth),
      ]);
      setNotifications(listRes.notifications);
      setUnreadCount(countRes.unread_count);
      setPrefs(prefRes);
      setAuthStatusNote(
        typeof auth !== "string" && auth.accessToken
          ? `Authenticated via Bearer JWT (${prefRes.user_id})`
          : `Development identity (${prefRes.user_id})`
      );
    } catch (err: unknown) {
      setError(formatApiError(err, "Unable to load notifications from backend."));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    const stored =
      typeof window !== "undefined" ? window.sessionStorage.getItem(SESSION_TOKEN_KEY) || "" : "";
    setBearerInput(stored);
    setActiveToken(stored);
    void loadAll(stored);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleApplyToken = (e: React.FormEvent) => {
    e.preventDefault();
    const cleaned = bearerInput.trim();
    if (typeof window !== "undefined") {
      if (cleaned) {
        window.sessionStorage.setItem(SESSION_TOKEN_KEY, cleaned);
      } else {
        window.sessionStorage.removeItem(SESSION_TOKEN_KEY);
      }
    }
    setActiveToken(cleaned);
    void loadAll(cleaned);
  };

  const handleMarkRead = async (id: string) => {
    try {
      const updated = await climateGuardApi.markNotificationRead(buildAuth(), id);
      setNotifications((prev) =>
        prev.map((n) => (n.notification_id === id ? updated : n))
      );
      setUnreadCount((c) => Math.max(0, c - 1));
    } catch (err: unknown) {
      setError(formatApiError(err, "Failed to mark as read."));
    }
  };

  const handleSavePreferences = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!prefs) return;
    setSaveMsg(null);
    setError(null);
    try {
      const saved = await climateGuardApi.updateNotificationPreferences(
        buildAuth(),
        {
          hazard_types: prefs.hazard_types,
          districts: prefs.districts,
          dsds: prefs.dsds,
          river_basins: prefs.river_basins,
          preferred_language: prefs.preferred_language,
          enabled_channels: prefs.enabled_channels,
          explicit_external_opt_in: prefs.explicit_external_opt_in,
        }
      );
      setPrefs(saved);
      setSaveMsg("Notification preferences saved.");
    } catch (err: unknown) {
      setError(
        err instanceof ApiClientError
          ? err.message
          : "Failed to save preferences."
      );
    }
  };

  const toggleItem = (arr: string[], val: string): string[] =>
    arr.includes(val) ? arr.filter((x) => x !== val) : [...arr, val];

  return (
    <div className="space-y-5">
      <PageIntroBanner
        icon={<Bell className="h-3.5 w-3.5" aria-hidden="true" />}
        eyebrow="ALERT SUBSCRIPTIONS & LOG"
        title="Notifications & Warning Preferences"
        description="Manage your district and hazard alert subscriptions. Notifications are triggered strictly by verified official Sri Lankan authority bulletins."
      />
      {error && <ApiErrorBanner title="Notification API Error" message={error} />}

      {/* Summary & Emergency Hotline */}
      <div className="grid gap-4 md:grid-cols-3">
        <div className="flex items-center justify-between rounded-xl border border-slate-200 bg-white p-4 text-xs dark:border-slate-800 dark:bg-navy-900">
          <div className="flex items-center gap-2.5">
            <Bell className="h-5 w-5 text-sky-500" />
            <div>
              <p className="text-slate-500 dark:text-slate-400">Unread Notifications</p>
              <p className="font-mono text-lg font-semibold">{unreadCount}</p>
            </div>
          </div>
          <span className="rounded bg-slate-100 px-2 py-0.5 font-mono text-[10px] dark:bg-slate-800">
            {authStatusNote || `User: ${DEV_USER_ID}`}
          </span>
        </div>

        <div className="flex items-center gap-3 rounded-xl border border-rose-200 bg-rose-50/70 p-4 text-xs dark:border-rose-900/60 dark:bg-rose-950/30 md:col-span-2">
          <PhoneCall className="h-5 w-5 shrink-0 text-rose-600 dark:text-rose-400" />
          <div>
            <p className="font-semibold text-rose-900 dark:text-rose-200">
              DMC Emergency Hotline: 117 • Official Bulletins Only
            </p>
            <p className="mt-0.5 text-rose-800/80 dark:text-rose-300/80">
              Notifications are generated strictly from verified official Sri Lankan bulletins—never from prototype scores or synthetic test data.
            </p>
          </div>
        </div>
      </div>

      <div className="grid gap-5 lg:grid-cols-3">
        {/* Session Bearer Token Control (Advanced View only for Production JWT Auth) */}
        {viewMode === "advanced" && (
        <div className="lg:col-span-3">
          <form
            onSubmit={handleApplyToken}
            className="flex flex-wrap items-center gap-2 rounded-xl border border-slate-200 bg-white p-3 text-xs dark:border-borderblue dark:bg-navy-800"
          >
            <KeyRound className="h-4 w-4 shrink-0 text-slate-500" />
            <input
              type="password"
              value={bearerInput}
              onChange={(e) => setBearerInput(e.target.value)}
              placeholder="Optional Bearer JWT (required in production; leave blank for dev X-User-Id)"
              aria-label="Bearer JWT Token"
              className="min-w-[240px] flex-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-navy-950"
            />
            <button
              type="submit"
              className="rounded-lg border border-slate-300 px-3 py-1.5 font-medium hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
            >
              Apply Session
            </button>
            {activeToken && (
              <button
                type="button"
                onClick={() => {
                  setBearerInput("");
                  setActiveToken("");
                  if (typeof window !== "undefined") {
                    window.sessionStorage.removeItem(SESSION_TOKEN_KEY);
                  }
                  void loadAll("");
                }}
                className="rounded-lg border border-rose-300 px-2.5 py-1.5 text-rose-700 hover:bg-rose-50 dark:border-rose-800 dark:text-rose-300 dark:hover:bg-rose-950/30"
              >
                Clear Token
              </button>
            )}
          </form>
        </div>
        )}

        {/* Left 2 Cols: Notification Inbox & History */}
        <div className="lg:col-span-2">
          <SectionCard
            title="Official Warning Notification Inbox & History"
            subtitle="Expired or withdrawn bulletins remain clearly labelled in history and are never shown as active"
          >
            {loading ? (
              <div className="h-32 animate-pulse rounded-lg bg-slate-200 dark:bg-slate-800" />
            ) : notifications.length === 0 ? (
              <EmptyStateCard
                title="No official warning notifications"
                message="Your in-app inbox is empty. No fabricated or synthetic notifications are displayed."
              />
            ) : (
              <div className="space-y-3">
                {notifications.map((n) => (
                  <div
                    key={n.notification_id}
                    className={`rounded-lg border p-4 text-xs ${
                      n.read
                        ? "border-slate-200 bg-white dark:border-slate-800 dark:bg-navy-900"
                        : "border-sky-300 bg-sky-50/40 dark:border-sky-800 dark:bg-sky-950/20"
                    }`}
                  >
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div>
                        <p className="font-semibold text-slate-900 dark:text-slate-100">
                          {n.official_warning_title}
                        </p>
                        <p className="mt-0.5 text-slate-500 dark:text-slate-400">
                          {n.issuing_authority} • {n.hazard_type} • Status:{" "}
                          <span className="font-mono uppercase">{n.warning_status}</span>
                        </p>
                      </div>
                      <div className="flex items-center gap-2">
                        <span className="rounded bg-slate-100 px-2 py-0.5 font-mono text-[10px] dark:bg-slate-800">
                          {n.read ? "Read" : "Unread"}
                        </span>
                        {!n.read && (
                          <button
                            type="button"
                            onClick={() => handleMarkRead(n.notification_id)}
                            className="inline-flex items-center gap-1 rounded border border-sky-300 px-2 py-0.5 text-[11px] font-medium text-sky-700 hover:bg-sky-50 dark:border-sky-800 dark:text-sky-300 dark:hover:bg-sky-950"
                          >
                            <CheckCircle2 className="h-3 w-3" />
                            Mark as read
                          </button>
                        )}
                      </div>
                    </div>
                    <p className="mt-2 text-slate-600 dark:text-slate-300">
                      <strong>Affected Areas:</strong> {n.affected_areas.join(", ") || "Unspecified"}
                    </p>
                    <p className="mt-1 text-[11px] text-slate-500 dark:text-slate-400">
                      Issued: {n.issued_timestamp} • Valid Until:{" "}
                      {n.valid_until_timestamp || "Not specified"}
                    </p>
                    <a
                      href={n.original_bulletin_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="mt-2 inline-flex items-center gap-1 font-medium text-sky-600 hover:underline dark:text-sky-400"
                    >
                      <span>Original Official Bulletin</span>
                      <ExternalLink className="h-3 w-3" />
                    </a>
                  </div>
                ))}
              </div>
            )}
          </SectionCard>
        </div>

        {/* Right Col: Preferences & Explicit Opt-In */}
        <div>
          <SectionCard
            title="Notification Preferences"
            subtitle="Explicit opt-in required before enabling external channels"
          >
            {!prefs ? (
              <EmptyStateCard
                title="Preferences unavailable"
                message="Connect to the backend API to configure notification preferences."
              />
            ) : (
              <form onSubmit={handleSavePreferences} className="space-y-4 text-xs">
                <div>
                  <p className="font-semibold text-slate-800 dark:text-slate-200">
                    Hazards
                  </p>
                  <div className="mt-1.5 space-y-1">
                    {["flood", "landslide", "severe_weather"].map((h) => (
                      <label key={h} className="flex items-center gap-2">
                        <input
                          type="checkbox"
                          checked={prefs.hazard_types.includes(h)}
                          onChange={() =>
                            setPrefs({
                              ...prefs,
                              hazard_types: toggleItem(prefs.hazard_types, h),
                            })
                          }
                          className="accent-sky-600"
                        />
                        <span className="capitalize">{h.replace("_", " ")}</span>
                      </label>
                    ))}
                  </div>
                </div>

                <div>
                  <p className="font-semibold text-slate-800 dark:text-slate-200">
                    Districts (Kalu Ganga Focus)
                  </p>
                  <div className="mt-1.5 space-y-1">
                    {["Ratnapura", "Kalutara"].map((d) => (
                      <label key={d} className="flex items-center gap-2">
                        <input
                          type="checkbox"
                          checked={prefs.districts.includes(d)}
                          onChange={() =>
                            setPrefs({
                              ...prefs,
                              districts: toggleItem(prefs.districts, d),
                            })
                          }
                          className="accent-sky-600"
                        />
                        <span>{d}</span>
                      </label>
                    ))}
                  </div>
                </div>

                <label className="block">
                  <span className="font-semibold text-slate-800 dark:text-slate-200">
                    Preferred Language
                  </span>
                  <select
                    value={prefs.preferred_language}
                    onChange={(e) =>
                      setPrefs({
                        ...prefs,
                        preferred_language: e.target.value as "en" | "si" | "ta",
                      })
                    }
                    className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 dark:border-slate-700 dark:bg-navy-950"
                  >
                    <option value="en">English (en)</option>
                    <option value="si">Sinhala (si)</option>
                    <option value="ta">Tamil (ta)</option>
                  </select>
                </label>

                <div className="rounded-lg border border-slate-200 p-2.5 dark:border-slate-800">
                  <label className="flex items-start gap-2">
                    <input
                      type="checkbox"
                      checked={prefs.explicit_external_opt_in}
                      onChange={(e) =>
                        setPrefs({
                          ...prefs,
                          explicit_external_opt_in: e.target.checked,
                        })
                      }
                      className="mt-0.5 accent-sky-600"
                    />
                    <span className="text-[11px] text-slate-600 dark:text-slate-300">
                      I explicitly opt in to external alert delivery (Email / Web Push) when configured.
                    </span>
                  </label>
                </div>

                {saveMsg && (
                  <p className="text-[11px] font-medium text-emerald-600 dark:text-emerald-400">
                    {saveMsg}
                  </p>
                )}

                <button
                  type="submit"
                  className="w-full rounded-lg bg-sky-600 px-3 py-2 text-xs font-semibold text-white hover:bg-sky-500"
                >
                  Save Preferences
                </button>
              </form>
            )}
          </SectionCard>
        </div>
      </div>
    </div>
  );
}
