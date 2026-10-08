import type { SearchConfig } from "../types";

type Props = {
  config: SearchConfig;
  onChange: (config: SearchConfig) => void;
  onSubmit: () => void;
  onClear: () => void;
  busy: boolean; // a search (Overpass + scoring) in flight
};

// Number inputs can be momentarily empty (NaN while typing); show that as "" and
// let the browser's required/min/max validation block the submit.
const show = (v: number) => (Number.isFinite(v) ? v : "");

const input = "w-full rounded border border-stone-300 bg-white px-2 py-1.5 text-sm";
const label = "flex flex-col gap-1 text-xs font-medium text-stone-600";

export default function SearchForm({ config, onChange, onSubmit, onClear, busy }: Props) {
  const set = (patch: Partial<SearchConfig>) => onChange({ ...config, ...patch });
  const setOrigin = (patch: Partial<SearchConfig["origin"]>) => set({ origin: { ...config.origin, ...patch } });

  return (
    <form
      className="grid grid-cols-1 gap-3 border-b border-stone-200 bg-white p-4 md:flex md:flex-wrap md:items-end"
      onSubmit={(e) => {
        e.preventDefault();
        onSubmit();
      }}
    >
      <label className={`${label} md:w-56`}>
        Origin
        <input className={input} required value={config.origin.name} onChange={(e) => setOrigin({ name: e.target.value })} />
      </label>
      <div className="grid grid-cols-2 gap-3 md:flex">
        <label className={`${label} md:w-28`}>
          Latitude
          <input className={input} type="number" step="any" min={-85} max={85} required
            value={show(config.origin.lat)} onChange={(e) => setOrigin({ lat: e.target.valueAsNumber })} />
        </label>
        <label className={`${label} md:w-28`}>
          Longitude
          <input className={input} type="number" step="any" min={-180} max={180} required
            value={show(config.origin.lng)} onChange={(e) => setOrigin({ lng: e.target.valueAsNumber })} />
        </label>
      </div>

      <label className={`${label} md:w-48`}>
        Max distance: {config.maxDistKm} km
        <input className="accent-emerald-700" type="range" min={5} max={500} step={5}
          value={config.maxDistKm} onChange={(e) => set({ maxDistKm: e.target.valueAsNumber })} />
      </label>

      <fieldset className="grid grid-cols-2 gap-3 md:flex">
        <legend className="sr-only">Proximity filters</legend>
        <div className={label}>
          <label className="flex items-center gap-1.5">
            <input type="checkbox" className="accent-emerald-700" checked={config.nearRiver}
              onChange={(e) => set({ nearRiver: e.target.checked })} />
            Near river, max m
          </label>
          <input className={`${input} md:w-28`} type="number" min={10} max={5000} required aria-label="Max river distance in metres"
            value={show(config.maxRiverM)} onChange={(e) => set({ maxRiverM: e.target.valueAsNumber })} />
        </div>
        <div className={label}>
          <label className="flex items-center gap-1.5">
            <input type="checkbox" className="accent-emerald-700" checked={config.nearBush}
              onChange={(e) => set({ nearBush: e.target.checked })} />
            Near bush, max m
          </label>
          <input className={`${input} md:w-28`} type="number" min={10} max={5000} required aria-label="Max bush distance in metres"
            value={show(config.maxBushM)} onChange={(e) => set({ maxBushM: e.target.valueAsNumber })} />
        </div>
      </fieldset>

      <label className={`${label} md:w-32`}>
        Fee
        <select className={input} value={config.feeFilter}
          onChange={(e) => set({ feeFilter: e.target.value as SearchConfig["feeFilter"] })}>
          <option value="any">Any</option>
          <option value="free">Free only</option>
          <option value="paid">Paid only</option>
        </select>
      </label>

      <div className="flex gap-2">
        <button type="submit" disabled={busy}
          className="flex-1 rounded bg-emerald-700 px-4 py-1.5 text-sm font-semibold text-white hover:bg-emerald-800 disabled:opacity-60 md:flex-none">
          Search
        </button>
        <button type="button" onClick={onClear}
          className="rounded border border-stone-300 px-4 py-1.5 text-sm hover:bg-stone-100">
          Clear
        </button>
      </div>
    </form>
  );
}
