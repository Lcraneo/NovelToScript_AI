"""
NovelToScript AI — Main entry point for programmatic use.

Provides the high-level `run_conversion()` function that orchestrates
the full pipeline. This is what the CLI calls, and what other Python
code can import for embedding in larger tools.

Usage:
    import asyncio
    from pathlib import Path
    from noveltoscript.main import run_conversion

    result = asyncio.run(run_conversion(
        input_path=Path("novel.txt"),
        output_path=Path("script.yaml"),
        title="My Screenplay",
        author="Author Name",
    ))
    print(result.script.metadata.total_scenes)
"""

from __future__ import annotations

import logging
from pathlib import Path

from noveltoscript.config.settings import Settings, get_settings
from noveltoscript.output.yaml_writer import write_processing_report, write_script_yaml
from noveltoscript.pipeline.orchestrator import PipelineOrchestrator, PipelineResult

logger = logging.getLogger("noveltoscript.main")


async def run_conversion(
    input_path: Path,
    output_path: Path,
    title: str = "Untitled",
    author: str = "Unknown",
    source: str | None = None,
    settings: Settings | None = None,
) -> PipelineResult:
    """Run the complete novel-to-script conversion pipeline.

    This is the main entry point — call this to convert a novel text file
    into a structured YAML screenplay.

    Args:
        input_path: Path to the novel text file (3+ chapters recommended).
        output_path: Where to write the output YAML file.
        title: Script title (auto-detected if empty/Untitled).
        author: Original novel author's name.
        source: Original novel title or identifier.
        settings: Application settings. Uses defaults if not provided.

    Returns:
        PipelineResult with the complete Script, processing stats, and warnings.

    Raises:
        FileNotFoundError: If input_path doesn't exist.
        ValueError: If input is invalid.
        LLMError: If LLM calls fail after retries.

    Example:
        ```python
        import asyncio
        from pathlib import Path
        from noveltoscript.main import run_conversion

        result = asyncio.run(run_conversion(
            input_path=Path("my_novel.txt"),
            output_path=Path("output/script.yaml"),
            title="My Adaptation",
            author="Original Author",
        ))

        # Access the script programmatically
        for act in result.script.acts:
            print(f"Act {act.act_number}: {act.title}")
            for scene in act.scenes:
                dialogue_count = sum(
                    1 for e in scene.content if e.type == "dialogue"  # type: ignore[union-attr]
                )
                print(f"  Scene {scene.scene_number}: {dialogue_count} lines of dialogue")
        ```
    """
    settings = settings or get_settings()

    # Validate input
    if not input_path.exists():
        raise FileNotFoundError(f"Input file not found: {input_path}")

    logger.info(f"Starting conversion: {input_path} → {output_path}")
    logger.info(f"Settings: provider={settings.llm.provider}, model={settings.llm.model}")

    # Run the pipeline
    orchestrator = PipelineOrchestrator(settings)
    result = await orchestrator.run(
        input_path=input_path,
        title=title,
        author=author,
        source=source,
    )

    # Write output
    write_script_yaml(result.script, output_path)

    # Write processing report if configured
    if settings.output.generate_processing_report:
        write_processing_report(
            output_path=output_path,
            script=result.script,
            processing_time_seconds=result.processing_time_seconds,
            cache_stats=result.cache_stats,
            warnings=result.warnings,
        )

    # Log summary
    logger.info(f"Conversion complete: {result.script.metadata.total_scenes} scenes, "
                f"{len(result.script.characters)} characters, "
                f"{result.processing_time_minutes:.1f} minutes")

    if result.warnings:
        logger.warning(f"{len(result.warnings)} warnings during processing")
        for w in result.warnings[:5]:  # Show first 5
            logger.warning(f"  - {w}")
        if len(result.warnings) > 5:
            logger.warning(f"  ... and {len(result.warnings) - 5} more")

    return result
