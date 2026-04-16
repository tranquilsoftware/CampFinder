"""
render.py — Rich table output and Folium interactive HTML map builder.

All output via rich.console.Console(). No print() anywhere.
All tenure colours, radius bounds, and category strings from config.py.
"""

from __future__ import annotations

import folium
from folium.plugins import MiniMap
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich import box

from config import (
    MAP_RADIUS_MAX,
    MAP_RADIUS_MIN,
    MAP_TILE_PROVIDER,
    MIN_RESULTS_WARNING,
    OUTPUT_MAP,
    OUTPUT_TABLE,
    OUTPUT_BOTH,
    TENURE_COLORS,
    TENURE_DISPLAY,
    TENURE_FORESTRY,
    TENURE_CROWN,
    TENURE_NP,
    TENURE_UNKNOWN,
    SearchConfig,
)

console = Console()

# Block characters for the score bar
_BLOCK_FULL  = "█"
_BLOCK_EMPTY = "░"
_BAR_WIDTH   = 10


# ---------------------------------------------------------------------------
# Score bar helper
# ---------------------------------------------------------------------------

def _score_bar(score: float, max_score: float = 100.0) -> str:
    """
    Render a 10-block coloured bar proportional to score.
    Green >= 70, yellow 40-69, red < 40.
    """
    ratio = max(0.0, min(1.0, score / max_score))
    filled = round(ratio * _BAR_WIDTH)
    bar = _BLOCK_FULL * filled + _BLOCK_EMPTY * (_BAR_WIDTH - filled)

    if score >= 70:
        colour = "green"
    elif score >= 40:
        colour = "yellow"
    else:
        colour = "red"

    return f"[{colour}]{bar}[/{colour}] {score}"


# ---------------------------------------------------------------------------
# Tenure pill helper
# ---------------------------------------------------------------------------

def _tenure_pill(tenure: str) -> str:
    """Return a colour-coded Rich markup string for the tenure category."""
    label = TENURE_DISPLAY.get(tenure, tenure)
    match tenure:
        case t if t == TENURE_FORESTRY:
            return f"[green]{label}[/green]"
        case t if t == TENURE_CROWN:
            return f"[cyan]{label}[/cyan]"
        case t if t == TENURE_NP:
            return f"[yellow]{label}[/yellow]"
        case _:
            return f"[dim]{label}[/dim]"


# ---------------------------------------------------------------------------
# Rich table
# ---------------------------------------------------------------------------

def rich_table(results: list[dict], config: SearchConfig) -> None:
    """
    Print a Rich table of scored campsites to the terminal.

    Columns: Rank | Name | Score | Dist from origin | River | Bush | Tenure | Fee
    Followed by a footer panel with result count and data sources.
    """
    if not results:
        console.print(Panel(
            "[yellow]No results to display.[/yellow]\n"
            "Try relaxing thresholds via [bold]Edit preferences[/bold] (option 3).",
            title="[yellow]No results[/yellow]",
            border_style="yellow",
        ))
        return

    if len(results) < MIN_RESULTS_WARNING:
        console.print(Panel(
            f"[yellow]Only {len(results)} result(s) found.[/yellow] "
            "Consider increasing max distance or relaxing filters via "
            "[bold]Edit preferences[/bold] (option 3).",
            title="[yellow]Few results[/yellow]",
            border_style="yellow",
        ))

    table = Table(
        box=box.ROUNDED,
        show_header=True,
        header_style="bold",
        border_style="dim",
        expand=False,
        title="[bold]Campsite candidates[/bold]",
    )

    table.add_column("Rank",            width=5,  justify="right")
    table.add_column("Name",            min_width=20, max_width=30)
    table.add_column("Score",           min_width=18)
    table.add_column("From origin",     width=12, justify="right")
    table.add_column("River",           width=10, justify="right")
    table.add_column("Bush",            width=10, justify="right")
    table.add_column("Tenure",          min_width=14)
    table.add_column("Fee",             width=9)

    # Compute max score for proportional bar scaling
    max_score = max((r["score"] for r in results), default=100.0)

    for i, site in enumerate(results, start=1):
        rank_cell = "[bold yellow]★ 1[/bold yellow]" if i == 1 else str(i)

        name = site["name"]
        if len(name) > 28:
            name = name[:27] + "…"

        river = (
            f"[blue]{site['river_dist_m']} m[/blue]"
            if site["river_dist_m"] is not None
            else "[dim]—[/dim]"
        )

        bush_val = site["bush_dist_m"]
        if bush_val is None:
            bush = "[dim]—[/dim]"
        elif bush_val == 0:
            bush = "[green]0 m[/green]"
        else:
            bush = f"[cyan]{bush_val} m[/cyan]"

        fee = site["fee"]
        match fee:
            case "free":
                fee_cell = "[green]free[/green]"
            case "paid":
                fee_cell = "[yellow]paid[/yellow]"
            case _:
                fee_cell = "[dim]unknown[/dim]"

        table.add_row(
            rank_cell,
            name,
            _score_bar(site["score"], max_score),
            f"{site['origin_dist_km']} km",
            river,
            bush,
            _tenure_pill(site["tenure"]),
            fee_cell,
        )

    console.print()
    console.print(table)

    sources: list[str] = ["OSM"]
    if config.use_list_tasmania:
        sources.append("LIST Tasmania")
    if config.use_wikicamps:
        sources.append("WikiCamps (exclusion)")

    console.print(Panel(
        f"Showing top {len(results)} results  ·  "
        f"Data: {' + '.join(sources)}\n"
        "All distances measured in projected metres (GDA2020)",
        border_style="dim",
    ))


# ---------------------------------------------------------------------------
# Folium map
# ---------------------------------------------------------------------------

def folium_map(results: list[dict], config: SearchConfig) -> None:
    """
    Build and save an interactive Folium HTML map with Circle markers.

    Circle size scales with score. Colour encodes tenure category.
    No pin markers for campsites — circles only.
    Includes a MiniMap plugin and an HTML legend overlay.
    """
    m = folium.Map(
        location=[config.origin_lat, config.origin_lng],
        zoom_start=10,
        tiles=MAP_TILE_PROVIDER,
    )

    # Origin marker
    folium.Marker(
        location=[config.origin_lat, config.origin_lng],
        popup=f"Starting point: {config.origin_name}",
        icon=folium.Icon(color="blue", icon="home"),
    ).add_to(m)

    for i, site in enumerate(results, start=1):
        color  = TENURE_COLORS.get(site["tenure"], TENURE_COLORS[TENURE_UNKNOWN])
        radius = MAP_RADIUS_MIN + (site["score"] / 100.0) * (MAP_RADIUS_MAX - MAP_RADIUS_MIN)

        river_str = f"{site['river_dist_m']} m" if site["river_dist_m"] is not None else "—"
        bush_str  = f"{site['bush_dist_m']} m"  if site["bush_dist_m"]  is not None else "—"
        tenure_label = TENURE_DISPLAY.get(site["tenure"], site["tenure"])

        # Score breakdown rows
        river_pts   = site.get("river_score", 0)
        bush_pts    = site.get("bush_score", 0)
        tenure_pts  = site.get("tenure_score", 0)
        tag_pts     = site.get("tag_score", 0)
        tenure_sign = "+" if tenure_pts >= 0 else ""

        popup_html = (
            f"<b>#{i} {site['name']}</b><br>"
            f"<hr style='margin:4px 0'>"
            f"<b>Score: {site['score']}</b><br>"
            f"<table style='font-size:12px;border-collapse:collapse'>"
            f"<tr><td>&#x1F4A7; River</td>"
            f"<td style='padding-left:8px'>{river_str}</td>"
            f"<td style='padding-left:8px;color:#2980b9'>+{river_pts}</td></tr>"
            f"<tr><td>&#x1F333; Bush</td>"
            f"<td style='padding-left:8px'>{bush_str}</td>"
            f"<td style='padding-left:8px;color:#27ae60'>+{bush_pts}</td></tr>"
            f"<tr><td>&#x1F3D5; Tenure</td>"
            f"<td style='padding-left:8px'>{tenure_label}</td>"
            f"<td style='padding-left:8px'>{tenure_sign}{tenure_pts}</td></tr>"
            f"<tr><td>&#x1F3F7; Tags</td>"
            f"<td style='padding-left:8px'>&nbsp;</td>"
            f"<td style='padding-left:8px'>+{tag_pts}</td></tr>"
            f"</table>"
            f"<hr style='margin:4px 0'>"
            f"Fee: {site['fee']} &nbsp;|&nbsp; "
            f"{site['origin_dist_km']} km from origin<br>"
            f'<a href="https://maps.google.com/?q={site["lat"]},{site["lng"]}" '
            f'target="_blank">Open in Google Maps</a>'
        )

        folium.Circle(
            location=[site["lat"], site["lng"]],
            radius=radius,
            color=color,
            weight=2,
            fill=True,
            fill_color=color,
            fill_opacity=0.35,
            opacity=0.9,
            popup=folium.Popup(popup_html, max_width=280),
            tooltip=f"#{i} {site['name']} — score {site['score']}",
        ).add_to(m)

    # Legend
    legend_html = """
<div style="position:absolute;bottom:30px;left:30px;z-index:1000;
            background:white;padding:12px 16px;border-radius:8px;
            border:1px solid #ccc;font-size:13px;line-height:1.8">
  <b>Tenure type</b><br>
  <span style="color:#27ae60">&#9679;</span> State forest (Forestry Tas)<br>
  <span style="color:#1abc9c">&#9679;</span> Crown land<br>
  <span style="color:#f39c12">&#9679;</span> National park / reserve<br>
  <span style="color:#7f8c8d">&#9679;</span> Unknown tenure<br>
  <br><b>Circle size</b> = score (larger = better)
</div>
"""
    m.get_root().html.add_child(folium.Element(legend_html))

    MiniMap().add_to(m)

    m.save(config.map_filename)

    console.print(Panel(
        f"Map saved: [bold]{config.map_filename}[/bold]\n"
        "Open in any browser to explore results\n"
        "Circle size = score  ·  Colour = tenure",
        title="[green]Map ready[/green]",
        border_style="green",
    ))
