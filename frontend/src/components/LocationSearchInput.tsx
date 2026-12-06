"use client";

import React, { useEffect, useRef, useState } from "react";
import { Info, Loader2, MapPin, Search, X } from "lucide-react";
import { ApiClientError, climateGuardApi } from "@/lib/api-client";
import type {
  GeocodingLocation,
  JourneyWaypointInput,
  LocationSearchResponse,
} from "@/lib/types";

export interface LocationSearchInputProps {
  id: string;
  label: string;
  placeholder?: string;
  value: JourneyWaypointInput | null;
  onChange: (loc: JourneyWaypointInput | null) => void;
  onRemove?: () => void;
}

export function LocationSearchInput({
  id,
  label,
  placeholder = "Search Sri Lankan city or town...",
  value,
  onChange,
  onRemove,
}: LocationSearchInputProps) {
  const [text, setText] = useState(value?.name || "");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [response, setResponse] = useState<LocationSearchResponse | null>(null);
  const [open, setOpen] = useState(false);
  const wrapperRef = useRef<HTMLDivElement>(null);

  // Sync external value changes (e.g., Swap Origin & Destination)
  useEffect(() => {
    setText(value?.name || "");
  }, [value]);

  // Close dropdown on outside click
  useEffect(() => {
    const onDocClick = (e: MouseEvent) => {
      if (wrapperRef.current && !wrapperRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    document.addEventListener("mousedown", onDocClick);
    return () => document.removeEventListener("mousedown", onDocClick);
  }, []);

  // Debounced search (400 ms)
  useEffect(() => {
    const trimmed = text.trim();
    // Skip search if text matches already-selected waypoint name
    if (value && trimmed === (value.name || "").trim()) {
      return;
    }
    if (trimmed.length < 2) {
      setResponse(null);
      setError(null);
      setLoading(false);
      return;
    }

    const controller = new AbortController();
    const timer = setTimeout(async () => {
      setLoading(true);
      setError(null);
      try {
        const res = await climateGuardApi.searchLocations(
          trimmed,
          6,
          controller.signal
        );
        if (!controller.signal.aborted) {
          setResponse(res);
          setOpen(true);
        }
      } catch (err: unknown) {
        if (err instanceof DOMException && err.name === "AbortError") return;
        setError(
          err instanceof ApiClientError ? err.message : "Location search failed."
        );
        setOpen(true);
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    }, 400);

    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [text, value]);

  const handleSelect = (loc: GeocodingLocation) => {
    const display = [loc.name, loc.admin1].filter(Boolean).join(", ");
    setText(display);
    setOpen(false);
    onChange({
      latitude: loc.latitude,
      longitude: loc.longitude,
      name: display,
    });
  };

  return (
    <div ref={wrapperRef} className="relative space-y-1">
      <div className="flex items-center justify-between gap-2">
        <label
          htmlFor={id}
          className="text-xs font-medium text-slate-300"
        >
          {label}
        </label>
        <div className="flex items-center gap-2">
          {value ? (
            <span className="inline-flex items-center gap-1 rounded bg-emerald-500/10 px-1.5 py-0.5 font-mono text-[10px] text-emerald-300">
              <MapPin className="h-2.5 w-2.5" />
              {value.latitude.toFixed(3)}, {value.longitude.toFixed(3)}
            </span>
          ) : (
            <span className="text-[10px] text-amber-300/90">
              Select a result
            </span>
          )}
          {onRemove && (
            <button
              type="button"
              onClick={onRemove}
              className="rounded p-0.5 text-slate-400 hover:bg-slate-800 hover:text-rose-300"
              aria-label={`Remove ${label}`}
            >
              <X className="h-3.5 w-3.5" />
            </button>
          )}
        </div>
      </div>

      <div className="relative flex items-center">
        <Search
          className="pointer-events-none absolute left-3 h-3.5 w-3.5 text-slate-400"
          aria-hidden="true"
        />
        <input
          id={id}
          type="text"
          value={text}
          onChange={(e) => {
            const next = e.target.value;
            setText(next);
            if (value && next.trim() !== (value.name || "").trim()) {
              onChange(null);
            }
          }}
          onFocus={() => {
            if (response || error) setOpen(true);
          }}
          placeholder={placeholder}
          className="w-full rounded-lg border border-slate-700 bg-navy-950 py-2 pl-8 pr-8 text-xs text-slate-100 placeholder-slate-500 focus:border-sky-500 focus:outline-none focus:ring-1 focus:ring-sky-500"
        />
        {loading && (
          <Loader2 className="absolute right-2.5 h-3.5 w-3.5 animate-spin text-sky-400" />
        )}
      </div>

      {open && (response || error) && (
        <div className="absolute z-[500] mt-1 max-h-60 w-full overflow-auto rounded-xl border border-slate-700 bg-navy-900 p-1.5 shadow-xl">
          {error ? (
            <p className="p-2 text-xs text-rose-300">{error}</p>
          ) : response && response.results.length === 0 ? (
            <p className="p-2 text-xs text-slate-400">
              No Sri Lankan locations matched &ldquo;{response.query}&rdquo;.
            </p>
          ) : (
            response && (
              <div>
                {response.is_ambiguous && (
                  <div className="mb-1 flex items-center gap-1.5 rounded-md bg-amber-500/10 px-2 py-1 text-[11px] text-amber-300">
                    <Info className="h-3.5 w-3.5 shrink-0" />
                    <span>Multiple Sri Lankan matches — select one below.</span>
                  </div>
                )}
                {response.results.map((loc, idx) => (
                  <button
                    key={`${loc.id ?? loc.name}-${idx}`}
                    type="button"
                    onClick={() => handleSelect(loc)}
                    className="flex w-full items-start justify-between gap-2 rounded-lg px-2.5 py-1.5 text-left text-xs hover:bg-slate-800/80"
                  >
                    <div>
                      <p className="font-medium text-slate-100">{loc.name}</p>
                      <p className="text-[11px] text-slate-400">
                        {[loc.admin2, loc.admin1].filter(Boolean).join(" · ") ||
                          "Sri Lanka"}
                      </p>
                    </div>
                    <span className="shrink-0 font-mono text-[11px] text-slate-400">
                      {loc.latitude.toFixed(3)}, {loc.longitude.toFixed(3)}
                    </span>
                  </button>
                ))}
              </div>
            )
          )}
        </div>
      )}
    </div>
  );
}
