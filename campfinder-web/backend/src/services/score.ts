// Port of the CLI's score.py + tenure.py. Same rules, same constants, same
// projection, so a given input ranks the same as `python campfinder.py`.
import type { Campsite, Geometry, ScoredCampsite, SearchConfig, SearchRequest, Tenure, TenurePolygon } from "../types.ts";
import {
  MAX_RESULTS,
  TAG_WEIGHTS,
  TENURE_BONUS,
  TENURE_CHECK_ORDER,
  WIKICAMPS_DEGREE_MARGIN,
  WIKICAMPS_EXCLUSION_RADIUS_M,
} from "../config.ts";

type XY = [number, number];

// EPSG:3577 (GDA94 / Australian Albers, GRS80 ellipsoid): the CLI measures river
// and bush distances in this projection, so we do too. Snyder, Map Projections p.101.
const RAD = Math.PI / 180;
const A = 6378137;
const F = 1 / 298.257222101;
const E2 = F * (2 - F);
const E = Math.sqrt(E2);
const q = (phi: number) => {
  const s = Math.sin(phi);
  return (1 - E2) * (s / (1 - E2 * s * s) - Math.log((1 - E * s) / (1 + E * s)) / (2 * E));
};
const m = (phi: number) => Math.cos(phi) / Math.sqrt(1 - E2 * Math.sin(phi) ** 2);
const P1 = -18 * RAD;
const P2 = -36 * RAD;
const LON0 = 132 * RAD;
const N = (m(P1) ** 2 - m(P2) ** 2) / (q(P2) - q(P1));
const C = m(P1) ** 2 + N * q(P1);
const RHO0 = (A * Math.sqrt(C)) / N; // q(lat0 = 0) is 0

export function albers(lat: number, lng: number): XY {
  const rho = (A * Math.sqrt(C - N * q(lat * RAD))) / N;
  const theta = N * (lng * RAD - LON0);
  return [rho * Math.sin(theta), RHO0 - rho * Math.cos(theta)];
}

function segDist2(p: XY, a: XY, b: XY): number {
  const dx = b[0] - a[0];
  const dy = b[1] - a[1];
  const len2 = dx * dx + dy * dy;
  const t = len2 ? Math.max(0, Math.min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / len2)) : 0;
  const ex = p[0] - a[0] - t * dx;
  const ey = p[1] - a[1] - t * dy;
  return ex * ex + ey * ey;
}

// Distance to a polyline. closed adds the last->first edge, like a shapely polygon boundary.
function pathDist(p: XY, path: XY[], closed: boolean): number {
  let d2 = closed ? segDist2(p, path[path.length - 1], path[0]) : Infinity;
  for (let i = 1; i < path.length; i++) d2 = Math.min(d2, segDist2(p, path[i - 1], path[i]));
  return Math.sqrt(d2);
}

// Even-odd ray cast; works on (x, y) or (lat, lng) as long as both args agree.
export function inRing(p: XY, ring: XY[]): boolean {
  let inside = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const [xi, yi] = ring[i];
    const [xj, yj] = ring[j];
    if (yi > p[1] !== yj > p[1] && p[0] < ((xj - xi) * (p[1] - yi)) / (yj - yi) + xi) inside = !inside;
  }
  return inside;
}

export function haversineM(lat1: number, lng1: number, lat2: number, lng2: number): number {
  const a =
    Math.sin(((lat2 - lat1) * RAD) / 2) ** 2 +
    Math.cos(lat1 * RAD) * Math.cos(lat2 * RAD) * Math.sin(((lng2 - lng1) * RAD) / 2) ** 2;
  return 2 * 6371008.8 * Math.asin(Math.sqrt(a));
}

const round1 = (x: number) => Math.round(x * 10) / 10;
const round3 = (x: number) => Math.round(x * 1000) / 1000;

// Even-odd across outer ring + holes: inside the outer ring and not in a hole.
const inPolygon = (p: XY, rings: XY[][]) => rings.reduce((inside, r) => inside !== inRing(p, r), false);

export function classifyTenure(lat: number, lng: number, tenure: TenurePolygon[]): Tenure {
  for (const t of TENURE_CHECK_ORDER) {
    if (tenure.some((p) => p.tenure === t && inPolygon([lat, lng], p.rings))) return t;
  }
  return "unknown";
}

// wiki: WikiCamps coords already rounded to 3 dp, as the CLI stores them.
function isWikiExcluded(lat: number, lng: number, wiki: Geometry): boolean {
  const latR = round3(lat);
  const lngR = round3(lng);
  return wiki.some(
    ([wl, wg]) =>
      Math.abs(wl - latR) <= WIKICAMPS_DEGREE_MARGIN &&
      Math.abs(wg - lngR) <= WIKICAMPS_DEGREE_MARGIN &&
      haversineM(lat, lng, wl, wg) <= WIKICAMPS_EXCLUSION_RADIUS_M,
  );
}

function tagBonus(tags: Record<string, string>, max: number): number {
  let bonus = 0;
  for (const [key, weight] of Object.entries(TAG_WEIGHTS)) {
    const [k, v] = key.split("=");
    if (v === undefined ? Object.hasOwn(tags, k) : tags[k] === v) bonus += weight;
  }
  return Math.max(0, Math.min(max, bonus));
}

// null = hard excluded. score is raw here; scoreAll normalises it.
function scoreSite(
  config: SearchConfig,
  site: Campsite,
  waterways: XY[][],
  forests: XY[][],
  tenure: Tenure,
  wikiExcluded: boolean,
): ScoredCampsite | null {
  const { tags } = site;
  const feeTag = tags.fee;
  if (tenure === "private") return null;
  if (wikiExcluded) return null; // CLI unmarked_only=true
  if (tags.name) return null; // CLI unnamed_only=true: a named site is already discovered
  if (config.feeFilter === "free" && feeTag === "yes") return null;
  if (config.feeFilter === "paid" && feeTag === "no") return null;

  const pt = albers(site.lat, site.lng);

  let riverDistM: number | null = null;
  let river = 0;
  if (config.nearRiver && waterways.length) {
    riverDistM = Infinity;
    for (const w of waterways) riverDistM = Math.min(riverDistM, pathDist(pt, w, false));
    if (riverDistM <= config.maxRiverM) river = config.weights.river * (1 - riverDistM / config.maxRiverM);
  }

  let bushDistM: number | null = null;
  let bush = 0;
  if (config.nearBush && forests.length) {
    bushDistM = Infinity;
    for (const f of forests) bushDistM = Math.min(bushDistM, inRing(pt, f) ? 0 : pathDist(pt, f, true));
    if (bushDistM <= config.maxBushM) bush = config.weights.bush * (1 - bushDistM / config.maxBushM);
  }

  const tenureScore = TENURE_BONUS[tenure];
  const tagsScore = tagBonus(tags, config.weights.tags);

  return {
    id: site.id,
    lat: site.lat,
    lng: site.lng,
    name: tags.name ?? "Unnamed location",
    score: round1(river + bush + tenureScore + tagsScore),
    riverDistM: riverDistM === null ? null : Math.round(riverDistM),
    bushDistM: bushDistM === null ? null : Math.round(bushDistM),
    tenure,
    fee: feeTag === "yes" ? "paid" : feeTag === "no" ? "free" : "unknown",
    scoreBreakdown: { river: round1(river), bush: round1(bush), tenure: tenureScore, tags: round1(tagsScore) },
  };
}

// Top MAX_RESULTS sites with score > 0, best first, scores rescaled so the top one is 100.
export function scoreAll(req: SearchRequest, tenure: TenurePolygon[]): ScoredCampsite[] {
  // ponytail: brute force over every vertex, ~0.8 s for a 75 km Tasmanian search
  // (most of it tenure point-in-polygon). Add per-polygon bbox pruning if 500 km
  // searches get near the 10 s limit.
  const project = (g: Geometry) => g.map(([lat, lng]) => albers(lat, lng));
  const waterways = req.waterways.filter((g) => g.length >= 2).map(project);
  // ponytail: shapely also drops invalid (self-intersecting) forest polygons; we keep them.
  const forests = req.forests.filter((g) => g.length >= 3).map(project);
  const wiki: Geometry = req.wikicamps.map(([lat, lng]) => [round3(lat), round3(lng)]);

  const results: ScoredCampsite[] = [];
  for (const site of req.campsites) {
    const scored = scoreSite(
      req.config,
      site,
      waterways,
      forests,
      classifyTenure(site.lat, site.lng, tenure),
      isWikiExcluded(site.lat, site.lng, wiki),
    );
    if (scored && scored.score > 0) results.push(scored);
  }

  results.sort((a, b) => b.score - a.score);
  const top = results.slice(0, MAX_RESULTS);
  const max = top[0]?.score ?? 0;
  if (max > 0) for (const r of top) r.score = round1((r.score / max) * 100);
  return top;
}
