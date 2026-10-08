import { test } from "node:test";
import assert from "node:assert/strict";
import type { Geometry, SearchConfig, SearchRequest, TenurePolygon } from "../types.ts";
import { classifyTenure, scoreAll } from "./score.ts";
import { classify, toTenurePolygons } from "./list.ts";

// [lat, lng] square ring.
const sq = (s: number, n: number, w: number, e: number): Geometry => [[s, w], [s, e], [n, e], [n, w]];

const tenure: TenurePolygon[] = [
  { tenure: "forest", rings: [sq(-41.215, -41.205, 147.3, 147.31)] },
  { tenure: "private", rings: [sq(-41.215, -41.205, 147.32, 147.33)] },
  { tenure: "crown", rings: [sq(-41.225, -41.216, 147.3, 147.33)] },
  { tenure: "np", rings: [sq(-41.24, -41.23, 147.3, 147.33)] },
];

const base: SearchConfig = {
  origin: { name: "Golconda", lat: -41.2007, lng: 147.2969 },
  maxDistKm: 50,
  nearRiver: true,
  maxRiverM: 5000,
  nearBush: true,
  maxBushM: 5000,
  feeFilter: "any",
  weights: { river: 40, bush: 30, tags: 20 },
  dataToggles: { osm: true, list: true, wikicamps: true },
};

const request = (config: SearchConfig): SearchRequest => ({
  config,
  campsites: [
    { id: "A", lat: -41.206, lng: 147.305, tags: { drinking_water: "yes", toilets: "yes" } }, // forest tenure, in bush
    { id: "B", lat: -41.21, lng: 147.325, tags: {} }, // private: excluded
    { id: "C", lat: -41.21, lng: 147.305, tags: { name: "Camp" } }, // named: excluded
    { id: "D", lat: -41.2205, lng: 147.315, tags: {} }, // 55 m from a WikiCamps site: excluded
    { id: "E", lat: -41.2195, lng: 147.305, tags: { fee: "yes" } },
    { id: "F", lat: -41.2235, lng: 147.325, tags: { access: "private" } }, // tag bonus clamps to 0
    { id: "G", lat: -41.235, lng: 147.315, tags: {} }, // national park penalty
    { id: "H", lat: -41.19, lng: 147.34, tags: { shelter: "yes", access: "yes", website: "x", fee: "no" } },
  ],
  waterways: [[[-41.2, 147.3], [-41.2, 147.32]]],
  forests: [sq(-41.215, -41.205, 147.3, 147.31)],
  wikicamps: [[-41.221, 147.315]],
});

// [id, score, riverDistM, bushDistM, tenure, fee, [river, bush, tenure, tags]], produced by
// running the CLI's score.score_all (shapely + pyproj) on this same fixture.
const pythonLoose = [
  ["A", 100.0, 652, 0, "forest", "unknown", [34.8, 30.0, 25, 13]],
  ["E", 58.5, 2120, 489, "crown", "paid", [23.0, 27.1, 10, 0]],
  ["H", 52.0, 2030, 3044, "unknown", "free", [23.8, 11.7, 0, 18]],
  ["F", 48.4, 2590, 1583, "crown", "unknown", [19.3, 20.5, 10, 0]],
  ["G", 11.0, 3805, 2216, "np", "unknown", [9.6, 16.7, -15, 0]],
];
const pythonTight = [
  ["A", 100.0, 652, 0, "forest", "unknown", [0.0, 10.0, 25, 13]],
  ["H", 37.5, 2030, 3044, "unknown", "free", [0.0, 0.0, 0, 18]],
  ["F", 20.8, 2590, 1583, "crown", "unknown", [0.0, 0.0, 10, 0]],
];

const flat = (config: SearchConfig) =>
  scoreAll(request(config), tenure).map((r) => [
    r.id,
    r.score,
    r.riverDistM,
    r.bushDistM,
    r.tenure,
    r.fee,
    [r.scoreBreakdown.river, r.scoreBreakdown.bush, r.scoreBreakdown.tenure, r.scoreBreakdown.tags],
  ]);

test("scoreAll matches the Python CLI: ranks, scores, distances, tenure, excludes", () => {
  assert.deepEqual(flat(base), pythonLoose);
});

test("scoreAll matches the Python CLI with tight limits, free-only, other weights", () => {
  // E drops on fee=yes; G drops because river and bush score 0 and np is -15.
  const tight = { ...base, feeFilter: "free", maxRiverM: 500, maxBushM: 1000, weights: { river: 50, bush: 10, tags: 30 } };
  assert.deepEqual(flat(tight as SearchConfig), pythonTight);
});

test("tenure holes are not part of the polygon", () => {
  const withHole: TenurePolygon[] = [{ tenure: "private", rings: [sq(-41.3, -41.1, 147.1, 147.5), sq(-41.25, -41.15, 147.2, 147.4)] }];
  assert.equal(classifyTenure(-41.2, 147.3, withHole), "unknown"); // in the hole
  assert.equal(classifyTenure(-41.28, 147.3, withHole), "private"); // in the ring
});

test("LIST features: CLI keyword classes, [lng,lat] -> [lat,lng], multipolygon parts kept", () => {
  const cases: [string, string][] = [
    ["Private Freehold", "private"],
    ["Casement", "private"],
    ["Authority Freehold", "private"], // "freehold" (private) is checked before "authority" (crown)
    ["Permanent Timber Production Zone Land", "forest"],
    ["Future Potential Production Forest (HEC)", "forest"],
    ["National Park", "np"],
    ["Public Reserve", "np"],
    ["Crown Land", "crown"],
    ["Local Government", "crown"], // unmatched -> crown
  ];
  for (const [cls, want] of cases) assert.equal(classify({ TEN_CLASS: cls, FEAT_NAME: null, ACT: null }), want, cls);

  const ring = [[147, -41], [148, -41], [148, -42], [147, -41]];
  const out = toTenurePolygons([
    { properties: { TEN_CLASS: "National Park" }, geometry: { type: "MultiPolygon", coordinates: [[ring], [ring, ring]] } },
    { properties: { TEN_CLASS: "Crown Land" }, geometry: null },
  ]);
  assert.equal(out.length, 2);
  assert.deepEqual(out[0], { tenure: "np", rings: [[[-41, 147], [-41, 148], [-42, 148], [-41, 147]]] });
  assert.equal(out[1].rings.length, 2);
});
