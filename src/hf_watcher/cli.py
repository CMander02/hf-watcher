"""HF Watcher CLI — Monitor HuggingFace for new model releases."""

import typer
from rich.console import Console
from rich.table import Table
from rich import box
from datetime import datetime, timezone
from typing import Optional

from .config import Config
from .watcher import fetch_org_models, model_summary, is_monitorable

app = typer.Typer(name="hf-watcher", help="Monitor HuggingFace orgs for new models")
org_app = typer.Typer(help="Manage monitored organizations")
console = Console()


@app.callback()
def callback():
    pass


# ── org commands ──────────────────────────────────────────────


@org_app.command("add")
def org_add(
    slug: str = typer.Argument(..., help="HuggingFace org slug, e.g. mistralai"),
    name: str = typer.Option("", "--name", "-n", help="Display name (optional)"),
):
    """Add an organization to monitor."""
    cfg = Config()
    if cfg.add_org(slug, name):
        console.print(f"[green]✅ Added[/] [bold]{slug}[/] to watchlist")
    else:
        console.print(f"[yellow]⚠️  {slug}[/] is already being monitored")


@org_app.command("remove")
def org_remove(
    slug: str = typer.Argument(..., help="HuggingFace org slug to remove"),
):
    """Remove an organization from monitoring."""
    cfg = Config()
    if cfg.remove_org(slug):
        console.print(f"[red]🗑️  Removed[/] [bold]{slug}[/] from watchlist")
    else:
        console.print(f"[yellow]⚠️  {slug}[/] is not in the watchlist")


@org_app.command("list")
def org_list():
    """List all monitored organizations."""
    cfg = Config()
    orgs = cfg.orgs
    if not orgs:
        console.print("[yellow]No organizations being monitored.[/]")
        console.print("  Add one: [bold]hf-watcher org add <slug>[/]")
        return

    table = Table(box=box.SIMPLE)
    table.add_column("Org", style="cyan")
    table.add_column("Name", style="white")
    table.add_column("Added", style="dim")
    table.add_column("Known Models", style="blue", justify="right")

    for slug in orgs:
        info = cfg.org_info(slug)
        snap = cfg.get_snapshot(slug)
        table.add_row(
            slug,
            info.get("name", "") if info else "",
            info.get("added_at", "")[:10] if info else "",
            str(len(snap)) if snap else "—",
        )
    console.print(table)
    console.print(f"\nTotal: [bold]{len(orgs)}[/] org(s)")


# ── search / scan ─────────────────────────────────────────────


@org_app.command("search")
def org_search(
    org: Optional[str] = typer.Option(
        None, "--org", "-o", help="Specific org to scan (default: all)"
    ),
    verbose: bool = typer.Option(
        False, "--verbose", "-v", help="Show detailed model info"
    ),
    dry_run: bool = typer.Option(
        False, "--dry-run", help="Show new models without saving snapshot"
    ),
):
    """Scan monitored org(s) for new models on HuggingFace."""
    cfg = Config()
    orgs_to_scan = [org] if org else cfg.orgs

    if not orgs_to_scan:
        console.print("[yellow]No orgs to scan. Add one with:[/] hf-watcher org add <slug>")
        raise typer.Exit()

    total_new = 0
    total_found = 0
    errored = []

    for slug in orgs_to_scan:
        console.print(f"\n[bold cyan]🔍 Scanning[/] [bold]{slug}[/] ...")

        models = fetch_org_models(slug)
        if models is None:
            console.print(f"  [red]✗ Failed to fetch models for {slug}[/]")
            errored.append(slug)
            continue

        # Filter to monitorable models
        monitorable = [m for m in models if is_monitorable(m)]
        current_ids = {m["modelId"] for m in monitorable}
        known_ids = cfg.get_snapshot(slug)
        new_ids = current_ids - known_ids

        total_found += len(monitorable)
        total_new += len(new_ids)

        if new_ids:
            console.print(f"  [green]✨ {len(new_ids)} new model(s) found![/]")
            for mid in sorted(new_ids):
                detail = next((m for m in monitorable if m["modelId"] == mid), None)
                if detail:
                    s = model_summary(detail)
                    pipe = f" [{s['pipeline']}]" if s["pipeline"] else ""
                    likes = f" ♥{s['likes']}" if s.get("likes") else ""
                    console.print(
                        f"    [bold cyan]→[/] [link=https://huggingface.co/{mid}]{mid}[/]{pipe}{likes}"
                    )
                    if verbose:
                        console.print(f"       Tags: {', '.join(s['tags'][:8])}")
                        console.print(f"       Downloads: {s['downloads']:,}")
        else:
            console.print(f"  [dim]No new models[/]")

        if not dry_run:
            cfg.update_snapshot(slug, list(current_ids))

    cfg.last_scan = datetime.now(timezone.utc).isoformat()

    # Summary
    console.print("\n" + "─" * 50)
    style = "bold green" if not errored else "bold yellow"
    console.print(f"Scanned [bold]{len(orgs_to_scan) - len(errored)}[/] org(s)", style=style)
    console.print(f"Models found: [bold]{total_found}[/]")
    console.print(f"[green]New: [bold]{total_new}[/][/]", style="bold green")
    if errored:
        console.print(f"[red]Failed: {', '.join(errored)}[/]")
    if dry_run:
        console.print("[dim](dry-run — snapshot NOT updated)[/]")


# ── scan alias ────────────────────────────────────────────────


@app.command("scan")
def scan(
    org: Optional[str] = typer.Option(
        None, "--org", "-o", help="Specific org to scan"
    ),
    verbose: bool = typer.Option(False, "--verbose", "-v"),
):
    """Alias for 'org search'. Scan for new models."""
    org_search(org=org, verbose=verbose, dry_run=False)


@app.command("status")
def status():
    """Show monitoring status summary."""
    cfg = Config()
    orgs = cfg.orgs
    last = cfg.last_scan

    table = Table(title="HF Watcher Status", box=box.SIMPLE)
    table.add_column("Metric", style="cyan")
    table.add_column("Value", style="white")

    table.add_row("Monitored Orgs", str(len(orgs)))
    table.add_row("Last Scan", last[:19] if last else "[yellow]Never[/]")
    table.add_row("Config Path", str(cfg.path))
    console.print(table)

    if orgs:
        console.print("\n[bold]Orgs:[/] " + ", ".join(f"[cyan]{o}[/]" for o in orgs))


# ── register subcommands ──────────────────────────────────────

app.add_typer(org_app, name="org", help="Manage monitored organizations")

if __name__ == "__main__":
    app()
