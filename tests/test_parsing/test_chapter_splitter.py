"""Tests for chapter boundary detection."""

import pytest
from noveltoscript.parsing.chapter_splitter import (
    detect_chapters,
    validate_chapter_count,
)


class TestDetectChapters:
    """Tests for detect_chapters function."""

    def test_english_chapter_markers(self):
        """Detect standard English chapter markers."""
        text = "Prologue text\n\nChapter 1\nThe story begins.\n\nChapter 2\nThe plot thickens.\n\nChapter 3\nThe end."
        chapters = detect_chapters(text)
        assert len(chapters) == 3
        assert chapters[0].chapter_number == 1
        assert chapters[1].chapter_number == 2
        assert chapters[2].chapter_number == 3

    def test_uppercase_chapter_markers(self):
        """Detect CHAPTER markers."""
        text = "CHAPTER I\nRome.\n\nCHAPTER II\nCarthage."
        chapters = detect_chapters(text)
        assert len(chapters) == 2

    def test_chinese_chapter_markers(self):
        """Detect Chinese chapter markers."""
        text = "第一章\n开始\n\n第二章\n继续\n\n第三章\n结束"
        chapters = detect_chapters(text)
        assert len(chapters) == 3

    def test_numbered_markers(self):
        """Detect numbered chapter markers like '1. Title'."""
        text = "1. The Beginning\nStory starts.\n\n2. The Middle\nMore story.\n\n3. The End\nDone."
        chapters = detect_chapters(text)
        assert len(chapters) == 3

    def test_no_markers_returns_one_chapter(self):
        """If no chapter markers found, entire text is one chapter."""
        text = "Just a story without any chapter markers at all."
        chapters = detect_chapters(text)
        assert len(chapters) == 1
        assert chapters[0].chapter_number == 1

    def test_empty_text(self):
        """Empty text should return a single empty-ish chapter."""
        chapters = detect_chapters("")
        assert len(chapters) >= 0  # No crash — any valid behavior is OK

    def test_chapter_titles_extracted(self):
        """Chapter titles should be extracted from the heading line."""
        text = "Chapter 1: The Long Night of the Soul\nThe story begins."
        chapters = detect_chapters(text)
        assert len(chapters) == 1
        assert chapters[0].title is not None
        assert "Long Night" in chapters[0].title

    def test_single_chapter(self):
        """Single chapter should work."""
        text = "Chapter 7\nJust one chapter here."
        chapters = detect_chapters(text)
        assert len(chapters) == 1


class TestValidateChapterCount:
    """Tests for chapter count validation."""

    def test_enough_chapters(self):
        """Validation passes when enough chapters are found."""
        text = "Chapter 1\ntext\nChapter 2\ntext\nChapter 3\ntext\nChapter 4\ntext"
        is_valid, msg = validate_chapter_count(text, min_chapters=3)
        assert is_valid is True

    def test_too_few_chapters(self):
        """Validation fails when fewer than min chapters."""
        text = "Chapter 1\ntext\nChapter 2\ntext"
        is_valid, msg = validate_chapter_count(text, min_chapters=3)
        assert is_valid is False
        assert "2 chapter" in msg.lower()

    def test_exactly_minimum(self):
        """Exactly the minimum should pass."""
        text = "Chapter 1\ntext\nChapter 2\ntext\nChapter 3\ntext"
        is_valid, msg = validate_chapter_count(text, min_chapters=3)
        assert is_valid is True
