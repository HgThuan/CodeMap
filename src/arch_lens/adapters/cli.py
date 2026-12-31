"""Typer CLI adapter (`init`, `sync`, `export`, `serve`)."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from arch_lens import __version__
from arch_lens.config import CONFIG_FILENAME, load_config
from arch_lens.core.models import RiskLevel
from arch_lens.core.pipeline import AnalysisPipeline
from arch_lens.generators.exporter import estimate_tokens, export_html_map, export_llms_context
from arch_lens.generators.templates import (
    render_claude_md_template,
    render_default_config_yaml,
)
from arch_lens.logging_config import configure_stderr_logging

app = typer.Typer(
    name="arch-lens",
    help="Zero-token static architecture analyzer for layered AI context (.ai-context/).",
    no_args_is_help=True,
    add_completion=False,
)

err_console = Console(stderr=True)


def _version_callback(value: bool) -> None:
    if value:
        err_console.print(f"arch-lens {__version__}")
        raise typer.Exit(code=0)


@app.callback()
def main_callback(
    version: Annotated[
        bool | None,
        typer.Option(
            "--version",
            "-V",
            help="Show arch-lens version and exit.",
            callback=_version_callback,
            is_eager=True,
        ),
    ] = None,
) -> None:
    """Configure stderr-safe logging before running commands."""
    _ = version
    configure_stderr_logging()


@app.command()
def init(
    root: Annotated[
        Path,
        typer.Option("--root", "-r", help="Target project root directory."),
    ] = Path(),
    force: Annotated[
        bool,
        typer.Option("--force", "-f", help="Overwrite existing templates if present."),
    ] = False,
) -> None:
    """Initialize `.arch-lens.yaml` and `CLAUDE.md` onboarding template."""
    project_root = root.resolve()
    project_root.mkdir(parents=True, exist_ok=True)

    config_file = project_root / CONFIG_FILENAME
    claude_file = project_root / "CLAUDE.md"

    actions: list[str] = []
    if config_file.exists() and not force:
        actions.append(f"[dim]Skipped existing[/dim] {CONFIG_FILENAME} (use --force to overwrite)")
    else:
        config_file.write_text(render_default_config_yaml(), encoding="utf-8")
        actions.append(f"[green]Created[/green] {CONFIG_FILENAME}")

    cfg = load_config(project_root)
    if claude_file.exists() and not force:
        actions.append("[dim]Skipped existing[/dim] CLAUDE.md (use --force to overwrite)")
    else:
        claude_file.write_text(
            render_claude_md_template(context_dir=cfg.output.context_dir),
            encoding="utf-8",
        )
        actions.append("[green]Created[/green] CLAUDE.md")

    err_console.print(
        Panel.fit(
            "\n".join(actions) + "\n\nNext step: run [bold cyan]arch-lens sync[/bold cyan]",
            title="arch-lens init",
            border_style="cyan",
        )
    )


@app.command()
def sync(
    root: Annotated[
        Path,
        typer.Option("--root", "-r", help="Target project root directory."),
    ] = Path(),
    force: Annotated[
        bool,
        typer.Option("--force", "-f", help="Force timestamp refresh even if unchanged."),
    ] = False,
) -> None:
    """Scan codebase and update `.ai-context/` architecture artifacts."""
    project_root = root.resolve()
    try:
        cfg = load_config(project_root)
        pipeline = AnalysisPipeline(project_root, config=cfg)
        report = pipeline.sync(force=force)
    except Exception as exc:
        err_console.print(f"[bold red]Sync failed:[/bold red] {exc}")
        raise typer.Exit(code=1) from exc

    doc = report.document
    high_risk_cnt = sum(
        1 for r in doc.dependency_graph.impact_matrix if r.risk_level == RiskLevel.HIGH
    )

    summary = Table(title=f"arch-lens sync — {doc.project.name}", show_header=False)
    summary.add_column("Metric", style="bold cyan")
    summary.add_column("Value")
    summary.add_row(
        "Scanned Files",
        f"{doc.project.total_files} files ({doc.project.total_lines:,} lines)",
    )
    summary.add_row(
        "Architecture Style",
        f"{doc.project.architecture_style.value} ({doc.project.architecture_source})",
    )
    summary.add_row("Inferred Domains", ", ".join(d.name for d in doc.domains) or "None")
    summary.add_row(
        "DI Virtual Edges",
        str(len(doc.dependency_graph.virtual_di_edges)),
    )
    summary.add_row("Execution Flows", str(len(doc.execution_flows)))
    summary.add_row(
        "High-Risk / Cycles",
        f"{high_risk_cnt} HIGH-risk file(s), {len(doc.dependency_graph.cycles)} cycle(s)",
    )
    summary.add_row(
        "Interactive Visual Map",
        str(report.html_map_path.relative_to(project_root)) if report.html_map_path else "—",
    )
    summary.add_row(
        "Non-Tech Overview",
        str(report.overview_md_path.relative_to(project_root)) if report.overview_md_path else "—",
    )
    summary.add_row(
        "Context Size",
        f"~{report.estimated_markdown_tokens:,} tokens across Markdown docs",
    )
    summary.add_row("Output Directory", str(report.context_dir.relative_to(project_root)))
    err_console.print(summary)


@app.command()
def export(
    root: Annotated[
        Path,
        typer.Option("--root", "-r", help="Target project root directory."),
    ] = Path(),
    output: Annotated[
        Path | None,
        typer.Option("--output", "-o", help="Custom output file path."),
    ] = None,
    html: Annotated[
        bool,
        typer.Option(
            "--html",
            help="Export standalone interactive visual HTML map instead of Markdown bundle.",
        ),
    ] = False,
) -> None:
    """Export `.ai-context/` as a single Markdown file or interactive visual HTML map."""
    project_root = root.resolve()
    try:
        cfg = load_config(project_root)
        pipeline = AnalysisPipeline(project_root, config=cfg)
        pipeline.load_or_sync(auto_refresh_stale=True)
        if html:
            out_file = export_html_map(project_root, cfg, output_path=output)
        else:
            out_file = export_llms_context(project_root, cfg, output_path=output)
    except Exception as exc:
        err_console.print(f"[bold red]Export failed:[/bold red] {exc}")
        raise typer.Exit(code=1) from exc

    display_path = (
        out_file.relative_to(project_root) if out_file.is_relative_to(project_root) else out_file
    )
    if html:
        size_kb = out_file.stat().st_size / 1024
        err_console.print(
            f"[bold green]Exported interactive HTML map:[/bold green] {display_path} "
            f"({size_kb:.1f} KB — open directly in Chrome/Edge)"
        )
    else:
        merged_text = out_file.read_text(encoding="utf-8")
        tokens = estimate_tokens(merged_text)
        err_console.print(
            f"[bold green]Exported[/bold green] {display_path} "
            f"(~{tokens:,} tokens, {len(merged_text):,} chars)"
        )


@app.command()
def serve(
    root: Annotated[
        Path,
        typer.Option("--root", "-r", help="Target project root directory."),
    ] = Path(),
) -> None:
    """Start the FastMCP server over stdio (stdout strictly reserved for JSON-RPC)."""
    from arch_lens.adapters.mcp_server import run_stdio_server

    run_stdio_server(project_root=root)
