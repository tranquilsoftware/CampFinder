import type { Fee, ScoredCampsite, SearchConfig, SearchResponse, Tenure } from "./types";

const KINDS = ["Flat ground", "Picnic site", "Shelter", "Grassland", "Heath clearing"];
const TENURES: Tenure[] = ["forest", "forest", "crown", "np", "unknown", "unknown"];
const TENURE_PTS: Record<Tenure, number> = { forest: 25, crown: 10, np: -15, private: 0, unknown: 0 };

// Dev-only stand-in for POST /api/search (`npm run dev:mock`). Same origin -> same sites.
// Scoring follows the CLI's score.py shape so the UI sees realistic spreads.
export async function mockSearch(c: SearchConfig): Promise<SearchResponse> {
  let seed = Math.round(c.origin.lat * 1e4) ^ Math.round(c.origin.lng * 1e4);
  const rand = () => (seed = (Math.imul(seed, 1664525) + 1013904223) | 0) / 2 ** 32 + 0.5;
  const kmPerLng = 111.32 * Math.cos((c.origin.lat * Math.PI) / 180);
  const round1 = (v: number) => Math.round(v * 10) / 10;

  const results: ScoredCampsite[] = [];
  for (let i = 0; i < 150; i++) {
    const d = Math.sqrt(rand()) * c.maxDistKm;
    const a = rand() * 2 * Math.PI;
    const riverDistM = rand() < 0.8 ? Math.round(rand() * c.maxRiverM) : null;
    const bushDistM = rand() < 0.8 ? Math.round(rand() * c.maxBushM) : null;
    const tenure = TENURES[Math.floor(rand() * TENURES.length)];
    const fee: Fee = rand() < 0.6 ? "unknown" : rand() < 0.5 ? "free" : "paid";
    if ((c.feeFilter === "free" && fee === "paid") || (c.feeFilter === "paid" && fee === "free")) continue;

    const scoreBreakdown = {
      river: riverDistM === null ? 0 : round1(c.weights.river * (1 - riverDistM / c.maxRiverM)),
      bush: bushDistM === null ? 0 : round1(c.weights.bush * (1 - bushDistM / c.maxBushM)),
      tenure: TENURE_PTS[tenure],
      tags: Math.round(rand() * c.weights.tags),
    };
    const score = scoreBreakdown.river + scoreBreakdown.bush + scoreBreakdown.tenure + scoreBreakdown.tags;
    if (score <= 0) continue;
    results.push({
      id: `node/${100000 + i}`,
      lat: c.origin.lat + (d * Math.cos(a)) / 111.32,
      lng: c.origin.lng + (d * Math.sin(a)) / kmPerLng,
      name: `${KINDS[i % KINDS.length]} #${i}`,
      score,
      riverDistM,
      bushDistM,
      tenure,
      fee,
      scoreBreakdown,
    });
  }

  results.sort((x, y) => y.score - x.score);
  const top = results[0]?.score ?? 1;
  for (const r of results) r.score = round1((r.score / top) * 100); // CLI normalises top site to 100
  await new Promise((r) => setTimeout(r, 400));
  return { results: results.slice(0, 50), metadata: { elapsed_ms: 400, tenure_count: 0 } };
}
