"""
NovelToScript AI — Command Line Interface.

Usage:
    noveltoscript convert novel.txt --output script.yaml
    noveltoscript schema-doc --output SCHEMA.md
    noveltoscript --help
"""

from __future__ import annotations

import asyncio
import logging
import sys
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.panel import Panel
from rich.text import Text

from noveltoscript import __version__
from noveltoscript.config.settings import Settings, get_settings
from noveltoscript.utils.logging import setup_logging

app = typer.Typer(
    name="noveltoscript",
    help="AI-powered novel-to-script conversion tool",
    add_completion=False,
)

console = Console()


def version_callback(value: bool) -> None:
    if value:
        console.print(f"NovelToScript AI v{__version__}")
        raise typer.Exit()


@app.callback()
def common(
    ctx: typer.Context,
    version: bool = typer.Option(
        False, "--version", "-V", callback=version_callback, help="Show version and exit"
    ),
    verbose: bool = typer.Option(
        False, "--verbose", "-v", help="Enable verbose/debug logging"
    ),
    config: Optional[Path] = typer.Option(
        None, "--config", "-c", help="Path to YAML config file", exists=True
    ),
):
    """NovelToScript AI — convert novels to structured screenplays."""
    if ctx.invoked_subcommand is None:
        return

    # Setup logging
    setup_logging(verbose=verbose)

    # Load config if provided
    if config:
        Settings.from_yaml(config)


# =============================================================================
# convert — the main command
# =============================================================================


@app.command()
def convert(
    input_file: Path = typer.Argument(
        ...,
        help="Path to the novel text file (3+ chapters)",
        exists=True,
        file_okay=True,
        dir_okay=False,
    ),
    output: Path = typer.Option(
        Path("./output/script.yaml"),
        "--output", "-o",
        help="Output YAML file path",
    ),
    title: str = typer.Option(
        "Untitled",
        "--title", "-t",
        help="Script title (auto-detected from chapter heading if not provided)",
    ),
    author: str = typer.Option(
        "Unknown",
        "--author", "-a",
        help="Original novel author",
    ),
    source: Optional[str] = typer.Option(
        None,
        "--source", "-s",
        help="Original novel title/identifier",
    ),
    provider: Optional[str] = typer.Option(
        None,
        "--provider",
        help="LLM provider: 'anthropic' (recommended) or 'openai'",
    ),
    model: Optional[str] = typer.Option(
        None,
        "--model",
        help="LLM model name (overrides config default)",
    ),
    temperature: Optional[float] = typer.Option(
        None,
        "--temperature",
        help="LLM temperature for generation stages (0.0-1.0)",
        min=0.0,
        max=1.0,
    ),
    concurrency: Optional[int] = typer.Option(
        None,
        "--concurrency",
        help="Maximum parallel chapter processing (1-10)",
        min=1,
        max=10,
    ),
    dry_run: bool = typer.Option(
        False,
        "--dry-run",
        help="Parse and analyze input only — no LLM calls",
    ),
    schema_doc: bool = typer.Option(
        False,
        "--schema-doc",
        help="Also generate SCHEMA.md alongside the output",
    ),
):
    """Convert a novel (3+ chapters) to a structured YAML screenplay.

    The input should be a plain text file with clear chapter markers
    (e.g., 'Chapter 1', 'CHAPTER I', '第一章'). The output is a
    structured YAML file that you can edit and polish.

    Requires a DeepSeek API key (set DEEPSEEK_API_KEY env var),
    or Anthropic (ANTHROPIC_API_KEY) / OpenAI (OPENAI_API_KEY).

    \b
    Examples:
      noveltoscript convert novel.txt -o script.yaml
      noveltoscript convert novel.txt -t "My Script" -a "Author Name"
      noveltoscript convert novel.txt --provider openai --model gpt-4o
    """
    from noveltoscript.main import run_conversion

    # Override settings from CLI
    settings = get_settings()
    if provider:
        settings.llm.provider = provider  # type: ignore[misc]
    if model:
        settings.llm.model = model
    if temperature is not None:
        settings.llm.temperature_generation = temperature
    if concurrency is not None:
        settings.concurrency = concurrency

    # Show startup banner
    console.print()
    console.print(Panel(
        Text.from_markup(
            f"[bold cyan]NovelToScript AI[/bold cyan] v{__version__}\n"
            f"Provider: DeepSeek | Model: {settings.llm.model}"
        ),
        border_style="cyan",
    ))
    console.print(f"Input:  [dim]{input_file}[/dim]")
    console.print(f"Output: [dim]{output}[/dim]")
    console.print()

    if dry_run:
        _do_dry_run(input_file, settings)
        return

    # Run conversion
    result = asyncio.run(
        run_conversion(
            input_path=input_file,
            output_path=output,
            title=title,
            author=author,
            source=source,
            settings=settings,
        )
    )

    # Generate schema doc if requested
    if schema_doc:
        schema_path = output.parent / "SCHEMA.md"
        from noveltoscript.output.schema_doc import generate_schema_doc
        generate_schema_doc(schema_path)
        console.print(f"\n[green]✓[/green] Schema documentation: {schema_path}")

    # Show summary
    s = result.script
    console.print()
    console.print(Panel(
        Text.from_markup(
            f"[bold]Conversion Complete[/bold]\n\n"
            f"Title: [cyan]{s.metadata.title}[/cyan]\n"
            f"Author: {s.metadata.author}\n"
            f"Acts: [green]{s.metadata.total_acts}[/green] | "
            f"Scenes: [green]{s.metadata.total_scenes}[/green]\n"
            f"Characters: [green]{len(s.characters)}[/green] | "
            f"Settings: [green]{len(s.settings)}[/green]\n"
            f"Time: {result.processing_time_minutes:.1f} min"
        ),
        border_style="green",
    ))


def _do_dry_run(input_file: Path, settings: Settings) -> None:
    """Run a dry run — parse and analyze without LLM calls."""
    import asyncio

    from noveltoscript.parsing.chapter_splitter import detect_chapters, validate_chapter_count
    from noveltoscript.parsing.chunker import estimate_tokens
    from noveltoscript.parsing.text_cleaner import clean_text
    from noveltoscript.utils.file_io import read_file

    console.print("[bold yellow]DRY RUN — No LLM calls will be made[/bold yellow]\n")

    raw = read_file(input_file)
    cleaned = clean_text(raw)
    chapters = detect_chapters(cleaned)
    is_valid, msg = validate_chapter_count(cleaned)

    console.print(f"Characters: {len(cleaned):,}")
    console.print(f"Estimated tokens: {estimate_tokens(cleaned):,}")
    console.print(f"Chapters detected: {len(chapters)}")
    console.print(f"Validation: {'[green]PASS[/green]' if is_valid else '[yellow]WARN[/yellow]'} — {msg}")

    for ch in chapters:
        tokens = estimate_tokens(ch.raw_text)
        title_str = f" — {ch.title}" if ch.title else ""
        console.print(
            f"  Chapter {ch.chapter_number}{title_str}: "
            f"{len(ch.raw_text):,} chars, ~{tokens:,} tokens"
        )
        if tokens > settings.chunking.max_chapter_tokens:
            console.print(
                f"    [yellow]⚠ Exceeds max chapter tokens ({settings.chunking.max_chapter_tokens:,})[/yellow]"
            )


# =============================================================================
# schema-doc — generate SCHEMA.md
# =============================================================================


@app.command(name="schema-doc")
def schema_doc_command(
    output: Path = typer.Option(
        Path("./SCHEMA.md"),
        "--output", "-o",
        help="Output path for SCHEMA.md",
    ),
):
    """Generate the YAML Schema documentation (SCHEMA.md).

    Walks the Pydantic model tree to produce a comprehensive reference
    document explaining every field, its type, and the design rationale.
    """
    from noveltoscript.output.schema_doc import generate_schema_doc

    console.print("[bold]Generating SCHEMA.md...[/bold]")
    path = generate_schema_doc(output)
    console.print(f"[green]✓[/green] Written to: {path}")


# =============================================================================
# info — show configuration and environment info
# =============================================================================


@app.command()
def info():
    """Show configuration and environment information."""
    settings = get_settings()

    console.print(Panel("[bold]NovelToScript AI — Configuration[/bold]", border_style="blue"))
    console.print(f"Version: {__version__}")
    console.print()

    console.print("[bold]LLM Configuration:[/bold]")
    console.print(f"  Provider:    {settings.llm.provider}")
    console.print(f"  Model:       {settings.llm.model}")
    console.print(f"  Extraction:  {settings.llm.extraction_model}")
    console.print(f"  Quality:     {settings.llm.quality_model}")
    console.print(f"  Max retries: {settings.llm.max_retries}")
    console.print(f"  Timeout:     {settings.llm.request_timeout}s")
    console.print()

    console.print("[bold]Chunking:[/bold]")
    console.print(f"  Max chapter tokens: {settings.chunking.max_chapter_tokens:,}")
    console.print(f"  Max scene tokens:   {settings.chunking.max_scene_tokens:,}")
    console.print()

    console.print("[bold]Output:[/bold]")
    console.print(f"  Format:      {settings.output.format}")
    console.print(f"  Output dir:  {settings.output.output_dir}")
    console.print(f"  Concurrency: {settings.concurrency}")

    # Check API keys
    import os
    console.print()
    console.print("[bold]API Keys:[/bold]")
    has_deepseek = bool(os.environ.get("DEEPSEEK_API_KEY"))
    has_anthropic = bool(os.environ.get("ANTHROPIC_API_KEY"))
    has_openai = bool(os.environ.get("OPENAI_API_KEY"))
    console.print(f"  DEEPSEEK_API_KEY:  {'[green]Set[/green]' if has_deepseek else '[red]Not set[/red]'}")
    console.print(f"  ANTHROPIC_API_KEY: {'[green]Set[/green]' if has_anthropic else '[red]Not set[/red]'}")
    console.print(f"  OPENAI_API_KEY:    {'[green]Set[/green]' if has_openai else '[red]Not set[/red]'}")


# =============================================================================
# web — launch the web frontend
# =============================================================================


@app.command()
def web(
    host: str = typer.Option(
        "0.0.0.0",
        "--host",
        help="Host to bind the web server to",
    ),
    port: int = typer.Option(
        8000,
        "--port", "-p",
        help="Port to listen on",
    ),
    open_browser: bool = typer.Option(
        True,
        "--open/--no-open",
        help="Automatically open browser on startup",
    ),
    reload: bool = typer.Option(
        False,
        "--reload",
        help="Enable auto-reload for development",
    ),
):
    """Launch the web frontend for browser-based conversion.

    Starts a FastAPI server that serves the NovelToScript AI web UI.
    Open http://localhost:8000 in your browser to use the tool.

    Features:
    - Paste text directly or upload .txt files
    - Real-time progress tracking
    - Download generated YAML scripts

    \b
    Examples:
      noveltoscript web
      noveltoscript web --port 3000 --no-open
      noveltoscript web --reload  (for development)
    """
    import webbrowser
    from threading import Timer

    console.print()
    console.print(Panel(
        Text.from_markup(
            f"[bold cyan]NovelToScript AI[/bold cyan] v{__version__}\n"
            f"Web Frontend starting..."
        ),
        border_style="cyan",
    ))

    if open_browser:
        url = f"http://localhost:{port}"
        # Delay browser open slightly so the server is ready
        Timer(1.0, lambda: webbrowser.open(url)).start()
        console.print(f"\n  [bold cyan]URL[/bold cyan]: [link={url}]{url}[/link]")
    else:
        console.print(f"\n  [bold cyan]URL[/bold cyan]: [bold]http://localhost:{port}[/bold]")

    console.print(f"  [bold cyan]Note[/bold cyan]: Press [bold]Ctrl+C[/bold] to stop\n")

    from noveltoscript.web.server import run_server

    try:
        run_server(host=host, port=port, reload=reload)
    except KeyboardInterrupt:
        console.print("\n[dim]Server stopped.[/dim]")


# =============================================================================
# Entry point
# =============================================================================


def main():
    """Entry point for the CLI."""
    app()


if __name__ == "__main__":
    main()
