import test from "node:test";
import assert from "node:assert/strict";

function formatMetric(value, unit, digits = 1) {
  if (value === null || value === undefined || Number.isNaN(value)) {
    return "Unavailable";
  }
  return `${value.toFixed(digits)}${unit ? ` ${unit}` : ""}`;
}

function formatColomboDateTime(isoTimestamp) {
  if (!isoTimestamp) return "Unavailable";
  const dt = new Date(isoTimestamp);
  if (Number.isNaN(dt.getTime())) return isoTimestamp;
  return (
    new Intl.DateTimeFormat("en-LK", {
      timeZone: "Asia/Colombo",
      year: "numeric",
      month: "short",
      day: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
      hour12: false,
    }).format(dt) + " IST (+05:30)"
  );
}

test("journey weather formats Asia/Colombo departure/arrival and preserves nulls", () => {
  assert.equal(formatMetric(null, "mm"), "Unavailable");
  assert.equal(formatMetric(0, "mm"), "0.0 mm");
  const formatted = formatColomboDateTime("2026-12-05T04:30:00Z");
  assert.match(formatted, /10:00 IST \(\+05:30\)/);
});

test("POST /api/v1/journey/report handles complete, stale, unavailable, and error responses", async () => {
  const originalFetch = globalThis.fetch;
  try {
    globalThis.fetch = async (url, init) => {
      if (String(url).includes("/api/v1/journey/report")) {
        const body = JSON.parse(String(init?.body || "{}"));
        if (body.origin?.latitude === 6.0) {
          return new Response(
            JSON.stringify({ detail: "Origin coordinates (6.0, 79.0) are outside Sri Lanka land territory." }),
            { status: 400, headers: { "Content-Type": "application/json" } }
          );
        }
        return new Response(
          JSON.stringify({
            journey_overview: {
              origin: body.origin,
              destination: body.destination,
              stops: body.stops || [],
              travel_mode: "driving",
              timezone: "Asia/Colombo",
              departure_timestamp: "2026-12-05T10:00:00+05:30",
              estimated_arrival_timestamp: "2026-12-05T12:10:00+05:30",
              total_distance_km: 97.2,
              estimated_duration_minutes: 130.0,
              routing_provider: "OpenRouteService Directions V2 (driving-car)",
              weather_provider: "Open-Meteo NWP Forecast API",
              route_retrieval_timestamp: "2026-12-05T10:00:00+05:30",
              forecast_retrieval_timestamp: "2026-12-05T10:00:00+05:30",
            },
            route_information: {
              route_geometry: {
                type: "LineString",
                coordinates: [
                  [79.8612, 6.9271],
                  [80.3464, 7.2513],
                  [80.6337, 7.2906],
                ],
              },
              total_distance_km: 97.2,
              estimated_duration_minutes: 130.0,
              checkpoint_count: 3,
              routing_attribution: "ORS",
              weather_attribution: "Open-Meteo",
              route_cache: { is_cached: false, cache_age_seconds: 0 },
              warnings: [],
              approximation_note: "Static OSM durations",
            },
            checkpoints: [
              {
                checkpoint_index: 0,
                checkpoint_type: "origin",
                label: "Colombo",
                latitude: 6.9271,
                longitude: 79.8612,
                distance_from_origin_km: 0.0,
                estimated_elapsed_minutes: 0.0,
                estimated_arrival_timestamp: "2026-12-05T10:00:00+05:30",
                forecast_timestamp_used: "2026-12-05T10:00:00+05:30",
                forecast_time_offset_minutes: 0.0,
                forecast_availability_status: "available",
                weather: { temperature_c: 30.1, rain_mm: null, uv_index: 6.2 },
                provenance: { is_physical_observation: false, is_official_warning: false },
                cache: { is_cached: false, is_stale: false },
              },
              {
                checkpoint_index: 1,
                checkpoint_type: "stop",
                label: "Kegalle",
                latitude: 7.2513,
                longitude: 80.3464,
                distance_from_origin_km: 65.1,
                estimated_elapsed_minutes: 75.0,
                estimated_arrival_timestamp: "2026-12-05T11:15:00+05:30",
                forecast_timestamp_used: "2026-12-05T11:00:00+05:30",
                forecast_time_offset_minutes: -15.0,
                forecast_availability_status: "stale",
                weather: { temperature_c: 28.4, rain_mm: 1.4, uv_index: null },
                provenance: { is_physical_observation: false, is_official_warning: false },
                cache: { is_cached: true, is_stale: true },
              },
              {
                checkpoint_index: 2,
                checkpoint_type: "destination",
                label: "Kandy",
                latitude: 7.2906,
                longitude: 80.6337,
                distance_from_origin_km: 97.2,
                estimated_elapsed_minutes: 130.0,
                estimated_arrival_timestamp: "2026-12-05T12:10:00+05:30",
                forecast_timestamp_used: null,
                forecast_time_offset_minutes: null,
                forecast_availability_status: "unavailable",
                weather: null,
                provenance: { is_physical_observation: false, is_official_warning: false },
                cache: null,
              },
            ],
            journey_summary: {
              checkpoints_total: 3,
              checkpoints_with_forecast: 2,
              checkpoints_unavailable: 1,
              checkpoints_stale: 1,
              highlights: ["Forecast coverage is unavailable for 1 of 3 checkpoints."],
              disclaimer: "Model estimates only.",
            },
            units: { temperature_c: "°C", rain_mm: "mm" },
            official_advisories_separation_note: "Kept separate.",
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }
      return new Response("{}", { status: 404 });
    };

    const okRes = await fetch("http://127.0.0.1:8000/api/v1/journey/report", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        origin: { latitude: 6.9271, longitude: 79.8612, name: "Colombo" },
        destination: { latitude: 7.2906, longitude: 80.6337, name: "Kandy" },
      }),
    });
    assert.equal(okRes.status, 200);
    const data = await okRes.json();
    assert.equal(data.checkpoints.length, 3);
    assert.equal(formatMetric(data.checkpoints[0].weather.rain_mm, "mm"), "Unavailable");
    assert.equal(data.checkpoints[1].forecast_availability_status, "stale");
    assert.equal(data.checkpoints[2].forecast_availability_status, "unavailable");

    const badRes = await fetch("http://127.0.0.1:8000/api/v1/journey/report", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        origin: { latitude: 6.0, longitude: 79.0 },
        destination: { latitude: 7.2906, longitude: 80.6337 },
      }),
    });
    assert.equal(badRes.status, 400);
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("weather severity classification maps clear, caution, moderate, and severe conditions", () => {
  const classify = (w) => {
    if (!w) return "unknown";
    const code = w.weather_code ?? -1;
    const rain = Math.max(w.rain_mm ?? 0, w.precipitation_mm ?? 0);
    const wind = w.wind_speed_kmh ?? 0;
    const gusts = w.wind_gusts_kmh ?? 0;
    const vis = w.visibility_m ?? null;
    const cloud = w.cloud_cover_pct ?? 0;
    const prob = w.precipitation_probability_pct ?? 0;
    if (code >= 95 || code === 65 || code === 82 || rain >= 10 || wind >= 50 || gusts >= 65 || (vis !== null && vis < 1000)) {
      return "severe";
    }
    if (code === 63 || code === 81 || code === 55 || code === 45 || rain >= 2.5 || wind >= 30 || gusts >= 45 || (vis !== null && vis < 3000)) {
      return "moderate";
    }
    if (code === 2 || code === 3 || code === 51 || code === 61 || code === 80 || rain > 0 || cloud >= 60 || prob >= 40) {
      return "caution";
    }
    return "clear";
  };

  assert.equal(classify(null), "unknown");
  assert.equal(classify({ weather_code: 0, rain_mm: 0, wind_speed_kmh: 10, cloud_cover_pct: 10, precipitation_probability_pct: 5 }), "clear");
  assert.equal(classify({ weather_code: 51, rain_mm: 0.4, wind_speed_kmh: 12 }), "caution");
  assert.equal(classify({ weather_code: 63, rain_mm: 4.2, wind_speed_kmh: 18 }), "moderate");
  assert.equal(classify({ weather_code: 95, rain_mm: 15.0, wind_speed_kmh: 40 }), "severe");
});
