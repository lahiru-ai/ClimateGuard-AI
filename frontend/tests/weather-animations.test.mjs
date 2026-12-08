import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import {
  getWeatherAnimationSpec,
  normalizeConditionText,
  resolveWeatherConditionKey,
} from "../src/lib/weather-condition-mapper.ts";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const PUBLIC_DIR = path.resolve(__dirname, "..", "public");

test("normalizeConditionText handles case, punctuation, underscores, and whitespace", () => {
  assert.equal(normalizeConditionText("  Partly_Cloudy! "), "partly cloudy");
  assert.equal(normalizeConditionText("THUNDERSTORM-with-RAIN"), "thunderstorm with rain");
  assert.equal(normalizeConditionText(null), "");
  assert.equal(normalizeConditionText(undefined), "");
});

test("maps all 20 documented weather conditions to distinct animation keys", () => {
  const cases = [
    ["Clear sky", "clear_sky"],
    ["Mainly clear", "mainly_clear"],
    ["Partly cloudy", "partly_cloudy"],
    ["Cloudy", "cloudy"],
    ["Overcast", "overcast"],
    ["Light drizzle", "light_drizzle"],
    ["Drizzle", "drizzle"],
    ["Light rain", "light_rain"],
    ["Moderate rain", "moderate_rain"],
    ["Heavy rain", "heavy_rain"],
    ["Thunderstorm", "thunderstorm"],
    ["Thunderstorm with rain", "thunderstorm_rain"],
    ["Snow", "snow"],
    ["Light snow", "light_snow"],
    ["Heavy snow", "heavy_snow"],
    ["Fog", "fog"],
    ["Mist", "mist"],
    ["Haze", "haze"],
    ["Windy", "windy"],
    ["Dust", "dust"],
  ];

  for (const [input, expectedKey] of cases) {
    assert.equal(
      resolveWeatherConditionKey(input),
      expectedKey,
      `Expected "${input}" -> "${expectedKey}"`
    );
  }
});

test("maps WMO 4677 weather codes when condition text is missing or null", () => {
  assert.equal(resolveWeatherConditionKey(null, 0), "clear_sky");
  assert.equal(resolveWeatherConditionKey(null, 1), "mainly_clear");
  assert.equal(resolveWeatherConditionKey(null, 2), "partly_cloudy");
  assert.equal(resolveWeatherConditionKey(null, 3), "overcast");
  assert.equal(resolveWeatherConditionKey(null, 45), "fog");
  assert.equal(resolveWeatherConditionKey(null, 51), "light_drizzle");
  assert.equal(resolveWeatherConditionKey(null, 63), "moderate_rain");
  assert.equal(resolveWeatherConditionKey(null, 65), "heavy_rain");
  assert.equal(resolveWeatherConditionKey(null, 73), "snow");
  assert.equal(resolveWeatherConditionKey(null, 95), "thunderstorm");
  assert.equal(resolveWeatherConditionKey(null, 99), "thunderstorm_rain");
});

test("unknown or missing weather falls back gracefully to unknown spec", () => {
  const spec = getWeatherAnimationSpec(null, null);
  assert.equal(spec.key, "unknown");
  assert.equal(spec.lottieAsset, null);

  const unrecognized = getWeatherAnimationSpec("Unusual Solar Flare", 999);
  assert.equal(unrecognized.key, "unknown");
});

test("every referenced Lottie JSON asset exists on disk and parses cleanly", () => {
  const sampleConditions = [
    "Clear sky",
    "Cloudy",
    "Overcast",
    "Moderate rain",
    "Thunderstorm",
    "Snow",
    "Fog",
  ];
  const checked = new Set();

  for (const cond of sampleConditions) {
    const spec = getWeatherAnimationSpec(cond);
    assert.ok(spec.lottieAsset, `Expected Lottie asset for ${cond}`);
    if (checked.has(spec.lottieAsset)) continue;
    checked.add(spec.lottieAsset);

    const filePath = path.join(PUBLIC_DIR, spec.lottieAsset.replace(/^\//, ""));
    assert.ok(fs.existsSync(filePath), `Missing Lottie asset at ${filePath}`);
    const parsed = JSON.parse(fs.readFileSync(filePath, "utf-8"));
    assert.ok(Array.isArray(parsed.layers) && parsed.layers.length > 0);
  }
});
