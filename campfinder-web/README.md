# CampFinder Web

Web port of the CampFinder CLI. React frontend + Node backend, deployed to Netlify.

The browser posts the OpenStreetMap layers (candidate sites, waterways, forests) to the
backend. The backend fetches LIST Tasmania land tenure, scores, and ranks. This keeps
the function under Netlify's 10 s limit.

On each search the browser queries Overpass for the form's origin and radius
(`fetchOsm` in `backend/src/services/overpass.ts`, imported by `frontend/src/hooks/useSearch.ts`).

## Backend

Requires Node 24+ (runs `.ts` directly, no build step).

```bash
cd backend
npm install
npm run dev        # http://localhost:8787
npm test
npm run typecheck
npm run e2e        # live: Overpass -> /api/search -> LIST. Needs `npm run dev` running.
```

`POST /api/search` takes a `SearchRequest`: config plus the pre-fetched campsites,
waterways, forests and WikiCamps points (see `backend/src/types.ts`;
`backend/src/services/overpass.ts` builds the OSM part). It returns
`{ results: ScoredCampsite[], metadata: { elapsed_ms, tenure_count, tenure_error? } }`.
If `tenure_error` is set, LIST was unreachable: every site is "unknown" tenure and
private land was not excluded.

`POST /api/list-proxy` takes `{ points: [lat, lng][] }` and returns
`{ tenure: TenurePolygon[] }`, the classified LIST polygons under those points.

Bad input returns 400 and upstream failure returns 502, both as `{ error }`.

Netlify runs the same handlers from `backend/netlify/functions/`. The site's base
directory is `campfinder-web` (see `netlify.toml`).

## Frontend

React + Vite + Tailwind v4 + react-leaflet. Types are re-exported from `backend/src/types.ts`.

```bash
cd frontend
npm install
npm run dev:mock   # canned results, no backend needed
npm run dev        # live: Overpass from the browser, /api proxied to the backend on :8787
npm run build      # typecheck + static build to dist/
```

## Deploy (Netlify)

Set the site's base directory to `campfinder-web`. `netlify.toml` builds the frontend
to `frontend/dist` and serves `backend/netlify/functions/`; each function sets its own
`/api/...` path, so there are no redirect rules.

## Known limits

**Overpass on every search.** Each Search or Refresh re-runs the three Overpass queries,
one at a time (parallel queries get 429s), even if only a filter changed. Nothing is cached.

**Request size.** Netlify caps a function request body at 6 MB. A live 75 km search
around Golconda posts about 2.9 MB of OSM geometry, and the payload grows with the
search area. Scaling by area puts the 6 MB cap at about a 105 km radius on solid land;
the coast trims that, so the real figure is a bit higher. Re-measure with `npm run e2e`.
Accepted for the MVP. Options when it bites: round coordinates
and simplify waterway and forest lines in the browser, or fetch Overpass server-side
(this conflicts with the 10 s function limit).

**Function time.** A live 75 km search spent 8.8 s in `/api/search`, mostly waiting
on LIST, against Netlify's 10 s limit. `LIST_TIMEOUT_MS` (8 s) drops tenure rather
than failing, and `tenure_error` then says so.

**Clustered results.** Each OSM way is its own candidate, so one patch of many small
ways can fill the list. In a 20 km search around Golconda, all top 50 results are `landuse=grass` ways
in one patch of roughly 250 × 330 m in Launceston's northern suburbs, each about
500 m from the river and next to bush. The scores are right and match the CLI.
Spreading results out (for example, keeping the best site per few hundred metres) is
a product change, not a bug fix.
