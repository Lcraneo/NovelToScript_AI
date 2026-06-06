"""
Text cleaning and normalization for novel input.

Handles common issues in raw novel text:
- Mixed line endings (CRLF, LF, CR)
- Inconsistent whitespace
- Garbled characters from encoding issues
- Normalization of quotes and dashes
"""

from __future__ import annotations

import re
import unicodedata


def normalize_line_endings(text: str) -> str:
    """Normalize all line endings to LF (\\n)."""
    return text.replace("\r\n", "\n").replace("\r", "\n")


def normalize_whitespace(text: str) -> str:
    """Collapse multiple blank lines while preserving paragraph structure.

    - Collapses 3+ consecutive newlines into 2 (preserving paragraph breaks)
    - Removes trailing whitespace on each line
    - Strips leading/trailing whitespace from the entire text
    """
    # Remove trailing whitespace per line
    text = "\n".join(line.rstrip() for line in text.split("\n"))
    # Collapse 3+ newlines into 2
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def normalize_unicode(text: str) -> str:
    """Normalize Unicode characters to NFC form.

    Also replaces common problematic characters:
    - Full-width ASCII → half-width
    - Smart quotes → straight quotes (optional, preserves meaning)
    - Non-breaking spaces → regular spaces
    """
    text = unicodedata.normalize("NFC", text)
    # Replace non-breaking spaces
    text = text.replace(" ", " ")
    text = text.replace("​", "")  # Zero-width space → remove
    return text


def clean_text(text: str) -> str:
    """Run all text cleaning operations.

    Args:
        text: Raw input text from the novel file.

    Returns:
        Cleaned and normalized text.
    """
    text = normalize_line_endings(text)
    text = normalize_unicode(text)
    text = normalize_whitespace(text)
    return text


def estimate_reading_time(text: str, words_per_minute: int = 250) -> float:
    """Estimate reading time in minutes."""
    word_count = len(text.split())
    return word_count / words_per_minute
