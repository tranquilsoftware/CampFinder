import { test } from "node:test";
import assert from "node:assert/strict";
import type { SearchResponse } from "../types.ts";
import { handleSearch, parseConfig, parseRequest } from "./search.ts";
import { handleListProxy } from "./list-proxy.ts";
import { bboxAround, toCampsites, toGeometries } from "../services/overpass.ts";

const valid = {
  origin: { name: "Golconda", lat: -41.2007, lng: 147.2969 },
  maxDistKm: 75,
  nearRiver: true,
  maxRiverM: 5000,
  nearBush: true,
  maxBushM: 5000,
  feeFilter: "any",
  weights: { river: 40, bush: 30, tags: 20 },
  dataToggles: { osm: true, list: false, wikicamps: false }, // list off: no network
};

const validRequest = {
  config: valid,
  campsites: [
    { id: "node/2", lat: -41.25, lng: 147.3, tags: {} }, // ~5.5 km from the river: scores 0, dropped
    { id: "node/3", lat: -41.21, lng: 147.3, tags: {} }, // ~1.1 km
    { id: "node/1", lat: -41.2, lng: 147.3, tags: {} }, // on the river
  ],
  waterways: [[[-41.2, 147.29], [-41.2, 147.31]]],
  forests: [],
  wikicamps: [],
};

const post = (handler: (r: Request) => Promise<Response>, body: string) =>
  handler(new Request("http://x/api", { method: "POST", body }));

test("parseConfig accepts a valid config and names every bad field", () => {
  assert.equal(typeof parseConfig(valid), "object");
  const err = parseConfig({ ...valid, maxDistKm: 1000, weights: { river: 5 }, origin: undefined });
  assert.equal(typeof err, "string");
  for (const f of ["maxDistKm", "weights.river", "weights.bush", "origin.lat"]) {
    assert.ok((err as string).includes(f), f);
  }
  assert.equal(typeof parseConfig(null), "string");
});

test("parseRequest checks the pre-fetched layers", () => {
  assert.equal(typeof parseRequest(validRequest), "object");
  const err = parseRequest({ ...validRequest, campsites: [{ id: 1 }], waterways: [[[1, "x"]]], wikicamps: undefined });
  assert.equal(err, "invalid or missing: campsites, waterways, wikicamps");
  assert.match(parseRequest({ ...validRequest, config: {} }) as string, /^config: /);
});

test("handleSearch rejects bad input without hitting the network", async () => {
  assert.equal((await post(handleSearch, "not json")).status, 400);
  assert.equal((await post(handleSearch, "{}")).status, 400);
  assert.equal((await handleSearch(new Request("http://x/api/search"))).status, 405);
});

test("handleSearch scores pre-fetched data, nearest the river first", async () => {
  const res = await post(handleSearch, JSON.stringify(validRequest));
  assert.equal(res.status, 200);
  const body = (await res.json()) as SearchResponse;
  assert.deepEqual(body.results.map((r) => r.id), ["node/1", "node/3"]);
  assert.deepEqual([body.results[0].score, body.results[0].riverDistM, body.results[0].bushDistM], [100, 0, null]);
  assert.ok(body.results[1].score < 100 && body.results[1].riverDistM! > 1000);
  assert.equal(body.results[0].tenure, "unknown"); // LIST toggled off
  assert.equal(body.metadata.tenure_count, 0);
  assert.equal(typeof body.metadata.elapsed_ms, "number");
});

test("handleSearch still answers when LIST is down, and says private land wasn't excluded", async (t) => {
  t.mock.method(globalThis, "fetch", async () => {
    throw new Error("down");
  });
  const req = { ...validRequest, config: { ...valid, dataToggles: { ...valid.dataToggles, list: true } } };
  const res = await post(handleSearch, JSON.stringify(req));
  assert.equal(res.status, 200);
  const body = (await res.json()) as SearchResponse;
  assert.equal(body.metadata.tenure_error, "LIST fetch failed: down");
  assert.deepEqual(body.results.map((r) => r.tenure), ["unknown", "unknown"]);
});

test("handleListProxy validates points without hitting the network", async () => {
  assert.equal((await post(handleListProxy, JSON.stringify({ points: [[1, "x"]] }))).status, 400);
  assert.equal((await post(handleListProxy, "{}")).status, 400);
  const empty = await post(handleListProxy, JSON.stringify({ points: [] }));
  assert.deepEqual(await empty.json(), { tenure: [] });
});

test("toCampsites reads node coords and way centers, skips the rest", () => {
  const out = toCampsites([
    { type: "node", id: 1, lat: -41, lon: 147, tags: { fee: "no" } },
    { type: "way", id: 1, center: { lat: -42, lon: 148 } },
    { type: "relation", id: 9 },
  ]);
  assert.deepEqual(out, [
    { id: "node/1", lat: -41, lng: 147, tags: { fee: "no" } },
    { id: "way/1", lat: -42, lng: 148, tags: {} },
  ]);
});

test("toGeometries turns out-geom ways into [lat, lng] paths", () => {
  const out = toGeometries([
    { type: "way", id: 1, geometry: [{ lat: -41, lon: 147 }, null, { lat: -41.1, lon: 147.1 }] },
    { type: "way", id: 2 },
  ]);
  assert.deepEqual(out, [[[-41, 147], [-41.1, 147.1]], []]);
});

test("bboxAround is centred on the origin and wider in lng away from the equator", () => {
  const b = bboxAround(-41.2, 147.3, 50);
  assert.ok(Math.abs((b.s + b.n) / 2 - -41.2) < 1e-3);
  assert.ok(b.e - b.w > b.n - b.s);
});
