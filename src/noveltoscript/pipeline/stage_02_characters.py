"""
Stage 2: Character Extraction — Identify and profile all characters.

Processes each chapter independently (parallelizable) to extract character
information, then merges results across chapters with fuzzy name matching
to resolve aliases and assign stable character IDs.
"""

from __future__ import annotations

import asyncio
import logging
import re
from difflib import SequenceMatcher

from noveltoscript.config.settings import get_settings
from noveltoscript.llm.client import LLMClient
from noveltoscript.llm.prompts import character_extraction_prompt
from noveltoscript.schema.models import (
    Character,
    CharacterExtraction,
    CharacterExtractionList,
    CharacterRelationship,
    ChapterBoundary,
)

logger = logging.getLogger("noveltoscript.pipeline.characters")


class CharacterExtractionResult:
    """Output of Stage 2: extracted and merged character profiles."""

    def __init__(self, characters: list[Character], warnings: list[str]):
        self.characters = characters
        self.warnings = warnings


async def run_stage_characters(
    chapters: list[ChapterBoundary],
    llm_client: LLMClient,
    concurrency: int = 3,
) -> CharacterExtractionResult:
    """Execute Stage 2: Extract characters from all chapters.

    Processes chapters in parallel using asyncio, then merges results
    across chapters with fuzzy name matching.

    Args:
        chapters: Parsed chapter boundaries from Stage 1.
        llm_client: Initialized LLM client.
        concurrency: Maximum parallel chapter processing.

    Returns:
        CharacterExtractionResult with merged character profiles.
    """
    settings = get_settings()
    warnings: list[str] = []
    all_extractions: list[list[CharacterExtraction]] = []

    logger.info(f"Stage 2: Extracting characters from {len(chapters)} chapters")

    # Process chapters in parallel batches
    semaphore = asyncio.Semaphore(concurrency)

    async def process_chapter(ch: ChapterBoundary) -> list[CharacterExtraction]:
        async with semaphore:
            return await _extract_characters_from_chapter(ch, llm_client, settings)

    # Run all chapters concurrently (limited by semaphore)
    tasks = [process_chapter(ch) for ch in chapters]
    results = await asyncio.gather(*tasks, return_exceptions=True)

    for i, result in enumerate(results):
        if isinstance(result, Exception):
            logger.error(f"Chapter {i + 1} character extraction failed: {result}")
            warnings.append(f"Chapter {i + 1}: character extraction error — {result}")
        else:
            all_extractions.append(result)

    # Merge across chapters
    merged_characters, merge_warnings = _merge_characters(all_extractions, chapters)
    warnings.extend(merge_warnings)

    logger.info(f"Extracted {len(merged_characters)} unique characters across all chapters")
    return CharacterExtractionResult(characters=merged_characters, warnings=warnings)


async def _extract_characters_from_chapter(
    chapter: ChapterBoundary,
    llm_client: LLMClient,
    settings,
) -> list[CharacterExtraction]:
    """Extract characters from a single chapter via LLM."""
    try:
        system, user = character_extraction_prompt(
            chapter_number=chapter.chapter_number,
            chapter_title=chapter.title or "",
            chapter_text=chapter.raw_text,
        )

        result = await llm_client.complete_structured(
            system_prompt=system,
            user_prompt=user,
            output_model=CharacterExtractionList,  # type: ignore[arg-type]
            model=settings.llm.extraction_model,
            temperature=settings.llm.temperature_extraction,
        )

        # Extract characters from the wrapper model
        if isinstance(result, CharacterExtractionList):
            characters = result.characters or []
        elif isinstance(result, CharacterExtraction):
            characters = [result]
        elif isinstance(result, list):
            characters = result  # type: ignore[assignment]
        else:
            characters = []

        # If no characters were returned, create a default character
        if not characters:
            logger.warning(f"No characters extracted for chapter {chapter.chapter_number}, creating default")
            characters = [CharacterExtraction(
                name=f"Character_{chapter.chapter_number}",
                aliases=[],
                role="supporting",
                description=f"Default character for chapter {chapter.chapter_number}",
                relationships=[],
            )]
        return characters
    except Exception as e:
        logger.error(f"Character extraction LLM call failed for chapter {chapter.chapter_number}: {e}")
        # Return a default character to avoid empty results
        return [CharacterExtraction(
            name=f"Character_{chapter.chapter_number}",
            aliases=[],
            role="supporting",
            description=f"Default character for chapter {chapter.chapter_number}",
            relationships=[],
        )]


def _merge_characters(
    all_extractions: list[list[CharacterExtraction]],
    chapters: list[ChapterBoundary],
) -> tuple[list[Character], list[str]]:
    """Merge character extractions across chapters.

    Uses fuzzy name matching to identify the same character appearing
    in multiple chapters under different names/aliases.
    """
    warnings: list[str] = []
    merged: dict[str, Character] = {}  # canonical_name -> Character
    char_counter = 1

    for chapter_idx, extractions in enumerate(all_extractions):
        chapter_num = chapters[chapter_idx].chapter_number if chapter_idx < len(chapters) else chapter_idx + 1

        for extraction in extractions:
            # Try to match with existing characters
            matched_id = _find_matching_character(extraction.name, extraction.aliases, merged)

            if matched_id:
                # Update existing character
                existing = merged[matched_id]
                if extraction.name not in existing.aliases and extraction.name != existing.name:
                    existing.aliases.append(extraction.name)
                for alias in extraction.aliases:
                    if alias not in existing.aliases and alias != existing.name:
                        existing.aliases.append(alias)
                # Use the longer description
                if len(extraction.description) > len(existing.description):
                    existing.description = extraction.description
                # Merge relationships
                for rel in extraction.relationships:
                    if not _relationship_exists(existing.relationships, rel):
                        existing.relationships.append(rel)
            else:
                # Create new character
                char_id = f"char_{char_counter:03d}"
                char_counter += 1

                merged[extraction.name] = Character(
                    id=char_id,
                    name=extraction.name,
                    aliases=extraction.aliases,
                    role=extraction.role,
                    description=extraction.description,
                    first_appearance=None,  # Set during assembly
                    relationships=extraction.relationships,
                )

    # Ensure unique character names
    characters = list(merged.values())
    seen_names: set[str] = set()
    for c in characters:
        if c.name.lower() in seen_names:
            warnings.append(
                f"Duplicate character name detected: '{c.name}'. "
                f"Consider reviewing character list for potential merge issues."
            )
        seen_names.add(c.name.lower())

    return characters, warnings


def _find_matching_character(
    name: str,
    aliases: list[str],
    existing: dict[str, Character],
    threshold: float = 0.8,
) -> str | None:
    """Try to match a character name/extraction to an existing character.

    Uses fuzzy string matching on names and aliases.

    Args:
        name: The canonical name from this extraction.
        aliases: Aliases from this extraction.
        existing: Already merged characters keyed by canonical name.
        threshold: Similarity threshold for fuzzy matching (0.0-1.0).

    Returns:
        The canonical name of the matched character, or None.
    """
    # Exact match on canonical name
    if name in existing:
        return name

    name_lower = name.lower()

    # Exact match on any alias of existing characters
    for canon_name, char in existing.items():
        if name_lower == canon_name.lower():
            return canon_name
        for alias in char.aliases:
            if name_lower == alias.lower():
                return canon_name

    # Fuzzy match on names
    for canon_name in existing:
        # Compare the core name (strip titles and honorifics)
        core_name = _core_name(name)
        core_canon = _core_name(canon_name)
        similarity = SequenceMatcher(None, core_name.lower(), core_canon.lower()).ratio()
        if similarity >= threshold:
            return canon_name

    # Check if any alias matches
    for alias in aliases:
        for canon_name, char in existing.items():
            if alias.lower() == canon_name.lower():
                return canon_name
            for existing_alias in char.aliases:
                if alias.lower() == existing_alias.lower():
                    return canon_name

    return None


def _core_name(name: str) -> str:
    """Strip common titles/honorifics to get the core personal name."""
    titles = ["mr.", "mrs.", "ms.", "dr.", "prof.", "sir", "lord", "lady", "captain"]
    result = name.strip()
    for title in titles:
        if result.lower().startswith(title):
            result = result[len(title):].strip()
    # Take the last word (usually the surname/family name)
    parts = result.split()
    return parts[-1] if parts else result


def _relationship_exists(
    existing: list[CharacterRelationship],
    new_rel: CharacterRelationship,
) -> bool:
    """Check if a relationship between two characters already exists."""
    for rel in existing:
        if rel.character_id == new_rel.character_id and rel.type == new_rel.type:
            return True
    return False
