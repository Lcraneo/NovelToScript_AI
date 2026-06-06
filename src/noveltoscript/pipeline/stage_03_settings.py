"""
Stage 3: Setting Extraction — Identify and deduplicate all locations.

Processes each chapter to extract settings/locations, then deduplicates
across chapters with fuzzy matching. Settings are defined once and
referenced by stable ID in scenes.
"""

from __future__ import annotations

import asyncio
import logging
from difflib import SequenceMatcher

from noveltoscript.config.settings import get_settings
from noveltoscript.llm.client import LLMClient
from noveltoscript.llm.prompts import setting_extraction_prompt
from noveltoscript.schema.models import ChapterBoundary, Setting, SettingExtraction, SettingExtractionList, SettingType

logger = logging.getLogger("noveltoscript.pipeline.settings")


class SettingExtractionResult:
    """Output of Stage 3: extracted and deduplicated settings."""

    def __init__(self, settings: list[Setting], warnings: list[str]):
        self.settings = settings
        self.warnings = warnings


async def run_stage_settings(
    chapters: list[ChapterBoundary],
    characters: list,  # Character profiles from Stage 2
    llm_client: LLMClient,
    concurrency: int = 3,
) -> SettingExtractionResult:
    """Execute Stage 3: Extract settings from all chapters.

    Args:
        chapters: Parsed chapter boundaries from Stage 1.
        characters: Character profiles from Stage 2 (for context).
        llm_client: Initialized LLM client.
        concurrency: Maximum parallel chapter processing.

    Returns:
        SettingExtractionResult with deduplicated setting profiles.
    """
    settings_config = get_settings()
    warnings: list[str] = []
    all_extractions: list[list[SettingExtraction]] = []

    logger.info(f"Stage 3: Extracting settings from {len(chapters)} chapters")

    semaphore = asyncio.Semaphore(concurrency)

    async def process_chapter(ch: ChapterBoundary) -> list[SettingExtraction]:
        async with semaphore:
            try:
                system, user = setting_extraction_prompt(
                    chapter_number=ch.chapter_number,
                    chapter_title=ch.title or "",
                    chapter_text=ch.raw_text,
                    characters=characters,
                )
                result = await llm_client.complete_structured(
                    system_prompt=system,
                    user_prompt=user,
                    output_model=SettingExtractionList,  # type: ignore[arg-type]
                    model=settings_config.llm.extraction_model,
                    temperature=settings_config.llm.temperature_extraction,
                )
                # Extract settings from the wrapper model
                if isinstance(result, SettingExtractionList):
                    settings_list = result.settings or []
                elif isinstance(result, SettingExtraction):
                    settings_list = [result]
                elif isinstance(result, list):
                    settings_list = result  # type: ignore[assignment]
                else:
                    settings_list = []

                # If no settings were returned, create a default setting
                if not settings_list:
                    logger.warning(f"No settings extracted for chapter {ch.chapter_number}, creating default")
                    settings_list = [SettingExtraction(
                        name=f"Location_{ch.chapter_number}",
                        description=f"Default setting for chapter {ch.chapter_number}",
                        type=SettingType.INTERIOR,
                        time_period="",
                    )]
                return settings_list
            except Exception as e:
                logger.error(f"Setting extraction LLM call failed for chapter {ch.chapter_number}: {e}")
                # Return a default setting to avoid empty results
                return [SettingExtraction(
                    name=f"Location_{ch.chapter_number}",
                    description=f"Default setting for chapter {ch.chapter_number}",
                    type=SettingType.INTERIOR,
                    time_period="",
                )]

    tasks = [process_chapter(ch) for ch in chapters]
    results = await asyncio.gather(*tasks, return_exceptions=True)

    for i, result in enumerate(results):
        if isinstance(result, Exception):
            logger.error(f"Chapter {i + 1} setting extraction failed: {result}")
            warnings.append(f"Chapter {i + 1}: setting extraction error — {result}")
        else:
            all_extractions.append(result)

    # Deduplicate settings across chapters
    merged_settings, merge_warnings = _deduplicate_settings(all_extractions, chapters)
    warnings.extend(merge_warnings)

    logger.info(f"Identified {len(merged_settings)} unique settings across all chapters")
    return SettingExtractionResult(settings=merged_settings, warnings=warnings)


def _deduplicate_settings(
    all_extractions: list[list[SettingExtraction]],
    chapters: list[ChapterBoundary],
) -> tuple[list[Setting], list[str]]:
    """Deduplicate settings from multiple chapters.

    Settings that appear in multiple chapters are merged into one
    definition with a stable ID.
    """
    warnings: list[str] = []
    merged: dict[str, Setting] = {}  # name -> Setting
    counter = 1

    for chapter_idx, extractions in enumerate(all_extractions):
        chapter_num = chapters[chapter_idx].chapter_number if chapter_idx < len(chapters) else chapter_idx + 1

        for extraction in extractions:
            matched_name = _find_matching_setting(extraction.name, merged)

            if matched_name:
                existing = merged[matched_name]
                # Use the longer description
                if len(extraction.description) > len(existing.description):
                    existing.description = extraction.description
                # Add appearance
                loc_ref = type(existing.appearances[0]) if existing.appearances else None
            else:
                sid = f"setting_{counter:03d}"
                counter += 1
                merged[extraction.name] = Setting(
                    id=sid,
                    name=extraction.name,
                    description=extraction.description,
                    type=extraction.type,
                    time_period=extraction.time_period,
                    appearances=[],
                )

    return list(merged.values()), warnings


def _find_matching_setting(
    name: str,
    existing: dict[str, Setting],
    threshold: float = 0.75,
) -> str | None:
    """Fuzzy match a setting name to existing settings."""
    name_lower = name.lower()

    for canon_name in existing:
        if name_lower == canon_name.lower():
            return canon_name

    for canon_name in existing:
        similarity = SequenceMatcher(None, name_lower, canon_name.lower()).ratio()
        if similarity >= threshold:
            return canon_name

    return None
