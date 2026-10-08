"""
config.py — SearchConfig dataclass and global constants.

This module is imported by every other module in campfinder.
No side effects on import. No network calls. No Rich output.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal


# ---------------------------------------------------------------------------
# SearchConfig — single source of truth for a search session
# ---------------------------------------------------------------------------

@dataclass
class SearchConfig:
    """
    All user-supplied settings for a campsite search.
    Passed explicitly between modules — no global state.
    Serialised to / deserialised from preferences.yaml by preferences.py.
    """

    # -- Origin ---------------------------------------------------------------
    origin_name: str = ""
    origin_lat: float = 0.0
    origin_lng: float = 0.0

    # -- Search radius --------------------------------------------------------
    max_dist_km: int = 50

    # -- Terrain filters ------------------------------------------------------
    near_river: bool = True
    max_river_m: int = 500

    near_bush: bool = True
    max_bush_m: int = 1000

    # -- Site type ------------------------------------------------------------
    fee_filter: Literal["free", "paid", "any"] = "free"
    unmarked_only: bool = True   # exclude sites present in WikiCamps
    unnamed_only: bool = True    # exclude sites that have an OSM "name" tag (already discovered)

    # -- Scoring weights (user-tunable 10–50 each) ---------------------------
    weight_river: int = 40
    weight_bush: int = 30
    weight_tags: int = 30

    bonus_forestry_tas: int = 25
    bonus_crown_land: int = 10
    penalty_national_park: int = -15
    penalty_private: int = -999

    # -- Data sources ---------------------------------------------------------
    use_osm: bool = True
    use_list_tasmania: bool = True
    use_wikicamps: bool = True

    # -- Output ---------------------------------------------------------------
    output_mode: Literal["table", "map", "both"] = "both"
    map_filename: str = "campsites_map.html"

    # -- Profile metadata -----------------------------------------------------
    profile_name: str = "default"
    last_run: str = ""


# ---------------------------------------------------------------------------
# Network endpoints
# ---------------------------------------------------------------------------

OVERPASS_URL: str = "https://z.overpass-api.de/api/interpreter"

LIST_WFS_URL: str = (
    "https://services.thelist.tas.gov.au/arcgis/rest/services/Public/"
    "OpenDataWFS/MapServer/26/query"
)

WIKICAMPS_CSV_URL: str = (
    "https://raw.githubusercontent.com/wiki-camps/data/main/au_campsites.csv"
)


# ---------------------------------------------------------------------------
# Cache TTLs (seconds)
# ---------------------------------------------------------------------------

CACHE_TTL_OVERPASS: int = 86_400
CACHE_TTL_LIST: int = 604_800
CACHE_TTL_WIKICAMPS: int = 86_400


# ---------------------------------------------------------------------------
# Coordinate reference systems
# ---------------------------------------------------------------------------

CRS_INPUT: str = "EPSG:4326"
# EPSG:7844 is GDA2020 *geographic* (still degrees) — NOT projected.
# EPSG:3577 = GDA94 / Australian Albers — projected, metres, covers all Australia.
CRS_PROJECTED: str = "EPSG:3577"


# ---------------------------------------------------------------------------
# Scoring — tag weights applied inside score.py
# ---------------------------------------------------------------------------

TAG_WEIGHTS: dict[str, int] = {
    "name":              8,
    "drinking_water":    8,
    "toilets":           5,
    "shelter":           4,
    "access=yes":        5,
    "access=permissive": 4,
    "website":           3,
    "fee=no":            6,
    "fee=yes":          -8,
    "access=private":  -20,
}


# ---------------------------------------------------------------------------
# Map rendering — tenure colour palette
# ---------------------------------------------------------------------------

TENURE_COLORS: dict[str, str] = {
    "forestry": "#27ae60",
    "crown":    "#1abc9c",
    "np":       "#f39c12",
    "unknown":  "#7f8c8d",
    "private":  "#e74c3c",
}

MAP_RADIUS_MIN: int = 100
MAP_RADIUS_MAX: int = 600


# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

CACHE_DIR: str = "cache"
DATA_DIR: str = "data"
PREFS_FILE: str = "preferences.yaml"


# ---------------------------------------------------------------------------
# Misc
# ---------------------------------------------------------------------------

# CartoDB positron avoids OSM tile server Referer requirement (local file:// maps)
MAP_TILE_PROVIDER: str = "CartoDB positron"

OVERPASS_TIMEOUT: int = 90
MAX_RESULTS: int = 50
MIN_RESULTS_WARNING: int = 5


# ---------------------------------------------------------------------------
# Tenure classification strings — single source of truth
# ---------------------------------------------------------------------------

TENURE_FORESTRY: str = "forestry"
TENURE_CROWN:    str = "crown"
TENURE_NP:       str = "np"
TENURE_PRIVATE:  str = "private"
TENURE_UNKNOWN:  str = "unknown"

# Ordered check priority (private first = hard exclude)
TENURE_CHECK_ORDER: tuple[str, ...] = (
    TENURE_PRIVATE,
    TENURE_FORESTRY,
    TENURE_CROWN,
    TENURE_NP,
)

# Human-readable display labels for tenure categories
TENURE_DISPLAY: dict[str, str] = {
    TENURE_FORESTRY: "state forest",
    TENURE_CROWN:    "crown land",
    TENURE_NP:       "national park",
    TENURE_PRIVATE:  "private",
    TENURE_UNKNOWN:  "unknown",
}


# ---------------------------------------------------------------------------
# Fee filter values — single source of truth
# ---------------------------------------------------------------------------

FEE_FREE: str = "free"
FEE_PAID: str = "paid"
FEE_ANY:  str = "any"

FEE_TAG_YES: str = "yes"
FEE_TAG_NO:  str = "no"

# OSM fee tag → display label
FEE_TAG_TO_LABEL: dict[str, str] = {
    FEE_TAG_YES: FEE_PAID,
    FEE_TAG_NO:  FEE_FREE,
}


# ---------------------------------------------------------------------------
# Output mode values — single source of truth
# ---------------------------------------------------------------------------

OUTPUT_TABLE: str = "table"
OUTPUT_MAP:   str = "map"
OUTPUT_BOTH:  str = "both"


# ---------------------------------------------------------------------------
# WikiCamps exclusion
# ---------------------------------------------------------------------------

WIKICAMPS_EXCLUSION_RADIUS_M: float = 200.0
# Degree margin for pre-filtering before exact geodesic check (~200 m ≈ 0.002°)
WIKICAMPS_DEGREE_MARGIN: float = 0.003


# ---------------------------------------------------------------------------
# Interview — importance scale → internal weight mapping
# ---------------------------------------------------------------------------

SCALE_TO_WEIGHT: dict[int, int] = {1: 10, 2: 20, 3: 30, 4: 40, 5: 50}


# ---------------------------------------------------------------------------
# LIST Tasmania tenure classification keywords
# ---------------------------------------------------------------------------

# Substrings matched against MANAGE_BY / TENURE_TYPE fields (lowercased)
LIST_CLASSIFY: dict[str, list[str]] = {
    TENURE_FORESTRY: ["forestry", "timber", "hec", "hydro"],
    TENURE_NP:       ["parks", "pws", "wildlife", "national park", "reserve", "conservation"],
    TENURE_PRIVATE:  ["private", "freehold", "casement"],
    TENURE_CROWN:    ["crown", "natural resources", "public", "authority"],
}
