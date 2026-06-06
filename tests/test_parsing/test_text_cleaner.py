"""Tests for text cleaning and normalization."""

from noveltoscript.parsing.text_cleaner import (
    clean_text,
    normalize_line_endings,
    normalize_unicode,
    normalize_whitespace,
)


class TestNormalizeLineEndings:
    def test_crlf_to_lf(self):
        assert normalize_line_endings("line1\r\nline2") == "line1\nline2"

    def test_cr_to_lf(self):
        assert normalize_line_endings("line1\rline2") == "line1\nline2"

    def test_mixed_endings(self):
        text = "line1\r\nline2\rline3\nline4"
        result = normalize_line_endings(text)
        assert "\r" not in result
        assert result.count("\n") == 3


class TestNormalizeWhitespace:
    def test_collapse_multiple_blank_lines(self):
        text = "para1\n\n\n\npara2"
        result = normalize_whitespace(text)
        assert result == "para1\n\npara2"

    def test_trailing_spaces_removed(self):
        text = "line1   \nline2   "
        result = normalize_whitespace(text)
        assert "   " not in result

    def test_preserve_single_blank_line(self):
        text = "para1\n\npara2"
        result = normalize_whitespace(text)
        assert result == "para1\n\npara2"


class TestNormalizeUnicode:
    def test_non_breaking_space(self):
        text = "hello world"
        result = normalize_unicode(text)
        assert " " not in result

    def test_preserve_cjk(self):
        text = "你好世界"
        result = normalize_unicode(text)
        assert "你好世界" in result


class TestCleanText:
    def test_full_clean(self):
        text = "  Line 1  \r\n\r\n\r\n\r\n  Line 2  \r\n"
        result = clean_text(text)
        assert result == "Line 1\n\nLine 2"
        assert "\r" not in result

    def test_empty_input(self):
        assert clean_text("") == ""

    def test_already_clean(self):
        text = "Clean text.\n\nMore text."
        assert clean_text(text) == text
