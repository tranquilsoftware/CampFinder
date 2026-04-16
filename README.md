# Campsite Finder

A Python CLI tool for finding **unmarked, unofficial campsites** in Australia using real terrain data.

---

## What it finds

Campsite Finder is not a directory of known campsites. It locates *potential* camping spots — flat ground near rivers, inside state forest, on Crown land — that do not appear in any official campsite database. Sites listed in WikiCamps Australia are filtered out so you only see genuinely undiscovered locations.

---

## Data sources

| Source | Purpose |
|--------|---------|
| **OpenStreetMap (Overpass API)** | Terrain features: waterways, forest polygons, grassland, picnic sites, shelters |
| **LIST Tasmania WFS** | Land tenure polygons: Forestry Tasmania state forest, Crown land, Parks & Wildlife reserves, private freehold |
| **WikiCamps Australia** | Exclusion layer only — any candidate within 200 m of a known WikiCamps entry is hidden |

---

## Install

```bash
pip install rich geopy requests shapely pyproj folium pyyaml
```

Requires Python 3.10+.

---

## Usage

```bash
cd campfinder
python campfinder.py
```

On first run the tool runs a short interview (8 questions) and saves your preferences.  
Subsequent runs go straight to the main menu.

---

## Preferences

Preferences are saved to `preferences.yaml` in the working directory after your first search.  
Edit individual settings at any time via **option 3 — Edit preferences** in the main menu.  
The YAML file is human-readable and can be edited directly.

---

## Caching

| Source | Cache TTL |
|--------|-----------|
| OpenStreetMap (Overpass) | 24 hours |
| LIST Tasmania tenure | 7 days |
| WikiCamps | 24 hours |

Cache files live in `cache/`. Clear them via **option 5 — Clear cache**.

---

## Map output

The HTML map (`campsites_map.html` by default) opens in any browser.

- **Circle colour** encodes land tenure:
  - Green — Forestry Tasmania state forest
  - Teal — Crown land
  - Amber — National park / PWS reserve
  - Grey — Unknown tenure
- **Circle size** scales with score — larger circles are better-scoring sites
- Click any circle for a popup with score breakdown and a Google Maps link

---

## Data quality notes

OSM coverage in rural Tasmania is good for waterways and major forest boundaries but sparse for small tracks and informal clearings. LIST Tasmania tenure data is authoritative but polygon boundaries may lag recent land status changes. Always cross-reference with current Forestry Tasmania and PWS maps before visiting.

---

## Legal notice

**Always verify current access conditions before visiting any location.**  
Forestry Tasmania blocks public access during harvesting and fire risk periods.  
Parks & Wildlife Service reserves may require permits.  
Camping on private land without permission is trespass.  
This tool provides candidate locations only — you are responsible for confirming legal access.