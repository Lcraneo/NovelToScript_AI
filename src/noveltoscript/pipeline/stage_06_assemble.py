"""
Stage 6: Assembly & Validation — Merge all pipeline outputs into the final Script.

This stage:
1. Assembles the complete Script object from all previous stage outputs
2. Populates metadata (title, author, dates, counts)
3. Resolves cross-references (character IDs in acts/scenes, setting IDs)
4. Validates structural integrity
5. Collects all uncertainty flags
6. Produces the final Script ready for YAML serialization
"""

from __future__ import annotations

import logging
from datetime import datetime

from noveltoscript.schema.models import (
    Act,
    Character,
    LocationRef,
    Scene,
    Script,
    ScriptMetadata,
    Setting,
    UncertaintyFlag,
)
from noveltoscript.schema.validators import ScriptValidator

logger = logging.getLogger("noveltoscript.pipeline.assemble")


class AssemblyResult:
    """Output of Stage 6: the complete validated Script."""

    def __init__(
        self,
        script: Script,
        errors: list[str],
        warnings: list[str],
    ):
        self.script = script
        self.errors = errors
        self.warnings = warnings

    @property
    def is_valid(self) -> bool:
        return len(self.errors) == 0


async def run_stage_assemble(
    title: str,
    author: str,
    source: str | None,
    chapters: list,
    characters: list[Character],
    settings: list[Setting],
    scenes_by_chapter: dict[int, list[Scene]],
    uncertainty_flags: list[UncertaintyFlag],
    processing_notes: list[str],
) -> AssemblyResult:
    """Execute Stage 6: Assemble and validate the final script.

    Args:
        title: Script title.
        author: Original novel author.
        source: Original novel identifier.
        chapters: Parsed chapter boundaries from Stage 1.
        characters: Character profiles from Stage 2.
        settings: Setting profiles from Stage 3.
        scenes_by_chapter: Generated scenes from Stage 5, keyed by chapter number.
        uncertainty_flags: All uncertainty flags from all stages.
        processing_notes: Processing notes/warnings from all stages.

    Returns:
        AssemblyResult with the complete Script and validation results.
    """
    logger.info("Stage 6: Assembling final script")

    # Build acts from chapters and scenes
    acts: list[Act] = []
    for ch in chapters:
        chapter_scenes = scenes_by_chapter.get(ch.chapter_number, [])

        # Determine characters present in this act
        chars_present: set[str] = set()
        settings_used: set[str] = set()

        for scene in chapter_scenes:
            if scene.setting_id:
                settings_used.add(scene.setting_id)
            for element in scene.content:
                if hasattr(element, "character_id"):
                    chars_present.add(getattr(element, "character_id"))

        act = Act(
            act_number=ch.chapter_number,
            title=ch.title or f"Act {ch.chapter_number}",
            source_chapter=ch.chapter_number,
            summary="",  # Could add chapter-level summary
            characters_present=sorted(chars_present),
            settings_used=sorted(settings_used),
            scenes=chapter_scenes,
        )
        acts.append(act)

    # Calculate totals
    total_scenes = sum(len(act.scenes) for act in acts)

    # Build metadata
    # Detect title from first chapter if not provided
    if not title or title == "Untitled":
        for ch in chapters:
            if ch.title and len(ch.title) > 3:
                title = ch.title
                break
        if not title:
            title = "Untitled Script"

    metadata = ScriptMetadata(
        title=title,
        author=author or "Unknown",
        source=source,
        total_acts=len(acts),
        total_scenes=total_scenes,
        processing_notes=processing_notes,
        generation_date=datetime.now(),
    )

    # Build the complete script
    script = Script(
        schema_version="1.0",
        metadata=metadata,
        characters=characters,
        settings=settings,
        acts=acts,
        uncertainty_flags=uncertainty_flags,
    )

    # Validate
    validator = ScriptValidator(script)
    errors, warnings = validator.validate()

    if errors:
        logger.warning(f"Script has {len(errors)} validation errors")
    if warnings:
        logger.info(f"Script has {len(warnings)} validation warnings")

    # Add validation warnings to processing notes
    for w in warnings:
        if w not in processing_notes:
            processing_notes.append(f"[VALIDATION] {w}")

    logger.info(f"Assembled script: {len(acts)} acts, {total_scenes} scenes, "
                f"{len(characters)} characters, {len(settings)} settings")

    return AssemblyResult(script=script, errors=errors, warnings=warnings)
