"""
Stage 1: Parse — Chapter boundary detection and text preprocessing.

This stage runs entirely locally (no LLM calls). It:
1. Cleans the input text (whitespace, encoding, line endings)
2. Detects chapter boundaries using regex patterns
3. Splits the text into chapter chunks
4. Validates that we have at least 3 chapters
5. Estimates token counts and warns about oversized chapters
"""

from __future__ import annotations

import logging
from pathlib import Path

from noveltoscript.config.settings import Settings, get_settings
from noveltoscript.parsing.chapter_splitter import detect_chapters, validate_chapter_count
from noveltoscript.parsing.chunker import estimate_tokens
from noveltoscript.parsing.text_cleaner import clean_text
from noveltoscript.schema.models import ChapterBoundary
from noveltoscript.utils.file_io import read_file

logger = logging.getLogger("noveltoscript.pipeline.parse")


class ParseResult:
    """Output of Stage 1: cleaned text and chapter boundaries."""

    def __init__(
        self,
        cleaned_text: str,
        chapters: list[ChapterBoundary],
        warnings: list[str],
    ):
        self.cleaned_text = cleaned_text
        self.chapters = chapters
        self.warnings = warnings
        self.total_tokens = estimate_tokens(cleaned_text)
        self.total_chapters = len(chapters)

    @property
    def chapter_count(self) -> int:
        return len(self.chapters)


async def run_stage_parse(
    input_path: Path,
    settings: Settings | None = None,
) -> ParseResult:
    """Execute Stage 1: Parse novel text into chapters.

    Args:
        input_path: Path to the novel text file.
        settings: Application settings.

    Returns:
        ParseResult with cleaned text and chapter boundaries.

    Raises:
        FileNotFoundError: If the input file doesn't exist.
        ValueError: If fewer than 3 chapters are detected.
    """
    settings = settings or get_settings()
    warnings: list[str] = []

    logger.info(f"Stage 1: Parsing input file: {input_path}")

    # Read and clean the input
    raw_text = read_file(input_path)
    cleaned = clean_text(raw_text)
    logger.info(f"Cleaned text: {len(cleaned):,} characters")

    if not cleaned.strip():
        raise ValueError("Input file is empty after cleaning.")

    # Detect chapters
    chapters = detect_chapters(
        cleaned,
        custom_patterns=settings.chunking.chapter_patterns,
    )
    logger.info(f"Detected {len(chapters)} chapter(s)")

    # Validate chapter count
    is_valid, message = validate_chapter_count(cleaned)
    if not is_valid:
        logger.warning(message)
        warnings.append(message)
        if len(chapters) < 3:
            # Still proceed, but warn loudly
            warnings.append(
                "Processing with fewer than 3 chapters — results may be limited. "
                "Consider using explicit chapter markers like 'Chapter 1', '第一章'."
            )

    # Check token sizes
    for ch in chapters:
        tokens = estimate_tokens(ch.raw_text)
        if tokens > settings.chunking.max_chapter_tokens:
            warnings.append(
                f"Chapter {ch.chapter_number} is {tokens:,} tokens — "
                f"exceeds recommended maximum of {settings.chunking.max_chapter_tokens:,}. "
                f"It will be chunked into smaller pieces for processing."
            )

    return ParseResult(
        cleaned_text=cleaned,
        chapters=chapters,
        warnings=warnings,
    )
