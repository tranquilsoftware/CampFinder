import { getTenure } from "../services/list.ts";
import { isLatLng, jsonError } from "./search.ts";

// Keeps this from being an open relay that hammers LIST.
const MAX_POINTS = 5000;

// POST { points: [lat, lng][] } -> { tenure: TenurePolygon[] }: the classified LIST
// polygons under those points, same data /api/search scores with. Upstream headers
// (LIST's credentialed CORS) are not forwarded.
export async function handleListProxy(req: Request): Promise<Response> {
  if (req.method !== "POST") return jsonError(405, "POST { points: [lat, lng][] } as JSON");

  let body: any;
  try {
    body = await req.json();
  } catch {
    return jsonError(400, "body must be JSON");
  }
  const points = body?.points;
  if (!Array.isArray(points) || points.length > MAX_POINTS || !points.every(isLatLng)) {
    return jsonError(400, `points must be an array of up to ${MAX_POINTS} [lat, lng] pairs`);
  }

  try {
    return Response.json({ tenure: await getTenure(points) });
  } catch (err) {
    return jsonError(502, `LIST fetch failed: ${(err as Error).message}`);
  }
}
