import { useState } from "react";
import { TENURE, fmtM, type Row } from "../types";

type SortKey = "score" | "distKm" | "riverDistM" | "bushDistM";

type Props = {
  rows: Row[];
  searched: boolean;
  selectedId: string | null;
  onSelect: (id: string) => void;
};

// Columns past Score are hidden on phones (Rank | Name | Score only).
const wide = "hidden md:table-cell";

export default function ResultsPanel({ rows, searched, selectedId, onSelect }: Props) {
  const [sort, setSort] = useState<{ key: SortKey; desc: boolean }>({ key: "score", desc: true });

  if (rows.length === 0) {
    return <p className="p-4 text-sm text-stone-500">{searched ? "No sites match these filters." : "Run a search to see sites."}</p>;
  }

  const sorted = [...rows].sort((a, b) => {
    const x = a[sort.key];
    const y = b[sort.key];
    if (x === y) return a.rank - b.rank;
    if (x === null) return 1; // unknown distances sort last either way
    if (y === null) return -1;
    return sort.desc ? y - x : x - y;
  });

  // Score defaults to best-first; distances default to nearest-first.
  const header = (key: SortKey, text: string, className = "") => (
    <th className={className} aria-sort={sort.key === key ? (sort.desc ? "descending" : "ascending") : undefined}>
      <button type="button" className="px-2 py-2 font-semibold hover:text-emerald-700"
        onClick={() => setSort(sort.key === key ? { key, desc: !sort.desc } : { key, desc: key === "score" })}>
        {text} {sort.key === key ? (sort.desc ? "▼" : "▲") : ""}
      </button>
    </th>
  );

  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left text-sm">
        <thead className="sticky top-0 bg-stone-100 text-xs text-stone-600">
          <tr>
            <th className="px-2 py-2">#</th>
            <th className="px-2 py-2">Name</th>
            {header("score", "Score")}
            {header("distKm", "Distance", wide)}
            {header("riverDistM", "River", wide)}
            {header("bushDistM", "Bush", wide)}
            <th className={`${wide} px-2 py-2`}>Tenure</th>
            <th className={`${wide} px-2 py-2`}>Fee</th>
          </tr>
        </thead>
        <tbody>
          {sorted.map((r) => (
            <tr key={r.id} onClick={() => onSelect(r.id)}
              className={`cursor-pointer border-b border-stone-100 hover:bg-emerald-50 ${r.id === selectedId ? "bg-emerald-100" : ""}`}>
              <td className="px-2 py-1.5 text-stone-500">{r.rank}</td>
              <td className="px-2 py-1.5">
                {/* Button gives keyboard users a way in; its click bubbles to the row. */}
                <button type="button" className="text-left hover:underline">{r.name}</button>
              </td>
              <td className="px-2 py-1.5">
                <div className="flex items-center gap-2">
                  <div className="h-2 w-14 rounded bg-stone-200">
                    <div className="h-2 rounded bg-emerald-600" style={{ width: `${r.score}%` }} />
                  </div>
                  <span className="tabular-nums">{r.score.toFixed(0)}</span>
                </div>
              </td>
              <td className={`${wide} px-2 py-1.5 tabular-nums`}>{r.distKm.toFixed(1)} km</td>
              <td className={`${wide} px-2 py-1.5 tabular-nums`}>{fmtM(r.riverDistM)}</td>
              <td className={`${wide} px-2 py-1.5 tabular-nums`}>{fmtM(r.bushDistM)}</td>
              <td className={`${wide} px-2 py-1.5`}>
                <span className="flex items-center gap-1.5 whitespace-nowrap">
                  <span className="size-2.5 rounded-full" style={{ background: TENURE[r.tenure].color }} />
                  {TENURE[r.tenure].label}
                </span>
              </td>
              <td className={`${wide} px-2 py-1.5 capitalize`}>{r.fee}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
