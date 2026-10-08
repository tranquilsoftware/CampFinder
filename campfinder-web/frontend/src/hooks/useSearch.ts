import { useReducer, useRef } from "react";
import { fetchOsm } from "../../../backend/src/services/overpass";
import type { ScoredCampsite, SearchConfig, SearchRequest, SearchResponse } from "../types";

type SearchState = {
  config: SearchConfig | null; // config of the last search sent, not the form draft
  results: ScoredCampsite[];
  metadata: SearchResponse["metadata"] | null;
  loading: boolean;
  error: string | null;
  receivedAt: number | null; // Date.now() when the response arrived
};

type SearchAction =
  | { type: "SEARCH_REQUEST"; config: SearchConfig }
  | { type: "SEARCH_SUCCESS"; response: SearchResponse; receivedAt: number }
  | { type: "SEARCH_ERROR"; error: string };

const initial: SearchState = { config: null, results: [], metadata: null, loading: false, error: null, receivedAt: null };

function reducer(state: SearchState, action: SearchAction): SearchState {
  switch (action.type) {
    case "SEARCH_REQUEST":
      return { ...state, config: action.config, loading: true, error: null };
    case "SEARCH_SUCCESS":
      return {
        ...state,
        results: action.response.results,
        metadata: action.response.metadata,
        receivedAt: action.receivedAt,
        loading: false,
      };
    case "SEARCH_ERROR":
      return { ...state, loading: false, error: action.error };
  }
}

// The browser fetches OSM from Overpass for this origin and radius; the backend adds LIST tenure and scores.
async function postSearch(config: SearchConfig, signal: AbortSignal): Promise<SearchResponse> {
  if (import.meta.env.MODE === "mock") return (await import("../mock")).mockSearch(config);
  const request: SearchRequest = { config, ...(await fetchOsm(config)), wikicamps: [] }; // no WikiCamps source yet
  const res = await fetch("/api/search", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(request),
    signal,
  });
  const body = await res.json().catch(() => null);
  if (!res.ok) throw new Error(body?.error ?? `Search failed (HTTP ${res.status})`);
  return body as SearchResponse;
}

export function useSearch() {
  const [state, dispatch] = useReducer(reducer, initial);
  const inFlight = useRef<AbortController | null>(null);

  async function search(config: SearchConfig) {
    inFlight.current?.abort(); // a newer search wins; the old response is dropped
    const ctrl = (inFlight.current = new AbortController());
    dispatch({ type: "SEARCH_REQUEST", config });
    try {
      const response = await postSearch(config, ctrl.signal);
      if (!ctrl.signal.aborted) dispatch({ type: "SEARCH_SUCCESS", response, receivedAt: Date.now() });
    } catch (err) {
      if (!ctrl.signal.aborted) dispatch({ type: "SEARCH_ERROR", error: (err as Error).message });
    }
  }

  return { state, search };
}
