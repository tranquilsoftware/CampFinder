"""
preferences.py — YAML persistence and interactive preferences edit menu.

Handles:
  - Saving SearchConfig to preferences.yaml
  - Loading SearchConfig from preferences.yaml
  - Interactive numbered-row edit menu via Rich
  - Data source toggle menu via Rich
"""

from __future__ import annotations

import os
from datetime import datetime
from typing import Any

import yaml
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Confirm, Prompt
from rich.table import Table
from rich import box

from config import PREFS_FILE, SearchConfig

console = Console()


# ---------------------------------------------------------------------------
# Save
# ---------------------------------------------------------------------------

def save_preferences(config: SearchConfig, path: str = PREFS_FILE) -> None:
    """
    Serialise a SearchConfig to a YAML file.
    Sets last_run to the current ISO datetime before saving.
    """
    config.last_run = datetime.now().isoformat(timespec="seconds")

    data: dict[str, Any] = {
        "profile_name": config.profile_name,
        "last_run": config.last_run,
        "origin": {
            "name": config.origin_name,
            "lat": config.origin_lat,
            "lng": config.origin_lng,
        },
        "search": {
            "max_dist_km": config.max_dist_km,
            "near_river": config.near_river,
            "max_river_m": config.max_river_m,
            "near_bush": config.near_bush,
            "max_bush_m": config.max_bush_m,
            "fee_filter": config.fee_filter,
            "unmarked_only": config.unmarked_only,
            "unnamed_only": config.unnamed_only,
        },
        "scoring_weights": {
            "river": config.weight_river,
            "bush": config.weight_bush,
            "tags": config.weight_tags,
            "bonus_forestry_tas": config.bonus_forestry_tas,
            "bonus_crown_land": config.bonus_crown_land,
            "penalty_national_park": config.penalty_national_park,
            "penalty_private": config.penalty_private,
        },
        "data_sources": {
            "osm": config.use_osm,
            "list_tasmania": config.use_list_tasmania,
            "wikicamps": config.use_wikicamps,
        },
        "output": {
            "mode": config.output_mode,
            "map_filename": config.map_filename,
        },
    }

    try:
        with open(path, "w", encoding="utf-8") as f:
            yaml.dump(data, f, default_flow_style=False, allow_unicode=True, sort_keys=False)
        console.print(f"[dim]Preferences saved to {path}[/dim]")
    except OSError as e:
        console.print(Panel(
            f"[red]Could not save preferences:[/red] {e}",
            title="[red]Save error[/red]",
            border_style="red",
        ))


# ---------------------------------------------------------------------------
# Load
# ---------------------------------------------------------------------------

def load_preferences(path: str = PREFS_FILE) -> SearchConfig:
    """
    Deserialise a SearchConfig from a YAML file.
    Returns a default SearchConfig if the file does not exist.
    Shows a red warning and returns defaults on parse error.
    """
    if not os.path.exists(path):
        return SearchConfig()

    try:
        with open(path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
    except yaml.YAMLError as e:
        console.print(Panel(
            f"[red]Could not parse preferences file:[/red] {e}\n"
            "[yellow]Using default settings.[/yellow]",
            title="[red]Preferences error[/red]",
            border_style="red",
        ))
        return SearchConfig()

    if not isinstance(data, dict):
        return SearchConfig()

    cfg = SearchConfig()

    cfg.profile_name = data.get("profile_name", "default")
    cfg.last_run = data.get("last_run", "")

    origin = data.get("origin", {})
    cfg.origin_name = origin.get("name", "")
    cfg.origin_lat = float(origin.get("lat", 0.0))
    cfg.origin_lng = float(origin.get("lng", 0.0))

    search = data.get("search", {})
    cfg.max_dist_km = int(search.get("max_dist_km", 50))
    cfg.near_river = bool(search.get("near_river", True))
    cfg.max_river_m = int(search.get("max_river_m", 500))
    cfg.near_bush = bool(search.get("near_bush", True))
    cfg.max_bush_m = int(search.get("max_bush_m", 1000))
    cfg.fee_filter = search.get("fee_filter", "free")
    cfg.unmarked_only = bool(search.get("unmarked_only", True))
    cfg.unnamed_only = bool(search.get("unnamed_only", True))

    weights = data.get("scoring_weights", {})
    cfg.weight_river = int(weights.get("river", 40))
    cfg.weight_bush = int(weights.get("bush", 30))
    cfg.weight_tags = int(weights.get("tags", 30))
    cfg.bonus_forestry_tas = int(weights.get("bonus_forestry_tas", 25))
    cfg.bonus_crown_land = int(weights.get("bonus_crown_land", 10))
    cfg.penalty_national_park = int(weights.get("penalty_national_park", -15))
    cfg.penalty_private = int(weights.get("penalty_private", -999))

    sources = data.get("data_sources", {})
    cfg.use_osm = bool(sources.get("osm", True))
    cfg.use_list_tasmania = bool(sources.get("list_tasmania", True))
    cfg.use_wikicamps = bool(sources.get("wikicamps", True))

    output = data.get("output", {})
    cfg.output_mode = output.get("mode", "both")
    cfg.map_filename = output.get("map_filename", "campsites_map.html")

    return cfg


def preferences_exist(path: str = PREFS_FILE) -> bool:
    """Return True if a preferences file exists at path."""
    return os.path.exists(path)


def last_run_display(config: SearchConfig) -> str:
    """Return a human-readable string describing how long ago the last run was."""
    if not config.last_run:
        return "never run"
    try:
        last = datetime.fromisoformat(config.last_run)
        delta = datetime.now() - last
        days = delta.days
        hours = delta.seconds // 3600
        if days == 0 and hours == 0:
            return "last run just now"
        if days == 0:
            return f"last run {hours}h ago"
        if days == 1:
            return "last run yesterday"
        return f"last run {days} days ago"
    except ValueError:
        return "last run unknown"


# ---------------------------------------------------------------------------
# Edit preferences menu
# ---------------------------------------------------------------------------

_EDIT_ROWS: list[tuple[str, str, str, Any]] = [
    ("Origin",                  "origin_name",           "str",    None),
    ("Max distance (km)",       "max_dist_km",           "int",    (5, 500)),
    ("Unmarked sites only",     "unmarked_only",         "bool",   None),
    ("Unnamed sites only",      "unnamed_only",          "bool",   None),
    ("Near river",              "near_river",            "bool",   None),
    ("Max river distance (m)",  "max_river_m",           "int",    (10, 5000)),
    ("Near bush/forest",        "near_bush",             "bool",   None),
    ("Max bush distance (m)",   "max_bush_m",            "int",    (10, 5000)),
    ("Fee filter",              "fee_filter",            "choice", ["free", "paid", "any"]),
    ("River weight",            "weight_river",          "int",    (10, 50)),
    ("Bush weight",             "weight_bush",           "int",    (10, 50)),
    ("Tag weight",              "weight_tags",           "int",    (10, 50)),
    ("Forestry Tas bonus",      "bonus_forestry_tas",    "int",    (0, 50)),
    ("Crown land bonus",        "bonus_crown_land",      "int",    (0, 50)),
    ("National park penalty",   "penalty_national_park", "int",    (-50, 0)),
    ("Output mode",             "output_mode",           "choice", ["table", "map", "both"]),
    ("Map filename",            "map_filename",          "str",    None),
    ("Profile name",            "profile_name",          "str",    None),
]


def _format_value(config: SearchConfig, attr: str, kind: str) -> str:
    """Format a config value for display in the edit table."""
    val = getattr(config, attr)
    if kind == "bool":
        return "[green]Yes[/green]" if val else "[dim]No[/dim]"
    if attr == "fee_filter":
        return {"free": "[green]Free only[/green]",
                "paid": "[yellow]Paid only[/yellow]",
                "any":  "[dim]No preference[/dim]"}.get(str(val), str(val))
    if attr == "output_mode":
        return {"table": "Table only", "map": "Map only",
                "both": "Both"}.get(str(val), str(val))
    if attr in ("weight_river", "weight_bush", "weight_tags",
                "bonus_forestry_tas", "bonus_crown_land"):
        return f"[cyan]+{val}[/cyan]"
    if attr in ("penalty_national_park", "penalty_private"):
        return f"[yellow]{val}[/yellow]"
    return str(val)


def _build_edit_table(config: SearchConfig) -> Table:
    """Build a Rich table of all editable preferences rows."""
    table = Table(
        box=box.ROUNDED,
        show_header=True,
        header_style="bold",
        border_style="dim",
        expand=False,
    )
    table.add_column("#",            style="dim", width=4, justify="right")
    table.add_column("Setting",      style="bold", min_width=24)
    table.add_column("Current value", min_width=22)

    for i, (label, attr, kind, _) in enumerate(_EDIT_ROWS, start=1):
        table.add_row(str(i), label, _format_value(config, attr, kind))
    return table


def _edit_single_row(config: SearchConfig, row_index: int) -> SearchConfig:
    """Prompt the user to edit a single preference row (1-indexed)."""
    label, attr, kind, constraints = _EDIT_ROWS[row_index - 1]
    current = getattr(config, attr)

    console.print(f"\n[bold]Editing:[/bold] {label}  [dim](current: {current})[/dim]\n")

    if kind == "bool":
        new_val = Confirm.ask(f"  {label}?", default=current)
        setattr(config, attr, new_val)

    elif kind == "int":
        lo, hi = constraints
        while True:
            raw = Prompt.ask(f"  Enter value ({lo}–{hi})", default=str(current))
            try:
                v = int(raw)
                if lo <= v <= hi:
                    setattr(config, attr, v)
                    break
                console.print(f"  [red]Must be between {lo} and {hi}.[/red]")
            except ValueError:
                console.print("  [red]Please enter a whole number.[/red]")

    elif kind == "choice":
        options = constraints
        opts_display = " / ".join(
            f"[bold]{o}[/bold]" if o == current else o for o in options
        )
        console.print(f"  Options: {opts_display}")
        while True:
            raw = Prompt.ask("  Choice", default=current)
            if raw in options:
                setattr(config, attr, raw)
                break
            console.print(f"  [red]Must be one of: {', '.join(options)}[/red]")

    elif kind == "str":
        if attr == "origin_name":
            console.print(
                "  [yellow]Note:[/yellow] changing the origin name here updates the "
                "label only.\n"
                "  To re-geocode a new location, use [bold]New search[/bold] from the main menu."
            )
        new_val = Prompt.ask(f"  {label}", default=str(current))
        setattr(config, attr, new_val)

    return config


def edit_preferences_menu(config: SearchConfig) -> SearchConfig:
    """
    Show the full preferences edit menu.
    Loops until the user presses Enter with no input.
    Auto-saves after each change.
    """
    while True:
        console.print()
        console.print(_build_edit_table(config))
        console.print(
            "\n[dim]Enter a row number to edit that setting, "
            "or press [bold]Enter[/bold] to return to the main menu.[/dim]"
        )

        raw = Prompt.ask("  Edit row", default="")
        if raw.strip() == "":
            break

        try:
            row = int(raw.strip())
            if 1 <= row <= len(_EDIT_ROWS):
                config = _edit_single_row(config, row)
                save_preferences(config)
            else:
                console.print(f"  [red]Enter a number between 1 and {len(_EDIT_ROWS)}.[/red]")
        except ValueError:
            console.print("  [red]Please enter a row number.[/red]")

    return config


# ---------------------------------------------------------------------------
# Data source toggle menu
# ---------------------------------------------------------------------------

def data_source_menu(config: SearchConfig) -> SearchConfig:
    """
    Show a checklist of data source toggles.
    OSM cannot be disabled.
    Auto-saves on exit.
    """
    while True:
        console.print()

        osm_tick  = "[green]x[/green]"
        list_tick = "[green]x[/green]" if config.use_list_tasmania else " "
        wiki_tick = "[green]x[/green]" if config.use_wikicamps else " "

        console.print(Panel(
            f"  [{osm_tick}] [bold]1. OpenStreetMap[/bold]  "
            f"[dim](terrain, waterways, forests — always on)[/dim]\n"
            f"  [{list_tick}] [bold]2. LIST Tasmania[/bold]  "
            f"[dim](land tenure — Forestry Tas, Crown land, NP boundaries)[/dim]\n"
            f"  [{wiki_tick}] [bold]3. WikiCamps AU[/bold]   "
            f"[dim](exclusion layer — hides known campsites)[/dim]",
            title="[bold]Data sources[/bold]",
            border_style="dim",
        ))
        console.print("[dim]Enter 2 or 3 to toggle, or press Enter to go back.[/dim]")

        raw = Prompt.ask("  Toggle", default="")
        if raw.strip() == "":
            break

        match raw.strip():
            case "1":
                console.print(
                    "  [yellow]OpenStreetMap is always required and cannot be disabled.[/yellow]"
                )
            case "2":
                config.use_list_tasmania = not config.use_list_tasmania
                state = "enabled" if config.use_list_tasmania else "disabled"
                console.print(f"  LIST Tasmania [bold]{state}[/bold].")
                save_preferences(config)
            case "3":
                config.use_wikicamps = not config.use_wikicamps
                state = "enabled" if config.use_wikicamps else "disabled"
                console.print(f"  WikiCamps exclusion layer [bold]{state}[/bold].")
                save_preferences(config)
            case _:
                console.print("  [red]Enter 2 or 3.[/red]")

    return config
