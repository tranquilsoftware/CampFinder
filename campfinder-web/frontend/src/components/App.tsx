import { useMemo, useState } from "react";
import { useGeometry } from "../hooks/useGeometry";
import { useLocalStorage } from "../hooks/useLocalStorage";
import { useSearch } from "../hooks/useSearch";
import type { Row, ScoredCampsite, SearchConfig } from "../types";
import MapView from "./MapView";
import ResultsPanel from "./ResultsPanel";
import SearchForm from "./SearchForm";
import SyncStatus from "./SyncStatus";

// Mirrors the CLI's preferences.yaml defaults. Weights and data sources have no UI yet.
const DEFAULT_CONFIG: SearchConfig = {
  origin: { name: "Golconda, Tasmania", lat: -41.2007, lng: 147.2969 },
  maxDistKm: 75,
  nearRiver: true,
  maxRiverM: 5000,
  nearBush: true,
  maxBushM: 5000,
  feeFilter: "any",
  weights: { river: 40, bush: 30, tags: 20 },
  dataToggles: { osm: true, list: true, wikicamps: false },
};

const MAX_ROWS = 50;

function haversineKm(a: { lat: number; lng: number }, b: { lat: number; lng: number }) {
  const rad = Math.PI / 180;
  const h =
    Math.sin(((b.lat - a.lat) * rad) / 2) ** 2 +
    Math.cos(a.lat * rad) * Math.cos(b.lat * rad) * Math.sin(((b.lng - a.lng) * rad) / 2) ** 2;
  return 12742 * Math.asin(Math.sqrt(h));
}

// Fee filter runs client-side so changing it refines results without a new request.
// Same rule as the CLI: "free" drops paid sites, "paid" drops free ones, unknown fees stay.
// ponytail: only narrows what the server returned; widening (e.g. free -> any) needs a new search.
function toRows(results: ScoredCampsite[], origin: SearchConfig["origin"], fee: SearchConfig["feeFilter"]): Row[] {
  const excluded = fee === "free" ? "paid" : fee === "paid" ? "free" : null;
  return results
    .filter((r) => r.fee !== excluded)
    .sort((a, b) => b.score - a.score)
    .slice(0, MAX_ROWS)
    .map((r, i) => ({ ...r, rank: i + 1, distKm: haversineKm(origin, r) }));
}

export default function App() {
  const [config, setConfig] = useLocalStorage("campfinder.config.v1", DEFAULT_CONFIG);
  const { loading: geoLoading, error: geoError, ...geometry } = useGeometry();
  const { state, search } = useSearch();
  const [selected, setSelected] = useState<{ id: string } | null>(null);
  const busy = geoLoading ? "Loading map data…" : state.loading ? "Searching…" : null;
  const tenureWarning = state.metadata?.tenure_error
    ? `Land tenure unavailable (${state.metadata.tenure_error}). Private land is NOT excluded from these results.`
    : null;

  // Map and distances follow the last search sent; before any search, the form draft.
  const searched = state.config ?? config;
  const rows = useMemo(
    () => toRows(state.results, searched.origin, config.feeFilter),
    [state.results, searched.origin, config.feeFilter],
  );

  return (
    <div className="flex flex-col md:h-dvh">
      <header className="flex flex-wrap items-center justify-between gap-2 bg-emerald-900 px-4 py-2 text-white">
        <h1 className="text-lg font-bold tracking-tight">CampFinder</h1>
        <SyncStatus
          busy={busy}
          errors={[geoError, state.error].filter((e) => e !== null)}
          warning={tenureWarning}
          receivedAt={state.receivedAt}
          elapsedMs={state.metadata?.elapsed_ms ?? null}
          onRefresh={state.config ? () => search({ config: state.config!, ...geometry }) : null}
        />
      </header>

      <SearchForm
        config={config}
        onChange={setConfig}
        onSubmit={() => search({ config, ...geometry })}
        onClear={() => setConfig(DEFAULT_CONFIG)}
        busy={busy !== null}
      />

      <main className="flex flex-col md:min-h-0 md:flex-1 md:flex-row">
        <section className="h-[50vh] md:h-auto md:flex-1" aria-label="Map">
          <MapView origin={searched.origin} maxDistKm={searched.maxDistKm} rows={rows} selected={selected} />
        </section>
        <section className="border-stone-200 bg-white md:w-[44rem] md:overflow-y-auto md:border-l" aria-label="Results">
          <ResultsPanel
            rows={rows}
            searched={state.receivedAt !== null}
            selectedId={selected?.id ?? null}
            onSelect={(id) => setSelected({ id })}
          />
        </section>
      </main>
    </div>
  );
}
