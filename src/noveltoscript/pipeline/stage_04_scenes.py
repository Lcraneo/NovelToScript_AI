"""
Stage 4: Scene Breakdown — Identify scene boundaries within each chapter.

Uses the LLM to split chapters into individual scenes, each with a
proposed slug line, setting assignment, and character presence list.
This stage produces the structural skeleton that Stage 5 fills in.
"""

from __future__ import annotations

import asyncio
import logging

from noveltoscript.config.settings import get_settings
from noveltoscript.llm.client import LLMClient
from noveltoscript.llm.prompts import scene_breakdown_prompt
from noveltoscript.schema.models import (
    ChapterBoundary,
    SceneBreakdown,
    SceneBreakdownList,
    Setting,
)

logger = logging.getLogger("noveltoscript.pipeline.scenes")


class SceneBreakdownResult:
    """Output of Stage 4: scenes broken down per chapter."""

    def __init__(
        self,
        scenes_by_chapter: dict[int, list[SceneBreakdown]],
        warnings: list[str],
    ):
        # Key: chapter_number, Value: list of scene breakdowns in order
        self.scenes_by_chapter = scenes_by_chapter
        self.warnings = warnings

    @property
    def total_scenes(self) -> int:
        return sum(len(scenes) for scenes in self.scenes_by_chapter.values())


async def run_stage_scenes(
    chapters: list[ChapterBoundary],
    characters: list,
    settings: list[Setting],
    llm_client: LLMClient,
    concurrency: int = 3,
) -> SceneBreakdownResult:
    """Execute Stage 4: Break each chapter into scenes.

    Args:
        chapters: Parsed chapter boundaries from Stage 1.
        characters: Character profiles from Stage 2.
        settings: Setting profiles from Stage 3.
        llm_client: Initialized LLM client.
        concurrency: Maximum parallel chapter processing.

    Returns:
        SceneBreakdownResult with scene boundaries per chapter.
    """
    app_settings = get_settings()
    warnings: list[str] = []
    scenes_by_chapter: dict[int, list[SceneBreakdown]] = {}

    logger.info(f"Stage 4: Breaking {len(chapters)} chapters into scenes")

    semaphore = asyncio.Semaphore(concurrency)

    async def process_chapter(ch: ChapterBoundary) -> tuple[int, list[SceneBreakdown]]:
        async with semaphore:
            try:
                system, user = scene_breakdown_prompt(
                    chapter_number=ch.chapter_number,
                    chapter_title=ch.title or "",
                    chapter_text=ch.raw_text,
                    characters=characters,
                    settings=settings,
                )
                result = await llm_client.complete_structured(
                    system_prompt=system,
                    user_prompt=user,
                    output_model=SceneBreakdownList,  # type: ignore[arg-type]
                    model=app_settings.llm.extraction_model,
                    temperature=app_settings.llm.temperature_extraction,
                )
                if isinstance(result, SceneBreakdownList):
                    scenes = result.scenes or []
                elif isinstance(result, SceneBreakdown):
                    scenes = [result]
                elif isinstance(result, list):
                    scenes = result  # type: ignore[assignment]
                else:
                    scenes = []
                
                # If no scenes were returned, create a default scene from the chapter
                if not scenes:
                    logger.warning(f"No scenes extracted for chapter {ch.chapter_number}, creating default scene")
                    scenes = [SceneBreakdown(
                        scene_number=1,
                        heading_text="INT. UNKNOWN - DAY",
                        setting_name=settings[0].name if settings else "Unknown",
                        characters_present_names=[c.name for c in characters[:5]] if characters else [],
                        summary=f"Scene from chapter {ch.chapter_number}: {ch.title or 'Untitled'}",
                    )]
                return ch.chapter_number, scenes
            except Exception as e:
                logger.error(f"LLM call failed for chapter {ch.chapter_number}: {e}")
                # Create a default scene on error
                default_scene = SceneBreakdown(
                    scene_number=1,
                    heading_text="INT. UNKNOWN - DAY",
                    setting_name=settings[0].name if settings else "Unknown",
                    characters_present_names=[c.name for c in characters[:5]] if characters else [],
                    summary=f"Scene from chapter {ch.chapter_number}: {ch.title or 'Untitled'}",
                )
                return ch.chapter_number, [default_scene]

    tasks = [process_chapter(ch) for ch in chapters]
    results = await asyncio.gather(*tasks, return_exceptions=True)

    for result in results:
        if isinstance(result, Exception):
            logger.error(f"Scene breakdown failed: {result}")
            warnings.append(f"Scene breakdown error: {result}")
        else:
            chapter_num, scenes = result
            # Renumber scenes sequentially
            renumbered = []
            for i, scene in enumerate(scenes, start=1):
                scene.scene_number = i
                renumbered.append(scene)
            scenes_by_chapter[chapter_num] = renumbered

    total = sum(len(s) for s in scenes_by_chapter.values())
    logger.info(f"Identified {total} scenes across {len(scenes_by_chapter)} chapters")
    return SceneBreakdownResult(scenes_by_chapter=scenes_by_chapter, warnings=warnings)
