"""
campfinder.py — Main entry point. Rich main menu and search orchestration.

Dispatches to interview, preferences, fetch, score, and render modules.
No global mutable state. All config passed explicitly.
"""

from __future__ import annotations

import os
import shutil
import sys
import time

from rich.console import Console
from rich.panel import Panel
from rich.prompt import Confirm, IntPrompt, Prompt
from rich.table import Table
from rich import box

import fetch
import render
import score
from config import (
    CACHE_DIR,
    DATA_DIR,
    MIN_RESULTS_WARNING,
    OUTPUT_BOTH,
    OUTPUT_MAP,
    OUTPUT_TABLE,
    PREFS_FILE,
    SearchConfig,
)
from interview import run_interview
from preferences import (
    data_source_menu,
    edit_preferences_menu,
    last_run_display,
    load_preferences,
    preferences_exist,
    save_preferences,
)

console = Console()


# ---------------------------------------------------------------------------
# Search pipeline
# ---------------------------------------------------------------------------

def run_search(config: SearchConfig) -> None:
    """
    Execute the full fetch → score → render pipeline.

    Fetches OSM, LIST Tasmania, and WikiCamps data according to config toggles,
    scores all candidates, then renders the requested output format.
    """
    console.print()
    console.print(Panel(
        f"Searching [bold]{config.max_dist_km} km[/bold] from "
        f"[bold]{config.origin_name}[/bold]"
        + (f"  ·  near river (<={config.max_river_m} m)" if config.near_river else "")
        + (f"  ·  near bush" if config.near_bush else "")
        + (f"  ·  [green]{config.fee_filter} sites[/green]" if config.fee_filter != "any" else ""),
        title="[bold cyan]Starting search[/bold cyan]",
        border_style="cyan",
    ))

    campsites  = fetch.get_campsites(config)
    waterways  = fetch.get_waterways(config) if config.use_osm and config.near_river else []
    forests    = fetch.get_forests(config)   if config.use_osm and config.near_bush  else []
    tenure     = fetch.get_tenure(config)    if config.use_list_tasmania              else {}
    excluded   = fetch.get_wikicamps(config) if config.use_wikicamps                  else set()

    console.print("[dim]Scoring candidates…[/dim]")
    results = score.score_all(config, campsites, waterways, forests, tenure, excluded)

    if not results:
        console.print(Panel(
            "[yellow]No sites survived all filters.[/yellow]\n"
            "Try relaxing thresholds via [bold]Edit preferences[/bold] (option 3).",
            title="[yellow]No results[/yellow]",
            border_style="yellow",
        ))
        return

    if config.output_mode in (OUTPUT_TABLE, OUTPUT_BOTH):
        render.rich_table(results, config)
    if config.output_mode in (OUTPUT_MAP, OUTPUT_BOTH):
        render.folium_map(results, config)


# ---------------------------------------------------------------------------
# Menu helpers
# ---------------------------------------------------------------------------

def _main_menu_panel(config: SearchConfig) -> None:
    """Render the main menu panel with profile info."""
    last = last_run_display(config)
    console.print(Panel(
        f"  [bold]1[/bold]  Search with saved preferences\n"
        f"  [bold]2[/bold]  New search  [dim](runs full interview, updates preferences)[/dim]\n"
        f"  [bold]3[/bold]  Edit preferences  [dim](change individual settings)[/dim]\n"
        f"  [bold]4[/bold]  Manage data sources\n"
        f"  [bold]5[/bold]  Clear cache\n"
        f"  [bold]6[/bold]  Quit",
        title=(
            f"[bold]Campsite Finder[/bold]  ·  "
            f"Profile: [cyan]\"{config.profile_name}\"[/cyan]  ·  [dim]{last}[/dim]"
        ),
        border_style="cyan",
        padding=(1, 2),
    ))


def _clear_cache_menu() -> None:
    """Show cache contents and optionally delete all cached files."""
    dirs = [d for d in (CACHE_DIR, DATA_DIR) if os.path.isdir(d)]

    if not dirs:
        console.print("[dim]No cache directories found.[/dim]")
        return

    table = Table(box=box.SIMPLE, show_header=True, header_style="bold")
    table.add_column("File",   min_width=40)
    table.add_column("Size",   width=10, justify="right")
    table.add_column("Age",    width=12, justify="right")

    now = time.time()
    any_files = False
    for d in dirs:
        for fname in sorted(os.listdir(d)):
            fpath = os.path.join(d, fname)
            if not os.path.isfile(fpath):
                continue
            size = os.path.getsize(fpath)
            age_s = now - os.path.getmtime(fpath)
            age_str = (
                f"{int(age_s // 3600)}h ago"  if age_s < 86400
                else f"{int(age_s // 86400)}d ago"
            )
            size_str = (
                f"{size // 1024} KB" if size >= 1024
                else f"{size} B"
            )
            table.add_row(os.path.join(d, fname), size_str, age_str)
            any_files = True

    if not any_files:
        console.print("[dim]Cache is empty.[/dim]")
        return

    console.print(table)

    if Confirm.ask("Clear all cached data?", default=False):
        for d in dirs:
            shutil.rmtree(d, ignore_errors=True)
            os.makedirs(d, exist_ok=True)
        console.print("[green]Cache cleared.[/green]")
    else:
        console.print("[dim]Cache kept.[/dim]")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    """
    Entry point.

    First run (no preferences file): show welcome, run full interview, search.
    Subsequent runs: show main menu and dispatch to selected option.
    """
    # Ensure runtime directories exist
    os.makedirs(CACHE_DIR, exist_ok=True)
    os.makedirs(DATA_DIR,  exist_ok=True)

    # ----------------------------------------------------------------
    # First run
    # ----------------------------------------------------------------
    if not preferences_exist():
        console.print(Panel(
            "Welcome to [bold]Campsite Finder[/bold]!\n\n"
            "Find unmarked, unofficial campsites using OpenStreetMap terrain data,\n"
            "LIST Tasmania land tenure, and WikiCamps as an exclusion layer.\n\n"
            "Let's set up your first search.",
            title="[bold cyan]Campsite Finder[/bold cyan]",
            border_style="cyan",
            padding=(1, 2),
        ))

        config = run_interview()
        save_preferences(config)
        run_search(config)
        return

    # ----------------------------------------------------------------
    # Subsequent runs — main menu loop
    # ----------------------------------------------------------------
    config = load_preferences()

    while True:
        console.print()
        _main_menu_panel(config)

        while True:
            try:
                choice = IntPrompt.ask("Select option", default=1)
                if 1 <= choice <= 6:
                    break
                console.print("[red]Enter a number from 1 to 6.[/red]")
            except Exception:
                console.print("[red]Enter a number from 1 to 6.[/red]")

        match choice:
            case 1:
                run_search(config)

            case 2:
                config = run_interview()
                if Confirm.ask("Save these as your new preferences?", default=True):
                    save_preferences(config)
                run_search(config)

            case 3:
                config = edit_preferences_menu(config)

            case 4:
                config = data_source_menu(config)

            case 5:
                _clear_cache_menu()

            case 6:
                console.print(Panel(
                    "Happy camping. Always check current access conditions before visiting.",
                    title="[dim]Goodbye[/dim]",
                    border_style="dim",
                ))
                sys.exit(0)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        console.print("\n[dim]Interrupted.[/dim]")
        sys.exit(0)
    except Exception:
        console.print_exception()
        sys.exit(1)
