"""
Stage 5: Script Generation — Convert novel scenes to screenplay format.

This is the CORE STAGE of the pipeline. Each scene is sent to the LLM
with full context (character profiles, setting descriptions, scene summary)
to generate the actual screenplay content: action lines, dialogue with
attribution, transitions, and adaptation notes.

Design notes:
- System prompt is designed for Anthropic prompt caching — the character
  profiles and setting descriptions are large but shared across scenes
  within the same chapter, enabling ~90% input cost savings.
- Each scene is processed independently, enabling parallelism.
- The output is structured as ContentElement discriminated unions.
"""

from __future__ import annotations

import asyncio
import logging

from noveltoscript.config.settings import get_settings
from noveltoscript.llm.client import LLMClient
from noveltoscript.llm.prompts import script_generation_prompt
from noveltoscript.schema.models import (
    ActionElement,
    ChapterBoundary,
    SceneBreakdown,
    Scene,
    ScriptContentOutput,
    Setting,
    UncertaintyFlag,
)

logger = logging.getLogger("noveltoscript.pipeline.script")


class ScriptGenerationResult:
    """Output of Stage 5: generated scene scripts."""

    def __init__(
        self,
        scenes_by_chapter: dict[int, list[Scene]],
        uncertainty_flags: list[UncertaintyFlag],
        warnings: list[str],
    ):
        self.scenes_by_chapter = scenes_by_chapter
        self.uncertainty_flags = uncertainty_flags
        self.warnings = warnings

    @property
    def total_scenes(self) -> int:
        return sum(len(scenes) for scenes in self.scenes_by_chapter.values())


async def run_stage_script(
    chapters: list[ChapterBoundary],
    scenes_breakdown: dict[int, list[SceneBreakdown]],
    characters: list,
    settings: list[Setting],
    llm_client: LLMClient,
    concurrency: int = 3,
) -> ScriptGenerationResult:
    """Execute Stage 5: Generate screenplay content for each scene.

    Args:
        chapters: Parsed chapter boundaries from Stage 1.
        scenes_breakdown: Scene breakdowns from Stage 4, keyed by chapter number.
        characters: Character profiles from Stage 2.
        settings: Setting profiles from Stage 3.
        llm_client: Initialized LLM client.
        concurrency: Maximum parallel scene processing.

    Returns:
        ScriptGenerationResult with complete Scene objects.
    """
    app_settings = get_settings()
    warnings: list[str] = []
    all_uncertainty: list[UncertaintyFlag] = []
    scenes_by_chapter: dict[int, list[Scene]] = {}

    logger.info(f"Stage 5: Generating screenplay for scenes")

    semaphore = asyncio.Semaphore(concurrency)

    async def process_scene(
        chapter: ChapterBoundary,
        scene_bd: SceneBreakdown,
    ) -> tuple[Scene | None, list[UncertaintyFlag]]:
        async with semaphore:
            return await _generate_scene(
                chapter=chapter,
                scene_breakdown=scene_bd,
                characters=characters,
                settings=settings,
                llm_client=llm_client,
                app_settings=app_settings,
            )

    # Build all tasks
    tasks = []
    chapter_map = {ch.chapter_number: ch for ch in chapters}

    for chapter_num, breakdowns in scenes_breakdown.items():
        chapter = chapter_map.get(chapter_num)
        if chapter is None:
            warnings.append(f"Chapter {chapter_num} not found in parsed chapters")
            continue

        for scene_bd in breakdowns:
            tasks.append(process_scene(chapter, scene_bd))

    # Execute all scene generation tasks
    results = await asyncio.gather(*tasks, return_exceptions=True)

    # Organize results by chapter
    task_idx = 0
    for chapter_num, breakdowns in scenes_breakdown.items():
        chapter_scenes: list[Scene] = []
        for scene_bd in breakdowns:
            result = results[task_idx]
            task_idx += 1

            if isinstance(result, Exception):
                logger.error(
                    f"Ch{chapter_num} Scene {scene_bd.scene_number} generation failed: {result}"
                )
                warnings.append(
                    f"Ch{chapter_num} Scene {scene_bd.scene_number}: {result}"
                )
                # Create a placeholder scene with the error noted
                chapter_scenes.append(
                    Scene(
                        scene_number=scene_bd.scene_number,
                        description=f"[GENERATION FAILED] {scene_bd.summary}",
                        scene_notes=[f"Error: {result}"],
                    )
                )
            elif result is not None:
                scene_obj, scene_flags = result
                # Only append if scene_obj is not None
                if scene_obj is not None:
                    chapter_scenes.append(scene_obj)
                else:
                    logger.warning(f"Ch{chapter_num} Scene {scene_bd.scene_number} returned None, creating placeholder")
                    chapter_scenes.append(
                        Scene(
                            scene_number=scene_bd.scene_number,
                            description=f"[GENERATION FAILED] {scene_bd.summary}",
                            scene_notes=["Scene generation returned None"],
                        )
                    )
                # Collect uncertainty flags from this scene
                for flag in scene_flags:
                    # Prefix location with chapter:scene if not already set
                    if not flag.location or flag.location == "?":
                        flag.location = f"{chapter_num}:{scene_bd.scene_number}"
                    all_uncertainty.append(flag)

        if chapter_scenes:
            scenes_by_chapter[chapter_num] = chapter_scenes

    total = sum(len(s) for s in scenes_by_chapter.values())
    logger.info(f"Generated {total} scene scripts with {len(all_uncertainty)} uncertainty flags")
    return ScriptGenerationResult(
        scenes_by_chapter=scenes_by_chapter,
        uncertainty_flags=all_uncertainty,
        warnings=warnings,
    )


async def _generate_scene(
    chapter: ChapterBoundary,
    scene_breakdown: SceneBreakdown,
    characters: list,
    settings: list[Setting],
    llm_client: LLMClient,
    app_settings,
    max_retries: int = 2,
) -> tuple[Scene | None, list[UncertaintyFlag]]:
    """Generate screenplay content for a single scene.
    
    Returns:
        Tuple of (Scene or None, list of UncertaintyFlag from this scene).
    """
    # Find the setting for this scene
    scene_setting = None
    for s in settings:
        if s.name.lower() == scene_breakdown.setting_name.lower():
            scene_setting = s
            break

    # Filter characters that are likely in this scene (based on breakdown)
    scene_char_names = {
        name.lower().strip()
        for name in scene_breakdown.characters_present_names
    }
    scene_characters = [
        c for c in characters
        if c.name.lower().strip() in scene_char_names
        or any(alias.lower().strip() in scene_char_names for alias in (c.aliases or []))
    ]
    # If we couldn't match specific characters, include all of them
    if not scene_characters:
        scene_characters = list(characters)

    # Build a lookup map: character_name_variations -> character_id
    char_lookup: dict[str, str] = {}
    for c in scene_characters:
        char_lookup[c.name.lower().strip()] = c.id
        char_lookup[c.name.upper().strip()] = c.id
        for alias in (c.aliases or []):
            char_lookup[alias.lower().strip()] = c.id
            char_lookup[alias.upper().strip()] = c.id

    # Build the prompt — pass the FULL chapter text so the LLM has source material
    system, user = script_generation_prompt(
        chapter_number=chapter.chapter_number,
        scene_number=scene_breakdown.scene_number,
        scene_text=chapter.raw_text,  # FIXED: pass actual chapter text, not empty string
        characters=scene_characters,
        setting=scene_setting,
        scene_summary=scene_breakdown.summary,
    )

    # Generate script content with retry logic
    last_error = None
    for attempt in range(max_retries + 1):
        try:
            result = await llm_client.complete_structured(
                system_prompt=system,
                user_prompt=user,
                output_model=ScriptContentOutput,  # type: ignore[arg-type]
                model=app_settings.llm.model,
                temperature=app_settings.llm.temperature_generation,
                cache_system_prompt=True,
                cache_key=llm_client.cache.get_cache_key(
                    chapter.chapter_number, "script_gen",
                ),
            )
            # Success!
            break
        except Exception as e:
            last_error = e
            logger.warning(
                f"Ch{chapter.chapter_number} Scene {scene_breakdown.scene_number}: "
                f"LLM call failed (attempt {attempt + 1}/{max_retries + 1}): {e}"
            )
            if attempt < max_retries:
                await asyncio.sleep(1)  # Wait 1 second before retrying
    else:
        # All retries failed
        logger.error(
            f"Ch{chapter.chapter_number} Scene {scene_breakdown.scene_number}: "
            f"All {max_retries + 1} attempts failed: {last_error}"
        )
        return None, []

    if result is None:
        return None, []

    # Check if content is empty - this happens when LLM fails to generate content
    if not result.content or len(result.content) == 0:
        logger.warning(
            f"Ch{chapter.chapter_number} Scene {scene_breakdown.scene_number}: "
            "LLM returned empty content, creating placeholder"
        )
        result.content = [
            ActionElement(
                text=scene_breakdown.summary
            )
        ]

    # Post-process: resolve character IDs from character names
    result = _resolve_character_ids(result, char_lookup, characters)

    # Filter out unwanted NOTE elements containing character mapping info
    filtered_content = []
    for elem in result.content:
        if hasattr(elem, 'type') and elem.type == 'note':
            text = getattr(elem, 'text', '')
            # Skip NOTE elements containing character mapping info
            if ('is mapped to' in text or 'as the only character' in text or
                'is introduced as char_' in text or '唯一的角色' in text or
                '被映射为' in text):
                continue
        filtered_content.append(elem)
    result.content = filtered_content

    # Assemble the scene — preserve uncertainty flags
    scene = Scene(
        scene_number=scene_breakdown.scene_number,
        heading=result.heading,
        setting_id=scene_setting.id if scene_setting else None,
        description=result.description or scene_breakdown.summary,
        content=result.content,
        scene_notes=result.scene_notes,
    )

    return scene, list(result.uncertainty_flags) if result.uncertainty_flags else []


def _resolve_character_ids(
    output: ScriptContentOutput,
    char_lookup: dict[str, str],
    all_characters: list,
) -> ScriptContentOutput:
    """Post-process LLM output to resolve character IDs from display names.

    The LLM may use placeholder "char_000" or omit character_id. This function
    resolves display names to proper character IDs from the character list.
    """
    # Build a robust lookup from all characters
    full_lookup: dict[str, str] = {}
    for c in all_characters:
        full_lookup[c.name.upper().strip()] = c.id
        full_lookup[c.name.lower().strip()] = c.id
        # Also match by first name, last name, etc.
        name_parts = c.name.split()
        for part in name_parts:
            if len(part) > 1:
                full_lookup[part.upper().strip()] = c.id
                full_lookup[part.lower().strip()] = c.id
        for alias in (c.aliases or []):
            full_lookup[alias.upper().strip()] = c.id
            full_lookup[alias.lower().strip()] = c.id

    # Merge with scene-specific lookup (scene takes priority)
    full_lookup.update(char_lookup)

    for element in output.content:
        if hasattr(element, "character_id") and hasattr(element, "character_name"):
            # If character_id is a placeholder, resolve from name
            if getattr(element, "character_id") in (None, "char_000", ""):
                name = getattr(element, "character_name", "")
                # Try case-insensitive lookup
                resolved_id = full_lookup.get(name.upper().strip())
                if not resolved_id:
                    resolved_id = full_lookup.get(name.lower().strip())
                if resolved_id:
                    element.character_id = resolved_id
                elif all_characters:
                    # Fall back to first character if we can't resolve
                    element.character_id = all_characters[0].id

            # Ensure character_name is set
            if not getattr(element, "character_name", ""):
                # Resolve name from ID
                for c in all_characters:
                    if c.id == element.character_id:
                        element.character_name = c.name.upper()
                        break

    return output
