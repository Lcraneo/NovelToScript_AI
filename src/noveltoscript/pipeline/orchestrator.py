"""
Pipeline Orchestrator — Coordinates all 6 stages of the conversion pipeline.

The orchestrator manages:
- Sequential stage execution with data flow between stages
- Parallel processing within stages (chapters/scenes)
- Progress reporting via Rich
- Error handling and graceful degradation
- Checkpointing (future: save/resume partial pipeline runs)
"""

from __future__ import annotations

import logging
import time
from pathlib import Path

from noveltoscript.config.settings import Settings, get_settings
from noveltoscript.llm.client import LLMClient
from noveltoscript.pipeline.stage_01_parse import run_stage_parse
from noveltoscript.pipeline.stage_02_characters import run_stage_characters
from noveltoscript.pipeline.stage_03_settings import run_stage_settings
from noveltoscript.pipeline.stage_04_scenes import run_stage_scenes
from noveltoscript.pipeline.stage_05_script import run_stage_script
from noveltoscript.pipeline.stage_06_assemble import run_stage_assemble
from noveltoscript.schema.models import Script
from noveltoscript.utils.progress import PipelineProgress

logger = logging.getLogger("noveltoscript.pipeline.orchestrator")


class PipelineResult:
    """Complete pipeline execution result."""

    def __init__(
        self,
        script: Script,
        processing_time_seconds: float,
        token_usage: dict,
        cache_stats: dict,
        warnings: list[str],
    ):
        self.script = script
        self.processing_time_seconds = processing_time_seconds
        self.token_usage = token_usage
        self.cache_stats = cache_stats
        self.warnings = warnings

    @property
    def processing_time_minutes(self) -> float:
        return self.processing_time_seconds / 60.0


class PipelineOrchestrator:
    """Orchestrates the full novel-to-script conversion pipeline.

    Usage:
        orchestrator = PipelineOrchestrator(settings)
        result = await orchestrator.run(
            input_path=Path("novel.txt"),
            title="My Novel",
            author="Author Name",
        )
        # result.script is the complete Script object
    """

    def __init__(self, settings: Settings | None = None):
        """Initialize the orchestrator.

        Args:
            settings: Application settings. Uses global settings if not provided.
        """
        self.settings = settings or get_settings()
        self.llm_client = LLMClient(self.settings)
        self.progress = PipelineProgress(total_stages=6)
        self.warnings: list[str] = []

    async def run(
        self,
        input_path: Path,
        title: str = "Untitled",
        author: str = "Unknown",
        source: str | None = None,
    ) -> PipelineResult:
        """Run the complete conversion pipeline.

        Args:
            input_path: Path to the novel text file (3+ chapters).
            title: Script title (auto-detected from chapter heading if empty).
            author: Original novel author.
            source: Original novel identifier/title.

        Returns:
            PipelineResult with the complete Script and processing metadata.

        Raises:
            FileNotFoundError: If the input file doesn't exist.
            ValueError: If the input is invalid (e.g., too short).
        """
        start_time = time.time()
        processing_notes: list[str] = []

        logger.info(f"Starting pipeline for: {input_path}")
        logger.info(f"Provider: {self.settings.llm.provider}, Model: {self.settings.llm.model}")

        # =====================================================================
        # Stage 1: Parse
        # =====================================================================
        self.progress.start_stage("Parsing & Chapter Detection", total=0)
        parse_result = await run_stage_parse(input_path, self.settings)
        processing_notes.extend(parse_result.warnings)
        self.warnings.extend(parse_result.warnings)
        self.progress.log_success(
            f"Detected {parse_result.total_chapters} chapters "
            f"({parse_result.total_tokens:,} estimated tokens)"
        )
        self.progress.finish_stage()

        # =====================================================================
        # Stage 2: Character Extraction
        # =====================================================================
        self.progress.start_stage(
            "Character Extraction",
            total=parse_result.total_chapters,
        )
        char_result = await run_stage_characters(
            chapters=parse_result.chapters,
            llm_client=self.llm_client,
            concurrency=self.settings.concurrency,
        )
        processing_notes.extend(char_result.warnings)
        self.warnings.extend(char_result.warnings)
        self.progress.log_success(
            f"Extracted {len(char_result.characters)} characters"
        )
        for c in char_result.characters:
            alias_str = f" (aliases: {', '.join(c.aliases)})" if c.aliases else ""
            self.progress.log_info(f"  {c.name} [{c.role.value}]{alias_str}")
        self.progress.finish_stage()

        # =====================================================================
        # Stage 3: Setting Extraction
        # =====================================================================
        self.progress.start_stage(
            "Setting Extraction",
            total=parse_result.total_chapters,
        )
        setting_result = await run_stage_settings(
            chapters=parse_result.chapters,
            characters=char_result.characters,
            llm_client=self.llm_client,
            concurrency=self.settings.concurrency,
        )
        processing_notes.extend(setting_result.warnings)
        self.warnings.extend(setting_result.warnings)
        self.progress.log_success(
            f"Identified {len(setting_result.settings)} unique settings"
        )
        for s in setting_result.settings:
            self.progress.log_info(f"  {s.name} [{s.type.value}]")
        self.progress.finish_stage()

        # =====================================================================
        # Stage 4: Scene Breakdown
        # =====================================================================
        self.progress.start_stage(
            "Scene Breakdown",
            total=parse_result.total_chapters,
        )
        scene_breakdown_result = await run_stage_scenes(
            chapters=parse_result.chapters,
            characters=char_result.characters,
            settings=setting_result.settings,
            llm_client=self.llm_client,
            concurrency=self.settings.concurrency,
        )
        processing_notes.extend(scene_breakdown_result.warnings)
        self.warnings.extend(scene_breakdown_result.warnings)
        self.progress.log_success(
            f"Broke down into {scene_breakdown_result.total_scenes} scenes"
        )
        self.progress.finish_stage()

        # =====================================================================
        # Stage 5: Script Generation
        # =====================================================================
        total_scenes = scene_breakdown_result.total_scenes
        self.progress.start_stage("Script Generation", total=total_scenes)
        script_result = await run_stage_script(
            chapters=parse_result.chapters,
            scenes_breakdown=scene_breakdown_result.scenes_by_chapter,
            characters=char_result.characters,
            settings=setting_result.settings,
            llm_client=self.llm_client,
            concurrency=self.settings.concurrency,
        )
        processing_notes.extend(script_result.warnings)
        self.warnings.extend(script_result.warnings)
        self.progress.log_success(
            f"Generated {script_result.total_scenes} scene scripts"
        )
        if script_result.uncertainty_flags:
            self.progress.log_warning(
                f"{len(script_result.uncertainty_flags)} items flagged for review"
            )
        self.progress.finish_stage()

        # =====================================================================
        # Stage 6: Assembly & Validation
        # =====================================================================
        self.progress.start_stage("Assembly & Validation", total=0)
        assembly_result = await run_stage_assemble(
            title=title,
            author=author,
            source=source,
            chapters=parse_result.chapters,
            characters=char_result.characters,
            settings=setting_result.settings,
            scenes_by_chapter=script_result.scenes_by_chapter,
            uncertainty_flags=script_result.uncertainty_flags,
            processing_notes=processing_notes,
        )

        if assembly_result.errors:
            for err in assembly_result.errors:
                self.progress.log_error(err)
        if assembly_result.warnings:
            for w in assembly_result.warnings:
                self.progress.log_warning(w)

        self.progress.log_success(
            f"Assembled script: {assembly_result.script.metadata.total_acts} acts, "
            f"{assembly_result.script.metadata.total_scenes} scenes"
        )
        self.progress.finish_stage()

        # =====================================================================
        # Done
        # =====================================================================
        elapsed = time.time() - start_time
        cache_stats = self.llm_client.get_cache_stats()
        self.progress.done()

        logger.info(f"Pipeline complete in {elapsed:.1f}s")
        logger.info(f"Cache stats: {cache_stats}")

        return PipelineResult(
            script=assembly_result.script,
            processing_time_seconds=elapsed,
            token_usage={"estimated_cache_hits": cache_stats.get("hits", 0)},
            cache_stats=cache_stats,
            warnings=self.warnings,
        )
