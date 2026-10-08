"""
fetch.py — Data fetching with disk cache for Overpass, LIST Tasmania, and WikiCamps.

All HTTP calls wrapped in try/except. Rich output for progress and errors.
Cache stored in cache/ directory as JSON files keyed by SHA256 of query.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import math
import os
import time
from typing import Any

import requests
from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn

from config import (
    CACHE_DIR,
    CACHE_TTL_LIST,
    CACHE_TTL_OVERPASS,
    CACHE_TTL_WIKICAMPS,
    CRS_INPUT,
    CRS_PROJECTED,
    LIST_CLASSIFY,
    LIST_WFS_URL,
    OVERPASS_TIMEOUT,
    OVERPASS_URL,
    SearchConfig,
    TENURE_CROWN,
    WIKICAMPS_CSV_URL,
)

console = Console()


# ---------------------------------------------------------------------------
# Cache helpers
# ---------------------------------------------------------------------------

def _ensure_cache_dir() -> None:
    """Create cache/ directory if it doesn't exist."""
    os.makedirs(CACHE_DIR, exist_ok=True)


def _cache_path(key: str) -> str:
    """Return the filesystem path for a cache entry."""
    digest = hashlib.sha256(key.encode()).hexdigest()
    return os.path.join(CACHE_DIR, f"{digest}.json")


def _load_cache(key: str, ttl: int) -> Any | None:
    """
    Load a cached value if it exists and is within TTL seconds.
    Returns None if missing or expired.
    """
    path = _cache_path(key)
    if not os.path.exists(path):
        return None
    age = time.time() - os.path.getmtime(path)
    if age > ttl:
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return None


def _save_cache(key: str, data: Any) -> None:
    """Persist data to the cache directory as JSON."""
    _ensure_cache_dir()
    path = _cache_path(key)
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f)
    except OSError:
        pass  # cache write failure is non-fatal


# ---------------------------------------------------------------------------
# Bounding box helper
# ---------------------------------------------------------------------------

def _bbox(config: SearchConfig) -> tuple[float, float, float, float]:
    """
    Return (south, west, north, east) bounding box in WGS84 degrees
    for config.max_dist_km around the origin.
    """
    lat, lng = config.origin_lat, config.origin_lng
    km = config.max_dist_km
    # 1 degree lat ≈ 111.32 km; 1 degree lng varies with cos(lat)
    dlat = km / 111.32
    dlng = km / (111.32 * math.cos(math.radians(lat)))
    return lat - dlat, lng - dlng, lat + dlat, lng + dlng


# ---------------------------------------------------------------------------
# Overpass query helper
# ---------------------------------------------------------------------------

def _overpass_query(query: str, cache_key: str) -> dict | None:
    """
    Run an Overpass QL query, using disk cache.
    Returns parsed JSON dict or None on failure.
    """
    cached = _load_cache(cache_key, CACHE_TTL_OVERPASS)
    if cached is not None:
        console.print("[dim](cached)[/dim]")
        return cached

    for attempt in range(2):
        try:
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                console=console,
                transient=True,
            ) as progress:
                progress.add_task("Fetching from OpenStreetMap…", total=None)
                headers = {
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
                    "Accept": "application/json, text/javascript, */*; q=0.01",
                    "Referer": "https://overpass-turbo.eu/",
                    "Origin": "https://overpass-turbo.eu",
                }
                resp = requests.post(
                    OVERPASS_URL,
                    data={"data": query},
                    headers=headers,
                    timeout=OVERPASS_TIMEOUT + 10,
                )
            resp.raise_for_status()
            data = resp.json()
            _save_cache(cache_key, data)
            return data
        except requests.RequestException as e:
            if attempt == 0:
                console.print(f"  [yellow]Overpass request failed ({e}), retrying…[/yellow]")
            else:
                console.print(Panel(
                    f"[red]Overpass API unreachable:[/red] {e}\n"
                    "Check your internet connection.",
                    title="[red]Network error[/red]",
                    border_style="red",
                ))
                return None
    return None


# ---------------------------------------------------------------------------
# get_campsites
# ---------------------------------------------------------------------------

def get_campsites(config: SearchConfig) -> list[dict]:
    """
    Fetch candidate campsite/terrain nodes from Overpass.

    If unmarked_only is True, queries terrain features only (flat areas,
    picnic sites, grassland, etc.) — not tourism=camp_site nodes.
    Returns list of dicts with keys: id, lat, lng, tags.
    """
    s, w, n, e = _bbox(config)
    bbox_str = f"{s},{w},{n},{e}"

    unmarked_part = f"""
  node["natural"="flat"]({bbox_str});
  node["leisure"="picnic_site"]({bbox_str});
  way["natural"="grassland"]({bbox_str});
  way["natural"="heath"]({bbox_str});
  way["landuse"="grass"]({bbox_str});
  node["amenity"="shelter"]({bbox_str});"""

    known_part = f"""
  node["tourism"="camp_site"]({bbox_str});
  node["tourism"="caravan_site"]({bbox_str});
  way["tourism"="camp_site"]({bbox_str});""" if not config.unmarked_only else ""

    query = (
        f"[out:json][timeout:{OVERPASS_TIMEOUT}];\n"
        f"(\n{unmarked_part}{known_part}\n);\n"
        "out center tags;"
    )

    cache_key = f"campsites:{bbox_str}:unmarked={config.unmarked_only}"
    console.print("[dim]Fetching campsite candidates…[/dim]")
    data = _overpass_query(query, cache_key)
    if data is None:
        return []

    results: list[dict] = []
    for elem in data.get("elements", []):
        lat = elem.get("lat") or (elem.get("center", {}) or {}).get("lat")
        lng = elem.get("lon") or (elem.get("center", {}) or {}).get("lon")
        if lat is None or lng is None:
            continue
        results.append({
            "id":   elem.get("id"),
            "lat":  float(lat),
            "lng":  float(lng),
            "tags": elem.get("tags", {}),
        })

    console.print(f"[dim]Found {len(results)} candidate locations.[/dim]")

    if len(results) == 0:
        console.print(Panel(
            "[yellow]No candidate locations found in this area.[/yellow]\n"
            "Try increasing [bold]Max distance[/bold] via Edit preferences (option 3).",
            title="[yellow]No results[/yellow]",
            border_style="yellow",
        ))
    return results


# ---------------------------------------------------------------------------
# get_waterways
# ---------------------------------------------------------------------------

def get_waterways(config: SearchConfig) -> list[dict]:
    """
    Fetch river/stream/creek geometries from Overpass.
    Returns list of dicts with keys: id, nodes (list of {lat, lng}).
    """
    s, w, n, e = _bbox(config)
    bbox_str = f"{s},{w},{n},{e}"

    query = (
        f"[out:json][timeout:{OVERPASS_TIMEOUT}];\n"
        f"(\n"
        f'  way["waterway"~"river|stream|creek|canal"]({bbox_str});\n'
        f");\n"
        "out geom;"
    )

    cache_key = f"waterways:{bbox_str}"
    console.print("[dim]Fetching waterways…[/dim]")
    data = _overpass_query(query, cache_key)
    if data is None:
        return []

    results: list[dict] = []
    for elem in data.get("elements", []):
        geometry = elem.get("geometry", [])
        nodes = [{"lat": pt["lat"], "lng": pt["lon"]} for pt in geometry if "lat" in pt]
        if len(nodes) >= 2:
            results.append({"id": elem.get("id"), "nodes": nodes})

    console.print(f"[dim]Found {len(results)} waterway segments.[/dim]")
    return results


# ---------------------------------------------------------------------------
# get_forests
# ---------------------------------------------------------------------------

def get_forests(config: SearchConfig) -> list[dict]:
    """
    Fetch woodland/forest/scrub/heath polygons from Overpass.
    Returns list of dicts with keys: id, nodes (list of {lat, lng}).
    """
    s, w, n, e = _bbox(config)
    bbox_str = f"{s},{w},{n},{e}"

    query = (
        f"[out:json][timeout:{OVERPASS_TIMEOUT}];\n"
        f"(\n"
        f'  way["natural"="wood"]({bbox_str});\n'
        f'  way["landuse"="forest"]({bbox_str});\n'
        f'  way["natural"="scrub"]({bbox_str});\n'
        f'  way["natural"="heath"]({bbox_str});\n'
        f");\n"
        "out geom;"
    )

    cache_key = f"forests:{bbox_str}"
    console.print("[dim]Fetching forests and bush…[/dim]")
    data = _overpass_query(query, cache_key)
    if data is None:
        return []

    results: list[dict] = []
    for elem in data.get("elements", []):
        geometry = elem.get("geometry", [])
        nodes = [{"lat": pt["lat"], "lng": pt["lon"]} for pt in geometry if "lat" in pt]
        if len(nodes) >= 3:
            results.append({"id": elem.get("id"), "nodes": nodes})

    console.print(f"[dim]Found {len(results)} forest/bush polygons.[/dim]")
    return results


# ---------------------------------------------------------------------------
# get_tenure
# ---------------------------------------------------------------------------

def get_tenure(config: SearchConfig) -> dict:
    """
    Fetch land tenure polygons from LIST Tasmania WFS for the search bbox.

    Returns a dict:
        {
            "forestry": [Shapely Polygon, ...],
            "crown":    [Shapely Polygon, ...],
            "np":       [Shapely Polygon, ...],
            "private":  [Shapely Polygon, ...],
        }

    If the service is unreachable, returns an empty dict and shows a warning.
    """
    from shapely.geometry import shape
    from pyproj import Transformer

    transformer = Transformer.from_crs(CRS_INPUT, CRS_PROJECTED, always_xy=True)

    s, w, n, e = _bbox(config)
    cache_key = f"tenure:{s:.4f},{w:.4f},{n:.4f},{e:.4f}"

    cached = _load_cache(cache_key, CACHE_TTL_LIST)
    if cached is not None:
        console.print("[dim](tenure cached)[/dim]")
        raw_features = cached
    else:
        params = {
            "where":        "1=1",
            "geometry":     f"{w},{s},{e},{n}",
            "geometryType": "esriGeometryEnvelope",
            "inSR":         "4326",
            "outFields":    "TEN_CLASS,FEAT_NAME,ACT",
            "returnGeometry": "true",
            "f":            "geojson",
            "outSR":        "4326",
        }

        console.print("[dim]Fetching LIST Tasmania land tenure…[/dim]")
        for attempt in range(2):
            try:
                with Progress(
                    SpinnerColumn(),
                    TextColumn("[progress.description]{task.description}"),
                    console=console,
                    transient=True,
                ) as progress:
                    progress.add_task("Fetching LIST Tasmania tenure data…", total=None)
                    resp = requests.get(LIST_WFS_URL, params=params, headers={"User-Agent": "CampFinder/1.0 (contact@example.com)"}, timeout=30)
                resp.raise_for_status()
                data = resp.json()
                if "error" in data:
                    raise requests.RequestException(f"ArcGIS Error: {data['error'].get('message')}")
                raw_features = data.get("features", [])
                _save_cache(cache_key, raw_features)
                break
            except requests.RequestException as e:
                if attempt == 0:
                    console.print(f"  [yellow]LIST Tasmania request failed ({e}), retrying…[/yellow]")
                else:
                    console.print(Panel(
                        f"[yellow]LIST Tasmania WFS unreachable:[/yellow] {e}\n"
                        "Tenure scoring will be skipped for this search.",
                        title="[yellow]Tenure data unavailable[/yellow]",
                        border_style="yellow",
                    ))
                    return {}
        else:
            return {}

    result: dict[str, list] = {"forestry": [], "crown": [], "np": [], "private": []}

    for feature in raw_features:
        props = feature.get("properties") or {}
        ten_class = str(props.get("TEN_CLASS", "") or "").lower()
        feat_name = str(props.get("FEAT_NAME", "") or "").lower()
        act       = str(props.get("ACT", "") or "").lower()
        combined  = ten_class + " " + feat_name + " " + act

        # Classify using LIST_CLASSIFY keyword map from config.py
        category = TENURE_CROWN  # default open
        for cat, keywords in LIST_CLASSIFY.items():
            if any(kw in combined for kw in keywords):
                category = cat
                break

        geom_data = feature.get("geometry")
        if geom_data is None:
            continue
        try:
            raw_shape = shape(geom_data)
            # Project to GDA2020 metres
            if raw_shape.geom_type == "Polygon":
                coords = [
                    transformer.transform(x, y)
                    for x, y in raw_shape.exterior.coords
                ]
                from shapely.geometry import Polygon as SPolygon
                poly = SPolygon(coords)
                if poly.is_valid:
                    result[category].append(poly)
            elif raw_shape.geom_type == "MultiPolygon":
                for part in raw_shape.geoms:
                    coords = [
                        transformer.transform(x, y)
                        for x, y in part.exterior.coords
                    ]
                    from shapely.geometry import Polygon as SPolygon
                    poly = SPolygon(coords)
                    if poly.is_valid:
                        result[category].append(poly)
        except Exception:
            continue

    total = sum(len(v) for v in result.values())
    console.print(f"[dim]Loaded {total} tenure polygons.[/dim]")
    return result


# ---------------------------------------------------------------------------
# get_wikicamps
# ---------------------------------------------------------------------------

def get_wikicamps(config: SearchConfig) -> set[tuple[float, float]]:
    """
    Download WikiCamps AU CSV and return a set of (lat, lng) tuples
    rounded to 3 decimal places for fast proximity checking.

    Returns an empty set if the source is unreachable.
    """
    cache_key = "wikicamps:au"
    cached = _load_cache(cache_key, CACHE_TTL_WIKICAMPS)

    if cached is not None:
        console.print("[dim](WikiCamps cached)[/dim]")
        coords_raw = cached
    else:
        console.print("[dim]Fetching WikiCamps data…[/dim]")
        for attempt in range(2):
            try:
                with Progress(
                    SpinnerColumn(),
                    TextColumn("[progress.description]{task.description}"),
                    console=console,
                    transient=True,
                ) as progress:
                    progress.add_task("Fetching WikiCamps AU…", total=None)
                    resp = requests.get(WIKICAMPS_CSV_URL, headers={"User-Agent": "CampFinder/1.0 (contact@example.com)"}, timeout=20)
                resp.raise_for_status()
                coords_raw = _parse_wikicamps_csv(resp.text)
                _save_cache(cache_key, coords_raw)
                break
            except requests.RequestException as e:
                if attempt == 0:
                    console.print(f"  [yellow]WikiCamps request failed ({e}), retrying…[/yellow]")
                else:
                    console.print(Panel(
                        f"[yellow]WikiCamps data unavailable:[/yellow] {e}\n"
                        "Continuing without known-site exclusion layer.",
                        title="[yellow]WikiCamps unavailable[/yellow]",
                        border_style="yellow",
                    ))
                    return set()
        else:
            return set()

    result: set[tuple[float, float]] = set()
    for item in coords_raw:
        try:
            result.add((round(float(item[0]), 3), round(float(item[1]), 3)))
        except (TypeError, ValueError):
            continue

    console.print(f"[dim]Loaded {len(result)} known WikiCamps locations.[/dim]")
    return result


def _parse_wikicamps_csv(text: str) -> list[list[str]]:
    """
    Parse WikiCamps CSV text and return list of [lat, lng] pairs.
    Tries common column name variants.
    """
    reader = csv.DictReader(io.StringIO(text))
    if reader.fieldnames is None:
        return []

    headers = [h.lower().strip() for h in reader.fieldnames]

    # Find lat/lng columns by common names
    lat_col = lng_col = None
    for h in reader.fieldnames:
        hl = h.lower().strip()
        if hl in ("lat", "latitude"):
            lat_col = h
        if hl in ("lon", "lng", "long", "longitude"):
            lng_col = h

    if lat_col is None or lng_col is None:
        # Try index-based fallback: assume first numeric pair
        return []

    result = []
    for row in reader:
        try:
            lat = float(row[lat_col])
            lng = float(row[lng_col])
            result.append([lat, lng])
        except (ValueError, KeyError):
            continue
    return result
