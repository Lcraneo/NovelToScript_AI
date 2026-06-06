"""
Programmatic prompt construction and management.

Builds complete prompt messages for each pipeline stage, combining
template text with dynamic context (character profiles, setting descriptions,
scene summaries). Each prompt function returns (system_prompt, user_prompt)
tuples ready for the LLM client.

All prompts are designed for:
- Claude's tool-use structured output
- Prompt caching on the system message
- Token-efficient context packing
"""

from __future__ import annotations

from noveltoscript.schema import models
from noveltoscript.schema.templates import (
    CHARACTER_EXTRACTION_SYSTEM,
    CHARACTER_EXTRACTION_USER,
    SCENE_BREAKDOWN_SYSTEM,
    SCENE_BREAKDOWN_USER,
    SCRIPT_GENERATION_SYSTEM,
    SCRIPT_GENERATION_USER,
    SETTING_EXTRACTION_SYSTEM,
    SETTING_EXTRACTION_USER,
    build_character_context,
    build_setting_context,
)


# =============================================================================
# Prompt builders — each returns (system_prompt, user_prompt)
# =============================================================================


def character_extraction_prompt(
    chapter_number: int,
    chapter_title: str,
    chapter_text: str,
) -> tuple[str, str]:
    """Build prompt for Stage 2: Character Extraction."""
    system = CHARACTER_EXTRACTION_SYSTEM
    user = CHARACTER_EXTRACTION_USER.format(
        chapter_number=chapter_number,
        chapter_title=chapter_title or f"Chapter {chapter_number}",
        chapter_text=chapter_text,
    )
    return system, user


def setting_extraction_prompt(
    chapter_number: int,
    chapter_title: str,
    chapter_text: str,
    characters: list[models.Character],
) -> tuple[str, str]:
    """Build prompt for Stage 3: Setting Extraction."""
    char_names = ", ".join(c.name for c in characters) if characters else "Unknown"

    system = SETTING_EXTRACTION_SYSTEM
    user = SETTING_EXTRACTION_USER.format(
        chapter_number=chapter_number,
        chapter_title=chapter_title or f"Chapter {chapter_number}",
        character_names=char_names,
        chapter_text=chapter_text,
    )
    return system, user


def scene_breakdown_prompt(
    chapter_number: int,
    chapter_title: str,
    chapter_text: str,
    characters: list[models.Character],
    settings: list[models.Setting],
) -> tuple[str, str]:
    """Build prompt for Stage 4: Scene Breakdown."""
    char_context = build_character_context(characters)
    setting_context = build_setting_context(settings)

    system = SCENE_BREAKDOWN_SYSTEM
    user = SCENE_BREAKDOWN_USER.format(
        chapter_number=chapter_number,
        chapter_title=chapter_title or f"Chapter {chapter_number}",
        character_context=char_context,
        setting_context=setting_context,
        chapter_text=chapter_text,
    )
    return system, user


def script_generation_prompt(
    chapter_number: int,
    scene_number: int,
    scene_text: str,
    characters: list[models.Character],
    setting: models.Setting | None,
    scene_summary: str = "",
) -> tuple[str, str]:
    """Build prompt for Stage 5: Script Generation (THE CORE PROMPT).

    This is the most complex prompt — it packs character profiles, setting
    descriptions, and scene context into the system prompt for caching,
    while the scene text goes into the user message.

    Args:
        chapter_number: Source chapter number.
        scene_number: Scene number within the chapter.
        scene_text: Raw novel text for this scene.
        characters: Character profiles for characters in this scene.
        setting: The setting for this scene.
        scene_summary: Summary from Stage 4 scene breakdown.

    Returns:
        (system_prompt, user_prompt) tuple.
    """
    # Build character profiles for the system prompt
    char_profiles = _format_character_profiles(characters)

    # Build setting description
    if setting:
        setting_desc = (
            f"**{setting.name}** [{setting.type.value}]\n"
            f"{setting.description or 'No description available.'}\n"
            f"Time period: {setting.time_period or 'Not specified'}"
        )
    else:
        setting_desc = "Setting information not available — infer from scene text."

    system = SCRIPT_GENERATION_SYSTEM.format(
        character_profiles=char_profiles,
        setting_description=setting_desc,
        scene_summary=scene_summary or "No scene summary available.",
    )

    user = SCRIPT_GENERATION_USER.format(
        chapter_number=chapter_number,
        scene_number=scene_number,
        scene_text=scene_text,
        scene_summary=scene_summary or "No scene summary available.",
    )

    return system, user


def _format_character_profiles(characters: list[models.Character]) -> str:
    """Format character profiles for inclusion in the system prompt.

    Produces a compact but informative profile for each character,
    optimized for LLM context efficiency.
    """
    if not characters:
        return "No character profiles available."

    lines: list[str] = []
    for c in characters:
        profile = f"### {c.name} (ID: {c.id})\n"
        profile += f"Role: {c.role.value}\n"
        if c.aliases:
            profile += f"Aliases: {', '.join(c.aliases)}\n"
        if c.description:
            profile += f"Description: {c.description}\n"
        if c.arc_summary:
            profile += f"Arc: {c.arc_summary}\n"
        if c.relationships:
            rel_strs = [
                f"  - {r.type.value} relationship with {r.character_id}"
                + (f": {r.description}" if r.description else "")
                for r in c.relationships
            ]
            profile += "Relationships:\n" + "\n".join(rel_strs)
        lines.append(profile)

    return "\n\n".join(lines)
