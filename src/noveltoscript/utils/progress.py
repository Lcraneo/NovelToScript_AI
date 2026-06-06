"""
Rich-based progress display for pipeline stages.

Provides visually appealing progress bars, spinners, and status panels
that make the multi-stage pipeline's progress transparent to the user.
"""

from __future__ import annotations

from contextlib import contextmanager
from typing import Optional

from rich.console import Console
from rich.live import Live
from rich.panel import Panel
from rich.progress import (
    BarColumn,
    MofNCompleteColumn,
    Progress,
    SpinnerColumn,
    TaskID,
    TextColumn,
    TimeElapsedColumn,
    TimeRemainingColumn,
)
from rich.table import Table
from rich.text import Text

console = Console()


class PipelineProgress:
    """Manages progress display across pipeline stages."""

    def __init__(self, total_stages: int = 6):
        self.total_stages = total_stages
        self.current_stage = 0
        self.stage_names: dict[int, str] = {}

        self.overall_progress = Progress(
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            MofNCompleteColumn(),
            TimeElapsedColumn(),
            console=console,
        )
        self.overall_task = self.overall_progress.add_task(
            "[bold]Overall Pipeline[/bold]",
            total=total_stages,
        )

        self.stage_progress: Optional[Progress] = None
        self.stage_task: Optional[TaskID] = None

    def start_stage(self, name: str, total: int = 0) -> None:
        """Begin a new pipeline stage with a progress bar."""
        self.current_stage += 1
        self.stage_names[self.current_stage] = name

        self.stage_progress = Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TextColumn("{task.completed}/{task.total}"),
            TimeRemainingColumn() if total > 0 else TextColumn(""),
            console=console,
        )
        self.stage_task = self.stage_progress.add_task(
            f"[cyan]Stage {self.current_stage}: {name}[/cyan]",
            total=total if total > 0 else None,
        )
        self.stage_progress.start()

    def update_stage(self, advance: int = 1, description: Optional[str] = None) -> None:
        """Advance the current stage's progress."""
        if self.stage_progress is not None and self.stage_task is not None:
            self.stage_progress.update(
                self.stage_task,
                advance=advance,
                description=description if description else None,
            )

    def finish_stage(self) -> None:
        """Mark the current stage as complete."""
        if self.stage_progress is not None:
            self.stage_progress.stop()
            self.stage_progress = None
            self.stage_task = None

        self.overall_progress.update(
            self.overall_task,
            advance=1,
            description=f"[bold green]✓[/bold green] Stage {self.current_stage}: "
            f"{self.stage_names.get(self.current_stage, '')}",
        )

    def log_info(self, message: str) -> None:
        """Log an informational message."""
        console.print(f"  [dim]ℹ[/dim] {message}")

    def log_warning(self, message: str) -> None:
        """Log a warning message."""
        console.print(f"  [yellow]⚠[/yellow] {message}")

    def log_error(self, message: str) -> None:
        """Log an error message."""
        console.print(f"  [red]✗[/red] {message}")

    def log_success(self, message: str) -> None:
        """Log a success message."""
        console.print(f"  [green]✓[/green] {message}")

    def done(self) -> None:
        """Mark the entire pipeline as complete."""
        self.overall_progress.stop()
        console.print("\n[bold green]✨ Script generation complete![/bold green]")


@contextmanager
def spinner(message: str):
    """Context manager that shows a spinner while work is in progress."""
    with console.status(f"[bold green]{message}[/bold green]", spinner="dots"):
        yield
