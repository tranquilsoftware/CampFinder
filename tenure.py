"""
tenure.py — Land access classification using LIST Tasmania tenure polygons.

All geometry operations in projected GDA2020 metres (EPSG:7844).
"""

from __future__ import annotations

from pyproj import Transformer
from shapely.geometry import Point

from config import (
    CRS_INPUT,
    CRS_PROJECTED,
    TENURE_CHECK_ORDER,
    TENURE_UNKNOWN,
)

_transformer = Transformer.from_crs(CRS_INPUT, CRS_PROJECTED, always_xy=True)


def classify_tenure(lat: float, lng: float, tenure: dict) -> str:
    """
    Classify a point's land tenure by checking it against LIST Tasmania polygons.

    Checks in TENURE_CHECK_ORDER: private first (hard exclude), then
    forestry → crown → np.
    Returns one of the TENURE_* constants from config.py.

    Args:
        lat: WGS84 latitude
        lng: WGS84 longitude
        tenure: dict of {category: [Shapely Polygon, ...]} in GDA2020 metres
    """
    if not tenure:
        return TENURE_UNKNOWN

    x, y = _transformer.transform(lng, lat)
    pt = Point(x, y)

    for category in TENURE_CHECK_ORDER:
        if any(poly.contains(pt) for poly in tenure.get(category, [])):
            return category

    return TENURE_UNKNOWN
