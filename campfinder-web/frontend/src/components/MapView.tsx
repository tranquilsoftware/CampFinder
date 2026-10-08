import { useEffect, useRef, useState } from "react";
import { CircleMarker, MapContainer, Popup, TileLayer } from "react-leaflet";
import { latLng, latLngBounds, type CircleMarker as LCircleMarker, type Map as LMap } from "leaflet";
import { TENURE, fmtM, type Row, type SearchConfig } from "../types";

type Props = {
  origin: SearchConfig["origin"];
  maxDistKm: number;
  rows: Row[];
  selected: { id: string } | null; // new object per row click, so clicking the same row again reopens its popup
};

const ORIGIN_COLOR = "#2563eb";
const TASMANIA = latLngBounds([-43.7, 143.8], [-39.5, 148.5]); // fallback view while lat/lng is half-typed

const hasOrigin = (o: Props["origin"]) => Number.isFinite(o.lat) && Number.isFinite(o.lng);
const searchArea = (o: Props["origin"], km: number) => (hasOrigin(o) ? latLng(o.lat, o.lng).toBounds(km * 2000) : TASMANIA);
const signed = (v: number) => `${v >= 0 ? "+" : ""}${v}`;

export default function MapView({ origin, maxDistKm, rows, selected }: Props) {
  const [map, setMap] = useState<LMap | null>(null);
  const markers = useRef(new Map<string, LCircleMarker>());

  // Keyed on lat/lng, not the origin object, so renaming the origin doesn't re-frame the map.
  useEffect(() => {
    map?.fitBounds(searchArea(origin, maxDistKm));
  }, [map, origin.lat, origin.lng, maxDistKm]);

  useEffect(() => {
    const marker = selected && markers.current.get(selected.id);
    if (!map || !marker) return;
    map.getContainer().scrollIntoView({ behavior: "smooth", block: "nearest" }); // phones: map sits above the table
    map.setView(marker.getLatLng(), Math.max(map.getZoom(), 12));
    marker.openPopup();
  }, [map, selected]);

  return (
    <div className="relative h-full w-full">
      <MapContainer ref={setMap} bounds={searchArea(origin, maxDistKm)} className="h-full w-full">
        <TileLayer
          url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
        />
        {hasOrigin(origin) && (
          <CircleMarker center={[origin.lat, origin.lng]} radius={8}
            pathOptions={{ color: "white", weight: 3, fillColor: ORIGIN_COLOR, fillOpacity: 1 }}>
            <Popup>{origin.name}</Popup>
          </CircleMarker>
        )}
        {rows.map((r) => (
          <CircleMarker
            key={r.id}
            center={[r.lat, r.lng]}
            radius={5 + (r.score / 100) * 11}
            pathOptions={{ color: TENURE[r.tenure].color, weight: 2, fillOpacity: 0.55 }}
            ref={(m) => {
              if (m) markers.current.set(r.id, m);
              else markers.current.delete(r.id);
            }}
          >
            <Popup>
              <div className="min-w-48 space-y-1 text-sm">
                <div className="font-semibold">#{r.rank} {r.name}</div>
                <div>Score {r.score.toFixed(0)}/100 · {r.distKm.toFixed(1)} km away</div>
                <table className="w-full text-xs">
                  <tbody>
                    <tr><td>River ({fmtM(r.riverDistM)})</td><td className="text-right">{signed(r.scoreBreakdown.river)}</td></tr>
                    <tr><td>Bush ({fmtM(r.bushDistM)})</td><td className="text-right">{signed(r.scoreBreakdown.bush)}</td></tr>
                    <tr><td>{TENURE[r.tenure].label}</td><td className="text-right">{signed(r.scoreBreakdown.tenure)}</td></tr>
                    <tr><td>Tags</td><td className="text-right">{signed(r.scoreBreakdown.tags)}</td></tr>
                  </tbody>
                </table>
                <div className="capitalize">Fee: {r.fee}</div>
                <a href={`https://www.google.com/maps?q=${r.lat},${r.lng}`} target="_blank" rel="noreferrer">
                  Open in Google Maps
                </a>
              </div>
            </Popup>
          </CircleMarker>
        ))}
      </MapContainer>

      {/* z-[1000] sits above Leaflet's panes (max z-index 800 for popups). */}
      <div className="absolute bottom-2 left-2 z-[1000] rounded bg-white/90 p-2 text-xs shadow">
        <div className="flex items-center gap-1.5">
          <span className="size-2.5 rounded-full" style={{ background: ORIGIN_COLOR }} /> Origin
        </div>
        {Object.entries(TENURE).map(([key, t]) => (
          <div key={key} className="flex items-center gap-1.5">
            <span className="size-2.5 rounded-full" style={{ background: t.color }} /> {t.label}
          </div>
        ))}
        <div className="mt-1 text-stone-500">Circle size = score</div>
      </div>
    </div>
  );
}
