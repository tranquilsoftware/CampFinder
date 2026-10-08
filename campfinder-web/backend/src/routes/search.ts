import type { SearchConfig, SearchRequest, SearchResponse, TenurePolygon } from "../types.ts";
import { getTenure } from "../services/list.ts";
import { scoreAll } from "../services/score.ts";

// Web-standard Request -> Response so the same handler runs under node:http
// (src/index.ts) and as a Netlify Function.
export async function handleSearch(req: Request): Promise<Response> {
  const started = Date.now();
  if (req.method !== "POST") return jsonError(405, "POST a SearchRequest as JSON");

  let body: unknown;
  try {
    body = await req.json();
  } catch {
    return jsonError(400, "body must be JSON");
  }
  const request = parseRequest(body);
  if (typeof request === "string") return jsonError(400, request);

  let tenure: TenurePolygon[] = [];
  let tenure_error: string | undefined;
  if (request.config.dataToggles.list) {
    try {
      tenure = await getTenure(request.campsites.map((c) => [c.lat, c.lng]));
    } catch (err) {
      // Like the CLI, carry on without tenure. Flag it: private land is no longer excluded.
      tenure_error = `LIST fetch failed: ${(err as Error).message}`;
    }
  }

  const response: SearchResponse = {
    results: scoreAll(request, tenure),
    metadata: { elapsed_ms: Date.now() - started, tenure_count: tenure.length, tenure_error },
  };
  return Response.json(response);
}

export const jsonError = (status: number, message: string) => Response.json({ error: message }, { status });

const inRange = (v: unknown, min: number, max: number) =>
  typeof v === "number" && Number.isFinite(v) && v >= min && v <= max;
const isBool = (v: unknown) => typeof v === "boolean";
export const isLatLng = (p: unknown) =>
  Array.isArray(p) && p.length === 2 && Number.isFinite(p[0]) && Number.isFinite(p[1]);
const isLatLngs = (a: unknown) => Array.isArray(a) && a.every(isLatLng);
const isCampsite = (c: any) =>
  typeof c?.id === "string" &&
  Number.isFinite(c.lat) &&
  Number.isFinite(c.lng) &&
  typeof c.tags === "object" &&
  c.tags !== null;

// Returns an error string on bad input.
export function parseRequest(x: unknown): SearchRequest | string {
  if (typeof x !== "object" || x === null) return "body must be a JSON object";
  const r = x as any;
  const config = parseConfig(r.config);
  if (typeof config === "string") return `config: ${config}`;
  const checks: Record<string, boolean> = {
    campsites: Array.isArray(r.campsites) && r.campsites.every(isCampsite),
    waterways: Array.isArray(r.waterways) && r.waterways.every(isLatLngs),
    forests: Array.isArray(r.forests) && r.forests.every(isLatLngs),
    wikicamps: isLatLngs(r.wikicamps),
  };
  const bad = Object.keys(checks).filter((k) => !checks[k]);
  if (bad.length) return `invalid or missing: ${bad.join(", ")}`;
  return { config, campsites: r.campsites, waterways: r.waterways, forests: r.forests, wikicamps: r.wikicamps };
}

// Ranges match the CLI interview prompts. Returns an error string on bad input.
export function parseConfig(x: unknown): SearchConfig | string {
  if (typeof x !== "object" || x === null) return "must be a JSON object";
  const c = x as any;
  const checks: Record<string, boolean> = {
    "origin.name": typeof c.origin?.name === "string",
    "origin.lat": inRange(c.origin?.lat, -85, 85),
    "origin.lng": inRange(c.origin?.lng, -180, 180),
    maxDistKm: inRange(c.maxDistKm, 5, 500),
    nearRiver: isBool(c.nearRiver),
    maxRiverM: inRange(c.maxRiverM, 10, 5000),
    nearBush: isBool(c.nearBush),
    maxBushM: inRange(c.maxBushM, 10, 5000),
    feeFilter: ["free", "paid", "any"].includes(c.feeFilter),
    "weights.river": inRange(c.weights?.river, 10, 50),
    "weights.bush": inRange(c.weights?.bush, 10, 50),
    "weights.tags": inRange(c.weights?.tags, 10, 50),
    "dataToggles.osm": isBool(c.dataToggles?.osm),
    "dataToggles.list": isBool(c.dataToggles?.list),
    "dataToggles.wikicamps": isBool(c.dataToggles?.wikicamps),
  };
  const bad = Object.keys(checks).filter((k) => !checks[k]);
  return bad.length ? `invalid or missing: ${bad.join(", ")}` : (c as SearchConfig);
}
