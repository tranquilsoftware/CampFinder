import type { ScoredCampsite, Tenure } from "../../backend/src/types";

// Re-exported, not copied: the backend owns the API contract. Type-only, so nothing is bundled.
export type {
  Campsite,
  Fee,
  Geometry,
  LatLng,
  ScoredCampsite,
  SearchConfig,
  SearchRequest,
  SearchResponse,
  Tenure,
} from "../../backend/src/types";

// A result as displayed: rank by score after the fee filter, distance from the searched origin.
export type Row = ScoredCampsite & { rank: number; distKm: number };

// Colours match the CLI map (config.py TENURE_COLORS). Leaflet needs JS colour values, so this is the one source.
export const TENURE: Record<Tenure, { label: string; color: string }> = {
  forest: { label: "State forest", color: "#27ae60" },
  crown: { label: "Crown land", color: "#1abc9c" },
  np: { label: "National park", color: "#f39c12" },
  private: { label: "Private", color: "#e74c3c" },
  unknown: { label: "Unknown", color: "#7f8c8d" },
};

export const fmtM = (m: number | null) => (m === null ? "–" : m < 1000 ? `${m} m` : `${(m / 1000).toFixed(1)} km`);
