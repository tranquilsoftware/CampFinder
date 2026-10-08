// Browser-side OSM fetching: builds the OSM half of a SearchRequest. The backend
// no longer calls Overpass. Phase 3 moves this into the frontend; until then
// src/e2e.ts uses it to play the browser's part.
//
// Browser-safe: form body + no custom headers = a CORS "simple" request, no preflight.
import type { BBox, Campsite, Geometry, SearchConfig } from "../types.ts";
import { OVERPASS_TIMEOUT_S, OVERPASS_URLS } from "../config.ts";

type OsmElement = {
  type: string;
  id: number;
  lat?: number;
  lon?: number;
  center?: { lat: number; lon: number };
  geometry?: ({ lat: number; lon: number } | null)[];
  tags?: Record<string, string>;
};

// headers: browsers send their own User-Agent. Node must pass one or Overpass answers 406.
export async function overpass(body: string, bbox: BBox, headers: HeadersInit = {}): Promise<OsmElement[]> {
  const query =
    `[out:json][timeout:${OVERPASS_TIMEOUT_S}][bbox:${bbox.s},${bbox.w},${bbox.n},${bbox.e}];\n` + body;
  const errors: string[] = [];
  for (const url of OVERPASS_URLS) {
    try {
      const res = await fetch(url, {
        method: "POST",
        body: new URLSearchParams({ data: query }),
        headers: { Accept: "application/json", ...headers },
        signal: AbortSignal.timeout((OVERPASS_TIMEOUT_S + 10) * 1000),
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const json = (await res.json()) as { elements?: OsmElement[]; remark?: string };
      // Overpass reports server-side timeouts as 200 + partial data + a remark.
      if (json.remark?.includes("error")) throw new Error(json.remark);
      return json.elements ?? [];
    } catch (err) {
      const e = err as Error & { cause?: { code?: string } };
      errors.push(`${new URL(url).host}: ${e.cause?.code ?? e.message}`);
    }
  }
  throw new Error(`Overpass failed: ${errors.join("; ")}`);
}

// Unmarked terrain only (the CLI's unmarked_only=true default). Known
// tourism=camp_site nodes are deliberately not queried.
const CANDIDATE_QUERY = `(
  node["natural"="flat"];
  node["leisure"="picnic_site"];
  node["amenity"="shelter"];
  way["natural"="grassland"];
  way["natural"="heath"];
  way["landuse"="grass"];
);
out center tags;`;

const WATERWAY_QUERY = `way["waterway"~"river|stream|creek|canal"];
out geom;`;

const FOREST_QUERY = `(
  way["natural"="wood"];
  way["landuse"="forest"];
  way["natural"="scrub"];
  way["natural"="heath"];
);
out geom;`;

// One query at a time, like the CLI: Overpass gives each IP ~2 slots and 429s the rest.
export async function fetchOsm(
  config: SearchConfig,
  headers?: HeadersInit,
): Promise<{ campsites: Campsite[]; waterways: Geometry[]; forests: Geometry[] }> {
  const box = bboxAround(config.origin.lat, config.origin.lng, config.maxDistKm);
  const { osm } = config.dataToggles;
  const campsites = toCampsites(await overpass(CANDIDATE_QUERY, box, headers));
  const waterways = osm && config.nearRiver ? toGeometries(await overpass(WATERWAY_QUERY, box, headers)) : [];
  const forests = osm && config.nearBush ? toGeometries(await overpass(FOREST_QUERY, box, headers)) : [];
  return { campsites, waterways, forests };
}

export function toCampsites(elements: OsmElement[]): Campsite[] {
  const out: Campsite[] = [];
  for (const el of elements) {
    const lat = el.lat ?? el.center?.lat;
    const lng = el.lon ?? el.center?.lon;
    if (lat === undefined || lng === undefined) continue;
    out.push({ id: `${el.type}/${el.id}`, lat, lng, tags: el.tags ?? {} });
  }
  return out;
}

export function toGeometries(elements: OsmElement[]): Geometry[] {
  return elements.map((el) => (el.geometry ?? []).filter((p) => p !== null).map((p) => [p.lat, p.lon]));
}

// Square box of half-width km around the origin, rounded to ~11 m so nearby
// origins share a cache key.
export function bboxAround(lat: number, lng: number, km: number): BBox {
  const dLat = km / 111.32;
  const dLng = km / (111.32 * Math.cos((lat * Math.PI) / 180));
  const r = (v: number) => Math.round(v * 1e4) / 1e4;
  return { s: r(lat - dLat), w: r(lng - dLng), n: r(lat + dLat), e: r(lng + dLng) };
}
