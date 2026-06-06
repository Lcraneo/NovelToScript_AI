"""
Chapter boundary detection — identifies where chapters start and end in novel text.

Supports multiple chapter heading conventions:
- English: "Chapter 1", "CHAPTER I", "Chapter One"
- Chinese: "第一章"
- Numbered: "1.", "1. Title"
- Roman numerals: "IV.", "Chapter IV"
"""

from __future__ import annotations

import re
from typing import Optional

from noveltoscript.schema.models import ChapterBoundary


# Default chapter detection patterns — can be extended via config
DEFAULT_PATTERNS: list[str] = [
    # English chapter patterns
    r"^(?:Chapter|CHAPTER)\s+\d+",
    r"^(?:Chapter|CHAPTER)\s+[IVXLCDM]+",
    # Chinese chapter patterns
    r"^第[一二三四五六七八九十百千万零\d]+章",
    r"^第[一二三四五六七八九十百千万零\d]+[节回卷]",
    # Numbered patterns (must be at line start, followed by title-like text)
    r"^\d+\.\s+[A-ZÀ-ÿ一-鿿]",  # "1. The Beginning" or "1. 开端"
    # Roman numeral chapter markers
    r"^[IVXLCDM]+\.\s+[A-ZÀ-ÿ一-鿿]",
    # Explicit chapter markers
    r"^=+\s*Chapter\s+\d+\s*=+",
    r"^[-]+\s*Chapter\s+\d+\s*[-]+",
]


def detect_chapters(
    text: str,
    custom_patterns: Optional[list[str]] = None,
) -> list[ChapterBoundary]:
    """Detect chapter boundaries in novel text.

    Splits the input text into chapters by matching chapter heading patterns.
    The text before the first chapter heading is treated as front matter (discarded).

    Args:
        text: The full novel text to split.
        custom_patterns: Additional regex patterns for chapter detection.
                         Merged with DEFAULT_PATTERNS.

    Returns:
        A list of ChapterBoundary objects, one per detected chapter.
    """
    patterns = DEFAULT_PATTERNS + (custom_patterns or [])
    lines = text.split("\n")
    chapter_starts: list[tuple[int, Optional[str]]] = []

    for i, line in enumerate(lines):
        stripped = line.strip()
        for pattern in patterns:
            if re.match(pattern, stripped):
                # Extract potential chapter title from the line
                title = stripped if len(stripped) > 3 else None
                chapter_starts.append((i, title))
                break

    if not chapter_starts:
        # No chapter boundaries detected — treat entire text as one chapter
        return [
            ChapterBoundary(
                chapter_number=1,
                title=None,
                start_line=0,
                end_line=len(lines) - 1,
                raw_text=text,
            )
        ]

    chapters: list[ChapterBoundary] = []
    for idx, (start_line, title) in enumerate(chapter_starts):
        end_line = (
            chapter_starts[idx + 1][0] - 1
            if idx + 1 < len(chapter_starts)
            else len(lines) - 1
        )
        raw_text = "\n".join(lines[start_line:end_line + 1]).strip()

        if not raw_text:
            continue

        chapters.append(
            ChapterBoundary(
                chapter_number=idx + 1,
                title=title,
                start_line=start_line,
                end_line=end_line,
                raw_text=raw_text,
            )
        )

    return chapters


def count_chapters(text: str) -> int:
    """Quick count of chapters without full parsing."""
    chapters = detect_chapters(text)
    return len(chapters)


def validate_chapter_count(text: str, min_chapters: int = 3) -> tuple[bool, str]:
    """Check if the input has at least the minimum number of chapters.

    Args:
        text: The novel text.
        min_chapters: Minimum required chapter count.

    Returns:
        (is_valid, message) tuple.
    """
    count = count_chapters(text)
    if count >= min_chapters:
        return True, f"Detected {count} chapters (minimum: {min_chapters})"
    else:
        return False, (
            f"Only {count} chapter(s) detected — minimum {min_chapters} required. "
            f"Try adding explicit chapter markers (e.g., 'Chapter 1', '第一章')."
        )
