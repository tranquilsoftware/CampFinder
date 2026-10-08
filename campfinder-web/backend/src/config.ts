import type { Tenure } from "./types.ts";

// Tried in order, one attempt each. Public instances are flaky (406/429/504/timeouts
// on 2026-10-08), so the retry goes to a different one.
export const OVERPASS_URLS = [
  "https://overpass-api.de/api/interpreter",
  "https://z.overpass-api.de/api/interpreter",
];
export const OVERPASS_TIMEOUT_S = 90;
export const USER_AGENT = "CampFinder/1.0 (https://github.com/tranquilsoftware)";

// Layer 26 = "LIST Land Tenure".
export const LIST_WFS_URL =
  "https://services.thelist.tas.gov.au/arcgis/rest/services/Public/OpenDataWFS/MapServer/26/query";
export const TTL_LIST_MS = 7 * 24 * 3600 * 1000;
// Netlify kills sync functions at 10 s. LIST takes ~6 s for a 75 km search; scoring
// needs ~1 s after it. Give up on LIST in time to still return results.
export const LIST_TIMEOUT_MS = 8000;

// Scoring constants below are copied from the CLI's config.py.
export const MAX_RESULTS = 50;

export const TAG_WEIGHTS: Record<string, number> = {
  name: 8,
  drinking_water: 8,
  toilets: 5,
  shelter: 4,
  "access=yes": 5,
  "access=permissive": 4,
  website: 3,
  "fee=no": 6,
  "fee=yes": -8,
  "access=private": -20,
};

export const TENURE_BONUS: Record<Tenure, number> = {
  forest: 25,
  crown: 10,
  np: -15,
  private: -999,
  unknown: 0,
};

// Private first: it is a hard exclude.
export const TENURE_CHECK_ORDER: Tenure[] = ["private", "forest", "crown", "np"];

// Substrings of "TEN_CLASS FEAT_NAME ACT" (lowercased). First match wins;
// anything unmatched counts as crown.
export const LIST_CLASSIFY: [Tenure, string[]][] = [
  ["forest", ["forestry", "timber", "hec", "hydro"]],
  ["np", ["parks", "pws", "wildlife", "national park", "reserve", "conservation"]],
  ["private", ["private", "freehold", "casement"]],
  ["crown", ["crown", "natural resources", "public", "authority"]],
];

export const WIKICAMPS_EXCLUSION_RADIUS_M = 200;
export const WIKICAMPS_DEGREE_MARGIN = 0.003;
