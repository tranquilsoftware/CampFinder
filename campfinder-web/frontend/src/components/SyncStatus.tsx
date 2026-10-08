import { useEffect, useState } from "react";

type Props = {
  busy: string | null; // e.g. "Loading map data…", "Searching…"
  errors: string[];
  warning: string | null;
  receivedAt: number | null;
  elapsedMs: number | null;
  onRefresh: (() => void) | null; // null until there is a search to repeat
};

function ago(seconds: number) {
  if (seconds < 60) return "just now";
  if (seconds < 3600) return `${Math.floor(seconds / 60)} min ago`;
  if (seconds < 172800) return `${Math.floor(seconds / 3600)} h ago`;
  return `${Math.floor(seconds / 86400)} days ago`;
}

export default function SyncStatus({ busy, errors, warning, receivedAt, elapsedMs, onRefresh }: Props) {
  // Re-render every 30 s so the "x ago" text stays true.
  const [now, setNow] = useState(Date.now);
  useEffect(() => {
    const t = setInterval(() => setNow(Date.now()), 30_000);
    return () => clearInterval(t);
  }, []);

  return (
    <div className="flex flex-wrap items-center gap-3 text-sm">
      {busy && (
        <span className="flex items-center gap-2" role="status">
          <span className="size-4 animate-spin rounded-full border-2 border-white border-t-transparent" />
          {busy}
        </span>
      )}
      {!busy && receivedAt !== null && (
        <span className="text-emerald-200">
          Results from {ago((now - receivedAt) / 1000)}
          {elapsedMs !== null && ` · scored in ${(elapsedMs / 1000).toFixed(1)} s`}
        </span>
      )}
      {onRefresh && (
        <button type="button" onClick={onRefresh} disabled={!!busy}
          className="rounded border border-emerald-600 px-2 py-0.5 hover:bg-emerald-800 disabled:opacity-50">
          Refresh
        </button>
      )}
      {errors.map((e) => (
        <p key={e} role="alert" className="w-full rounded border border-red-300 bg-red-50 px-3 py-2 text-red-800">
          {e}
        </p>
      ))}
      {warning && (
        <p role="alert" className="w-full rounded border border-amber-300 bg-amber-50 px-3 py-2 text-amber-900">
          {warning}
        </p>
      )}
    </div>
  );
}
