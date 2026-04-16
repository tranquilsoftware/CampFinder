"""
score.py — Shapely geometry scoring engine.

All distances measured in projected GDA2020 metres (EPSG:7844).
Never uses raw degree-based distance for scoring.
"""

from __future__ import annotations

import math

from geopy.distance import geodesic
from pyproj import Transformer
from shapely.geometry import LineString, Point, Polygon

from config import (
    CRS_INPUT,
    CRS_PROJECTED,
    FEE_ANY,
    FEE_FREE,
    FEE_PAID,
    FEE_TAG_NO,
    FEE_TAG_TO_LABEL,
    FEE_TAG_YES,
    MAX_RESULTS,
    TAG_WEIGHTS,
    TENURE_PRIVATE,
    WIKICAMPS_DEGREE_MARGIN,
    WIKICAMPS_EXCLUSION_RADIUS_M,
    SearchConfig,
)
from tenure import classify_tenure

_transformer = Transformer.from_crs(CRS_INPUT, CRS_PROJECTED, always_xy=True)


# ---------------------------------------------------------------------------
# Geometry builders
# ---------------------------------------------------------------------------

def project_point(lat: float, lng: float) -> Point:
    """Project a WGS84 lat/lng to a GDA2020 Shapely Point."""
    x, y = _transformer.transform(lng, lat)
    return Point(x, y)


def build_waterway_geometries(waterways: list[dict]) -> list[LineString]:
    """
    Convert raw waterway node lists to projected Shapely LineStrings.

    Args:
        waterways: list of dicts with 'nodes' key containing [{lat, lng}, ...]
    """
    result: list[LineString] = []
    for w in waterways:
        coords = [_transformer.transform(n["lng"], n["lat"]) for n in w["nodes"]]
        if len(coords) >= 2:
            result.append(LineString(coords))
    return result


def build_forest_geometries(forests: list[dict]) -> list[Polygon]:
    """
    Convert raw forest node lists to projected Shapely Polygons.

    Args:
        forests: list of dicts with 'nodes' key containing [{lat, lng}, ...]
    """
    result: list[Polygon] = []
    for f in forests:
        coords = [_transformer.transform(n["lng"], n["lat"]) for n in f["nodes"]]
        if len(coords) >= 3:
            try:
                poly = Polygon(coords)
                if poly.is_valid:
                    result.append(poly)
            except Exception:
                pass
    return result


# ---------------------------------------------------------------------------
# WikiCamps exclusion check
# ---------------------------------------------------------------------------

def _is_excluded(
    lat: float,
    lng: float,
    excluded_coords: set[tuple[float, float]],
    threshold_m: float = WIKICAMPS_EXCLUSION_RADIUS_M,
) -> bool:
    """
    Return True if any WikiCamps entry is within threshold_m metres of (lat, lng).

    Uses geodesic distance for accuracy. Pre-filters by rounded coordinate
    proximity before computing exact distance.
    """
    lat_r = round(lat, 3)
    lng_r = round(lng, 3)

    candidates = [
        coord for coord in excluded_coords
        if abs(coord[0] - lat_r) <= WIKICAMPS_DEGREE_MARGIN
        and abs(coord[1] - lng_r) <= WIKICAMPS_DEGREE_MARGIN
    ]

    for wlat, wlng in candidates:
        dist = geodesic((lat, lng), (wlat, wlng)).meters
        if dist <= threshold_m:
            return True
    return False


# ---------------------------------------------------------------------------
# Per-site scoring
# ---------------------------------------------------------------------------

def score_site(
    config: SearchConfig,
    site: dict,
    waterway_geoms: list[LineString],
    forest_geoms: list[Polygon],
    tenure_classification: str,
    is_wiki_excluded: bool,
) -> dict | None:
    """
    Score a single candidate campsite.

    Returns a result dict, or None if the site is hard-excluded.
    All distances in projected metres (GDA2020).
    """
    lat = site["lat"]
    lng = site["lng"]
    tags = site.get("tags", {})

    # ------------------------------------------------------------------
    # Step 1 — Hard excludes
    # ------------------------------------------------------------------
    if tenure_classification == TENURE_PRIVATE:
        return None
    if is_wiki_excluded and config.unmarked_only:
        return None
    if config.unnamed_only and tags.get("name"):
        return None  # site already has an OSM name → not undiscovered

    # ------------------------------------------------------------------
    # Step 2 — River score
    # ------------------------------------------------------------------
    river_dist: float | None = None
    river_score: float = 0.0

    if config.near_river and waterway_geoms:
        pt = project_point(lat, lng)
        river_dist = min(pt.distance(g) for g in waterway_geoms)
        if river_dist <= config.max_river_m:
            river_score = config.weight_river * (1.0 - river_dist / config.max_river_m)

    # ------------------------------------------------------------------
    # Step 3 — Bush score
    # ------------------------------------------------------------------
    bush_dist: float | None = None
    bush_score: float = 0.0

    if config.near_bush and forest_geoms:
        pt = project_point(lat, lng)
        bush_dist = min(
            0.0 if g.contains(pt) else pt.distance(g.boundary)
            for g in forest_geoms
        )
        if bush_dist <= config.max_bush_m:
            bush_score = config.weight_bush * (1.0 - bush_dist / config.max_bush_m)

    # ------------------------------------------------------------------
    # Step 4 — Tenure bonus/penalty
    # ------------------------------------------------------------------
    tenure_map: dict[str, int] = {
        "forestry": config.bonus_forestry_tas,
        "crown":    config.bonus_crown_land,
        "np":       config.penalty_national_park,
        "private":  config.penalty_private,
        "unknown":  0,
    }
    tenure_score: int = tenure_map.get(tenure_classification, 0)

    # ------------------------------------------------------------------
    # Step 5 — Tag bonus
    # ------------------------------------------------------------------
    tag_bonus = 0
    for key, val in TAG_WEIGHTS.items():
        if "=" in key:
            k, v = key.split("=", 1)
            if tags.get(k) == v:
                tag_bonus += val
        elif key in tags:
            tag_bonus += val
    tag_score = max(0, min(config.weight_tags, tag_bonus))

    # ------------------------------------------------------------------
    # Step 6 — Fee filter hard exclude
    # ------------------------------------------------------------------
    fee_tag = tags.get("fee", "unknown")
    if config.fee_filter == FEE_FREE and fee_tag == FEE_TAG_YES:
        return None
    if config.fee_filter == FEE_PAID and fee_tag == FEE_TAG_NO:
        return None

    # ------------------------------------------------------------------
    # Step 7 — Total score and metadata
    # ------------------------------------------------------------------
    total_score = river_score + bush_score + tenure_score + tag_score

    origin_dist_km = geodesic(
        (config.origin_lat, config.origin_lng),
        (lat, lng),
    ).km

    fee_label = FEE_TAG_TO_LABEL.get(fee_tag, "unknown")

    return {
        "name":            tags.get("name", "Unnamed location"),
        "lat":             lat,
        "lng":             lng,
        "score":           round(total_score, 1),  # normalised to 100 in score_all
        "river_dist_m":    round(river_dist) if river_dist is not None else None,
        "river_score":     round(river_score, 1),
        "bush_dist_m":     round(bush_dist)  if bush_dist  is not None else None,
        "bush_score":      round(bush_score, 1),
        "tenure_score":    tenure_score,
        "tag_score":       round(tag_score, 1),
        "tenure":          tenure_classification,
        "fee":             fee_label,
        "origin_dist_km":  round(origin_dist_km, 1),
        "tags":            tags,
        "osm_id":          site.get("id"),
    }


# ---------------------------------------------------------------------------
# Batch scoring
# ---------------------------------------------------------------------------

def score_all(
    config: SearchConfig,
    campsites: list[dict],
    waterways: list[dict],
    forests: list[dict],
    tenure: dict,
    excluded_coords: set[tuple],
) -> list[dict]:
    """
    Score all candidate campsites and return the top MAX_RESULTS sorted by score.

    Builds geometry objects once before the loop.
    Filters out hard-excluded sites and sites with score <= 0.
    """
    # Build geometry once
    waterway_geoms = build_waterway_geometries(waterways)
    forest_geoms   = build_forest_geometries(forests)

    results: list[dict] = []

    for site in campsites:
        lat = site["lat"]
        lng = site["lng"]

        tenure_class = classify_tenure(lat, lng, tenure)
        wiki_excluded = _is_excluded(lat, lng, excluded_coords)

        scored = score_site(
            config,
            site,
            waterway_geoms,
            forest_geoms,
            tenure_class,
            wiki_excluded,
        )

        if scored is not None and scored["score"] > 0:
            results.append(scored)

    results.sort(key=lambda x: x["score"], reverse=True)
    top = results[:MAX_RESULTS]

    # Normalise scores to 0–100 so results always span a meaningful range
    # regardless of the user's weight choices. Top site = 100.
    if top:
        max_raw = top[0]["score"]
        if max_raw > 0:
            for r in top:
                r["score"] = round((r["score"] / max_raw) * 100.0, 1)

    return top
