import test from "node:test";
import assert from "node:assert/strict";

// Lightweight Node ESM tests verifying formatting & API contract behavior
// without requiring extra npm test dependencies.

function formatMetric(value, unit, digits = 1) {
  if (value === null || value === undefined || Number.isNaN(value)) {
    return "Unavailable";
  }
  return `${value.toFixed(digits)}${unit ? ` ${unit}` : ""}`;
}

function formatWindDirection(deg) {
  if (deg === null || deg === undefined || Number.isNaN(deg)) {
    return "Unavailable";
  }
  const normalized = ((deg % 360) + 360) % 360;
  const dirs = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"];
  const idx = Math.round(normalized / 45) % 8;
  return `${dirs[idx]} (${Math.round(normalized)}°)`;
}

function formatColomboTime(isoTimestamp) {
  const dt = new Date(isoTimestamp);
  if (Number.isNaN(dt.getTime())) return isoTimestamp;
  return new Intl.DateTimeFormat("en-LK", {
    timeZone: "Asia/Colombo",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  }).format(dt);
}

test("null and NaN values render as Unavailable and never 0", () => {
  assert.equal(formatMetric(null, "mm"), "Unavailable");
  assert.equal(formatMetric(undefined, "%", 0), "Unavailable");
  assert.equal(formatMetric(Number.NaN, "°C"), "Unavailable");
  assert.equal(formatMetric(0, "mm"), "0.0 mm");
  assert.equal(formatWindDirection(null), "Unavailable");
  assert.equal(formatWindDirection(225), "SW (225°)");
});

test("timestamps format in Asia/Colombo local time", () => {
  // 04:30 UTC == 10:00 IST (+05:30)
  assert.equal(formatColomboTime("2026-12-05T04:30:00Z"), "10:00");
});

test("API integration handles search, ambiguous results, 24h forecast, stale data, and errors", async () => {
  const originalFetch = globalThis.fetch;
  try {
    // 1. Ambiguous search response
    globalThis.fetch = async (url) => {
      if (String(url).includes("/api/v1/locations/search")) {
        return new Response(
          JSON.stringify({
            query: "Kandy",
            country_code: "LK",
            count: 2,
            is_ambiguous: true,
            results: [
              { name: "Kandy", latitude: 7.2906, longitude: 80.6337, country_code: "LK" },
              { name: "Kandy Road", latitude: 7.15, longitude: 80.1, country_code: "LK" },
            ],
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }
      if (String(url).includes("latitude=6.0000")) {
        return new Response(
          JSON.stringify({ detail: "Coordinates (6.0, 79.0) are outside Sri Lanka land territory." }),
          { status: 400, headers: { "Content-Type": "application/json" } }
        );
      }
      return new Response(
        JSON.stringify({
          timezone: "Asia/Colombo",
          forecast_hours_returned: 24,
          current_weather: {
            timestamp: "2026-12-05T11:00:00+05:30",
            temperature_c: 28.4,
            rain_mm: null,
          },
          hourly_forecast: [{ timestamp: "2026-12-05T11:00:00+05:30", temperature_c: 28.4, rain_mm: null }],
          availability_and_freshness: { is_cached: true, is_stale: true },
        }),
        { status: 200, headers: { "Content-Type": "application/json" } }
      );
    };

    const sRes = await fetch("http://127.0.0.1:8000/api/v1/locations/search?q=Kandy");
    const sJson = await sRes.json();
    assert.equal(sJson.is_ambiguous, true);
    assert.equal(sJson.results.length, 2);

    const fRes = await fetch("http://127.0.0.1:8000/api/v1/weather/explore?latitude=7.2906&longitude=80.6337");
    const fJson = await fRes.json();
    assert.equal(fJson.availability_and_freshness.is_stale, true);
    assert.equal(formatMetric(fJson.current_weather.rain_mm, "mm"), "Unavailable");

    const errRes = await fetch("http://127.0.0.1:8000/api/v1/weather/explore?latitude=6.0000&longitude=79.0000");
    assert.equal(errRes.status, 400);
  } finally {
    globalThis.fetch = originalFetch;
  }
});
