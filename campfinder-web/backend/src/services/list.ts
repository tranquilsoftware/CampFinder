import { createHash } from "node:crypto";
import type { LatLng, Tenure, TenurePolygon } from "../types.ts";
import { LIST_CLASSIFY, LIST_TIMEOUT_MS, LIST_WFS_URL, TTL_LIST_MS, USER_AGENT } from "../config.ts";
import { cached } from "../cache.ts";

type Props = Record<string, string | null | undefined>;
type Feature = {
  properties?: Props | null;
  geometry?: { type: string; coordinates: number[][][] | number[][][][] } | null;
};

// LIST tenure polygons containing any of the points, classified with the CLI's rules.
//
// The CLI queries by search bbox. A 75 km bbox holds ~13k tenure polygons; LIST
// returns at most 2000 of them (an arbitrary ~15%) and takes ~12 s doing it. Asking
// for the polygons under the candidate points returns every polygon that can change
// a classification (~90 for that search) in ~6 s.
export async function getTenure(points: LatLng[]): Promise<TenurePolygon[]> {
  if (!points.length) return [];
  const key = "tenure:" + createHash("sha1").update(JSON.stringify(points)).digest("hex");
  return (await cached(key, TTL_LIST_MS, () => fetchTenure(points))).value;
}

// ponytail: one attempt, no retry like the CLI has. A retry doesn't fit in Netlify's 10 s.
async function fetchTenure(points: LatLng[]): Promise<TenurePolygon[]> {
  const res = await fetch(LIST_WFS_URL, {
    method: "POST", // a few hundred points overflow a GET URL
    headers: { "User-Agent": USER_AGENT },
    body: new URLSearchParams({
      where: "1=1",
      geometry: JSON.stringify({ points: points.map(([lat, lng]) => [lng, lat]), spatialReference: { wkid: 4326 } }),
      geometryType: "esriGeometryMultipoint",
      spatialRel: "esriSpatialRelIntersects",
      inSR: "4326",
      outSR: "4326",
      outFields: "TEN_CLASS,FEAT_NAME,ACT",
      returnGeometry: "true",
      // ~1 m generalisation: 200k vertices instead of 400k, same answers as full geometry.
      // 0.0001 (~10 m) is 1 s faster but collapses narrow road reserves (Casement =
      // private) and let 16 of 453 private Golconda sites through.
      maxAllowableOffset: "0.00001",
      geometryPrecision: "6",
      f: "geojson",
    }),
    signal: AbortSignal.timeout(LIST_TIMEOUT_MS),
  });
  if (!res.ok) throw new Error(`LIST HTTP ${res.status}`);
  const json = (await res.json()) as { features?: Feature[]; error?: { message?: string } };
  if (json.error) throw new Error(`LIST: ${json.error.message}`);
  return toTenurePolygons(json.features ?? []);
}

// GeoJSON [lng, lat] -> [lat, lng]. MultiPolygons become one entry per part.
export function toTenurePolygons(features: Feature[]): TenurePolygon[] {
  const out: TenurePolygon[] = [];
  for (const f of features) {
    const g = f.geometry;
    const polys = g?.type === "Polygon" ? [g.coordinates] : g?.type === "MultiPolygon" ? g.coordinates : [];
    const tenure = classify(f.properties ?? {});
    for (const rings of polys as number[][][][]) {
      out.push({ tenure, rings: rings.map((r) => r.map(([lng, lat]) => [lat, lng])) });
    }
  }
  return out;
}

export function classify(p: Props): Tenure {
  const text = [p.TEN_CLASS, p.FEAT_NAME, p.ACT].map((v) => String(v ?? "").toLowerCase()).join(" ");
  return LIST_CLASSIFY.find(([, words]) => words.some((w) => text.includes(w)))?.[0] ?? "crown";
}
