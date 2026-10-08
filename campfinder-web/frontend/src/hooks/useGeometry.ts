import { useEffect, useState } from "react";
import type { SearchRequest } from "../types";

export type GeometryData = Omit<SearchRequest, "config">;
type GeometryState = GeometryData & { loading: boolean; error: string | null };

const EMPTY: GeometryData = { campsites: [], waterways: [], forests: [], wikicamps: [] };

// ponytail: serves a fixed fixture (real OSM data, 20 km around Golconda, from the CLI's cache/).
// Phase 4: take the search bbox and fetch Overpass campsites, waterways and forests plus
// public/wikicamps.json in parallel, in place of this one file.
export function useGeometry(): GeometryState {
  const [state, setState] = useState<GeometryState>({ ...EMPTY, loading: true, error: null });

  useEffect(() => {
    const ctrl = new AbortController();
    fetch("/fixtures/golconda.json", { signal: ctrl.signal })
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return res.json() as Promise<GeometryData>;
      })
      .then((data) => setState({ ...data, loading: false, error: null }))
      .catch((err: Error) => {
        if (!ctrl.signal.aborted) setState({ ...EMPTY, loading: false, error: `Map data failed to load: ${err.message}` });
      });
    return () => ctrl.abort();
  }, []);

  return state;
}
