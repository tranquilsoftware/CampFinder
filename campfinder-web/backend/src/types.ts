export type SearchConfig = {
  origin: { name: string; lat: number; lng: number };
  maxDistKm: number; // 5-500
  nearRiver: boolean;
  maxRiverM: number; // 10-5000
  nearBush: boolean;
  maxBushM: number; // 10-5000
  feeFilter: "free" | "paid" | "any";
  weights: { river: number; bush: number; tags: number }; // each 10-50
  dataToggles: { osm: boolean; list: boolean; wikicamps: boolean };
};

export type Tenure = "forest" | "crown" | "np" | "private" | "unknown";
export type Fee = "free" | "paid" | "unknown";

export type LatLng = [lat: number, lng: number];
// Vertices of one OSM way (waterway line or forest outline), in order.
export type Geometry = LatLng[];

// Raw OSM candidate, as the browser sends it.
export type Campsite = {
  id: string; // "node/123" | "way/456"; OSM ids are only unique per element type
  lat: number;
  lng: number;
  tags: Record<string, string>;
};

// The browser fetches the OSM and WikiCamps layers itself and posts them here.
export type SearchRequest = {
  config: SearchConfig;
  campsites: Campsite[];
  waterways: Geometry[];
  forests: Geometry[];
  wikicamps: LatLng[];
};

export type ScoredCampsite = {
  id: string;
  lat: number;
  lng: number;
  name: string;
  score: number; // 0-100, top result = 100
  riverDistM: number | null;
  bushDistM: number | null;
  tenure: Tenure;
  fee: Fee;
  scoreBreakdown: { river: number; bush: number; tenure: number; tags: number }; // raw, before normalising
};

export type SearchResponse = {
  results: ScoredCampsite[];
  // tenure_error is set when LIST failed: every site is "unknown" tenure and
  // private land is NOT excluded. The UI should say so.
  metadata: { elapsed_ms: number; tenure_count: number; tenure_error?: string };
};

// One LIST tenure polygon: outer ring, then holes. The CLI dropped holes, which
// turns a road-reserve network (one ring around ~1800 holes) into a solid block.
export type TenurePolygon = { tenure: Tenure; rings: Geometry[] };

export type BBox = { s: number; w: number; n: number; e: number };
