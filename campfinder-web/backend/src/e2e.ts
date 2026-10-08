// Live end-to-end check, playing the browser's part:
//   Overpass (fetched here) -> POST /api/search -> backend fetches LIST + scores -> ranked results.
// `npm run dev` in one terminal, `npm run e2e` in another.
// API=https://<site>.netlify.app npm run e2e checks a deploy instead.
// The npm script raises Node's 250 ms per-address connect timeout: from Australia
// overpass-api.de is ~370 ms away and one of its two IPs is unreachable, so Node
// gives up on both. Browsers don't have this problem.
import assert from "node:assert/strict";
import type { SearchConfig, SearchRequest, SearchResponse, TenurePolygon } from "./types.ts";
import { USER_AGENT } from "./config.ts";
import { fetchOsm } from "./services/overpass.ts";

const API = process.env.API ?? "http://localhost:8787";
const config: SearchConfig = {
  origin: { name: "Golconda", lat: -41.2007, lng: 147.2969 },
  maxDistKm: 75,
  nearRiver: true,
  maxRiverM: 5000,
  nearBush: true,
  maxBushM: 5000,
  feeFilter: "any",
  weights: { river: 40, bush: 30, tags: 20 },
  dataToggles: { osm: true, list: true, wikicamps: false }, // WikiCamps CSV URL is a 404
};

let t = Date.now();
const osm = await fetchOsm(config, { "User-Agent": USER_AGENT }); // a browser sends its own UA
const request: SearchRequest = { config, ...osm, wikicamps: [] };
const bytes = JSON.stringify(request).length;
console.log(
  `overpass: ${osm.campsites.length} campsites, ${osm.waterways.length} waterways, ` +
    `${osm.forests.length} forests in ${Date.now() - t} ms; request body ${(bytes / 1e6).toFixed(1)} MB`,
);

t = Date.now();
const res = await fetch(`${API}/api/search`, {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(request),
});
const body = (await res.json()) as SearchResponse;
assert.equal(res.status, 200, JSON.stringify(body));
const { results, metadata } = body;
console.log(`search: ${results.length} results in ${Date.now() - t} ms round trip`, metadata);
assert.equal(metadata.tenure_error, undefined, "LIST failed");
assert.ok(metadata.tenure_count > 0, "no tenure polygons");
assert.ok(results.length > 0 && results.length <= 50);
assert.equal(results[0].score, 100);
assert.ok(results.every((r, i) => i === 0 || results[i - 1].score >= r.score), "not sorted");
assert.ok(results.every((r) => r.tenure !== "private"), "private land in results");
console.table(
  results.slice(0, 10).map(({ id, score, riverDistM, bushDistM, tenure, scoreBreakdown: b }) => ({
    id, score, river_m: riverDistM, bush_m: bushDistM, tenure, raw: `${b.river} + ${b.bush} + ${b.tenure} + ${b.tags}`,
  })),
);

t = Date.now();
const points = osm.campsites.slice(0, 25).map((c) => [c.lat, c.lng]);
const lp = await fetch(`${API}/api/list-proxy`, { method: "POST", body: JSON.stringify({ points }) });
const { tenure } = (await lp.json()) as { tenure: TenurePolygon[] };
assert.equal(lp.status, 200);
assert.ok(tenure.length > 0);
console.log(`list-proxy: ${tenure.length} polygons for ${points.length} points in ${Date.now() - t} ms`);
console.log("e2e OK");
