"""
interview.py — One-question-at-a-time CLI interview that builds a SearchConfig.

All output via rich.console.Console(). No print() anywhere.
"""

from __future__ import annotations

from geopy.geocoders import Nominatim
from geopy.exc import GeocoderServiceError, GeocoderTimedOut
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Confirm, Prompt
from rich.table import Table
from rich import box

from config import (
    FEE_ANY,
    FEE_FREE,
    FEE_PAID,
    OUTPUT_BOTH,
    OUTPUT_MAP,
    OUTPUT_TABLE,
    SCALE_TO_WEIGHT,
    SearchConfig,
)

console = Console()

_GEOCODER = Nominatim(user_agent="campfinder/1.0")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _question_panel(title: str, subtitle: str, body: str = "") -> None:
    """Render a question Panel with optional body text."""
    content = body if body else ""
    console.print(Panel(
        content,
        title=f"[bold cyan]{title}[/bold cyan]",
        subtitle=f"[dim]{subtitle}[/dim]",
        border_style="cyan",
        padding=(1, 2),
    ))


def _ask_int(prompt: str, default: int, lo: int, hi: int) -> int:
    """Prompt for an integer in [lo, hi], repeating on bad input."""
    while True:
        raw = Prompt.ask(prompt, default=str(default))
        try:
            v = int(raw)
            if lo <= v <= hi:
                return v
            console.print(f"  [red]Must be between {lo} and {hi}.[/red]")
        except ValueError:
            console.print("  [red]Please enter a whole number.[/red]")


def _ask_scale(prompt: str, default: int) -> int:
    """Prompt for a 1–5 importance score, return internal weight."""
    while True:
        raw = Prompt.ask(f"  {prompt} [1–5, default {default}]", default=str(default))
        try:
            v = int(raw)
            if 1 <= v <= 5:
                return SCALE_TO_WEIGHT[v]
            console.print("  [red]Enter a number from 1 to 5.[/red]")
        except ValueError:
            console.print("  [red]Enter a number from 1 to 5.[/red]")


# ---------------------------------------------------------------------------
# Individual question functions
# ---------------------------------------------------------------------------

def _q1_origin(cfg: SearchConfig) -> SearchConfig:
    """Q1 — Origin location with geocoding."""
    _question_panel(
        "Where are you starting from?",
        "Question 1 of 8",
        "Enter a town, suburb, or address in Tasmania (or elsewhere in Australia).",
    )
    while True:
        name = Prompt.ask("  Town, suburb, or address")
        if not name.strip():
            console.print("  [red]Please enter a location.[/red]")
            continue
        console.print("  [dim]Geocoding…[/dim]")
        try:
            location = _GEOCODER.geocode(name, timeout=10)
        except (GeocoderServiceError, GeocoderTimedOut) as e:
            console.print(Panel(
                f"[red]Geocoding failed:[/red] {e}\nCheck your internet connection and try again.",
                title="[red]Geocode error[/red]",
                border_style="red",
            ))
            continue

        if location is None:
            console.print(Panel(
                f"[red]Could not find '{name}'.[/red] "
                "Try a more specific place name (e.g. 'Devonport, Tasmania').",
                title="[red]Location not found[/red]",
                border_style="red",
            ))
            continue

        console.print(
            f"  [green]Found:[/green] {location.address} "
            f"({location.latitude:.3f}, {location.longitude:.3f})"
        )
        cfg.origin_name = location.address
        cfg.origin_lat = location.latitude
        cfg.origin_lng = location.longitude
        return cfg


def _q2_radius(cfg: SearchConfig) -> SearchConfig:
    """Q2 — Search radius in km."""
    _question_panel(
        "How far are you willing to travel?",
        "Question 2 of 8",
    )
    cfg.max_dist_km = _ask_int("  Maximum distance in kilometres", 50, 5, 500)
    return cfg


def _q3_unmarked(cfg: SearchConfig) -> SearchConfig:
    """Q3 — Unmarked/unofficial sites only."""
    _question_panel(
        "What kind of sites are you looking for?",
        "Question 3 of 8",
        "Unmarked sites are locations not listed in any campsite database —\n"
        "flat ground near water, inside state forest, etc.",
    )
    cfg.unmarked_only = Confirm.ask("  Find unmarked/unofficial sites only?", default=True)
    return cfg


def _q4_river(cfg: SearchConfig) -> SearchConfig:
    """Q4 — River/stream proximity."""
    _question_panel(
        "Do you want to camp near a river or stream?",
        "Question 4 of 8",
    )
    cfg.near_river = Confirm.ask("  Near a river or stream?", default=True)
    if cfg.near_river:
        cfg.max_river_m = _ask_int(
            "  Maximum distance from water in metres", 500, 10, 5000
        )
    return cfg


def _q5_bush(cfg: SearchConfig) -> SearchConfig:
    """Q5 — Bush/forest proximity."""
    _question_panel(
        "Do you want to camp near bush or forest?",
        "Question 5 of 8",
    )
    cfg.near_bush = Confirm.ask("  Near bush or forest?", default=True)
    if cfg.near_bush:
        cfg.max_bush_m = _ask_int(
            "  Maximum distance from bush or forest in metres", 1000, 10, 5000
        )
    return cfg


def _q6_fee(cfg: SearchConfig) -> SearchConfig:
    """Q6 — Cost preference."""
    _question_panel(
        "Any preference on site fees?",
        "Question 6 of 8",
        "  1. Free sites only\n  2. Paid sites only\n  3. No preference",
    )
    while True:
        raw = Prompt.ask("  Enter 1, 2, or 3", default="1")
        match raw.strip():
            case "1":
                cfg.fee_filter = FEE_FREE
                break
            case "2":
                cfg.fee_filter = FEE_PAID
                break
            case "3":
                cfg.fee_filter = FEE_ANY
                break
            case _:
                console.print("  [red]Enter 1, 2, or 3.[/red]")
    return cfg


def _q7_weights(cfg: SearchConfig) -> SearchConfig:
    """Q7 — Scoring priorities (1–5 importance scale)."""
    _question_panel(
        "How important is each factor to you?",
        "Question 7 of 8",
        "Score 1 (not important) to 5 (essential).\n"
        "Total weights are normalised automatically.",
    )
    cfg.weight_river = _ask_scale("River / water proximity importance", 4)
    cfg.weight_bush  = _ask_scale("Bush / forest proximity importance", 3)
    cfg.weight_tags  = _ask_scale("Site quality tags importance      ", 2)
    return cfg


def _q8_output(cfg: SearchConfig) -> SearchConfig:
    """Q8 — Output format."""
    _question_panel(
        "How would you like your results?",
        "Question 8 of 8",
        "  1. Table in terminal only\n"
        "  2. HTML map only\n"
        "  3. Both table and map  [bold](recommended)[/bold]",
    )
    while True:
        raw = Prompt.ask("  Enter 1, 2, or 3", default="3")
        match raw.strip():
            case "1":
                cfg.output_mode = OUTPUT_TABLE
                break
            case "2":
                cfg.output_mode = OUTPUT_MAP
                break
            case "3":
                cfg.output_mode = OUTPUT_BOTH
                break
            case _:
                console.print("  [red]Enter 1, 2, or 3.[/red]")

    if cfg.output_mode in (OUTPUT_MAP, OUTPUT_BOTH):
        cfg.map_filename = Prompt.ask(
            "  Map output filename", default="campsites_map.html"
        )
    return cfg


# ---------------------------------------------------------------------------
# Summary panel
# ---------------------------------------------------------------------------

def _show_summary(cfg: SearchConfig) -> None:
    """Show a two-column summary table of the completed interview."""
    table = Table(
        box=box.ROUNDED,
        show_header=True,
        header_style="bold",
        border_style="green",
        expand=False,
    )
    table.add_column("Setting",  style="bold", min_width=26)
    table.add_column("Value",    min_width=30)

    fee_labels  = {FEE_FREE: "Free only", FEE_PAID: "Paid only", FEE_ANY: "No preference"}
    mode_labels = {OUTPUT_TABLE: "Table only", OUTPUT_MAP: "Map only", OUTPUT_BOTH: "Both"}

    rows = [
        ("Origin",             cfg.origin_name or "(not set)"),
        ("Max distance",       f"{cfg.max_dist_km} km"),
        ("Unmarked sites only", "Yes" if cfg.unmarked_only else "No"),
        ("Near river",
         f"Yes, within {cfg.max_river_m} m" if cfg.near_river else "No"),
        ("Near bush/forest",
         f"Yes, within {cfg.max_bush_m} m" if cfg.near_bush else "No"),
        ("Fee filter",         fee_labels.get(cfg.fee_filter, cfg.fee_filter)),
        ("River weight",       str(cfg.weight_river)),
        ("Bush weight",        str(cfg.weight_bush)),
        ("Tag weight",         str(cfg.weight_tags)),
        ("Output mode",        mode_labels.get(cfg.output_mode, cfg.output_mode)),
    ]
    if cfg.output_mode in (OUTPUT_MAP, OUTPUT_BOTH):
        rows.append(("Map filename", cfg.map_filename))

    for setting, value in rows:
        table.add_row(setting, value)

    console.print()
    console.print(Panel(
        table,
        title="[bold green]Search summary[/bold green]",
        border_style="green",
        padding=(1, 2),
    ))


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

def run_interview() -> SearchConfig:
    """
    Run the full one-question-at-a-time interview.
    Returns a completed SearchConfig.
    Repeats from Q1 if the user declines the summary confirmation.
    """
    while True:
        cfg = SearchConfig()

        cfg = _q1_origin(cfg)
        cfg = _q2_radius(cfg)
        cfg = _q3_unmarked(cfg)
        cfg = _q4_river(cfg)
        cfg = _q5_bush(cfg)
        cfg = _q6_fee(cfg)
        cfg = _q7_weights(cfg)
        cfg = _q8_output(cfg)

        _show_summary(cfg)

        if Confirm.ask("  Ready to search?", default=True):
            return cfg

        console.print("\n[dim]Restarting interview from the beginning…[/dim]\n")
