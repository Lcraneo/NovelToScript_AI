"""
Intelligent text chunking for LLM context windows.

Splits long text into chunks that fit within model context limits while
respecting natural boundaries (paragraphs, scene breaks) as much as possible.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class TextChunk:
    """A chunk of text with metadata about its position."""

    index: int
    text: str
    estimated_tokens: int
    start_char: int
    end_char: int


def estimate_tokens(text: str, chars_per_token: float = 3.5) -> int:
    """Estimate token count from text length.

    Uses a conservative estimate of ~3.5 characters per token for English text.
    For more accurate counting, use tiktoken when available.

    Args:
        text: The text to estimate tokens for.
        chars_per_token: Estimated characters per token (varies by language).

    Returns:
        Estimated token count.
    """
    # Try tiktoken first for accuracy
    try:
        import tiktoken

        try:
            enc = tiktoken.get_encoding("cl100k_base")
            return len(enc.encode(text))
        except Exception:
            pass
    except ImportError:
        pass

    # Fallback: character-based estimate
    return max(1, int(len(text) / chars_per_token))


def chunk_text(
    text: str,
    max_tokens: int = 180_000,
    min_chunk_tokens: int = 5_000,
    separator: str = "\n\n",
) -> list[TextChunk]:
    """Split text into chunks that fit within token limits.

    Splits on natural boundaries (paragraphs by default) and merges
    smaller units until approaching the token limit.

    Args:
        text: The text to chunk.
        max_tokens: Maximum tokens per chunk.
        min_chunk_tokens: Minimum tokens to consider a chunk meaningful.
        separator: The separator to split on (default: paragraph breaks).

    Returns:
        A list of TextChunk objects.
    """
    if not text.strip():
        return []

    total_tokens = estimate_tokens(text)
    if total_tokens <= max_tokens:
        return [
            TextChunk(
                index=0,
                text=text,
                estimated_tokens=total_tokens,
                start_char=0,
                end_char=len(text),
            )
        ]

    # Split on paragraph boundaries
    paragraphs = text.split(separator)
    chunks: list[TextChunk] = []
    current_texts: list[str] = []
    current_tokens = 0
    char_offset = 0

    for para in paragraphs:
        para_tokens = estimate_tokens(para)

        if current_tokens + para_tokens > max_tokens and current_texts:
            # Finalize current chunk
            chunk_text_combined = separator.join(current_texts)
            chunks.append(
                TextChunk(
                    index=len(chunks),
                    text=chunk_text_combined,
                    estimated_tokens=current_tokens,
                    start_char=char_offset,
                    end_char=char_offset + len(chunk_text_combined),
                )
            )
            char_offset += len(chunk_text_combined) + len(separator)
            current_texts = []
            current_tokens = 0

        current_texts.append(para)
        current_tokens += para_tokens

    # Don't forget the last chunk
    if current_texts:
        chunk_text_combined = separator.join(current_texts)
        chunks.append(
            TextChunk(
                index=len(chunks),
                text=chunk_text_combined,
                estimated_tokens=current_tokens,
                start_char=char_offset,
                end_char=char_offset + len(chunk_text_combined),
            )
        )

    return chunks


def chunk_by_scenes(
    chapter_text: str,
    max_tokens: int = 50_000,
    scene_separators: list[str] | None = None,
) -> list[TextChunk]:
    """Split a chapter into scene-level chunks.

    Tries multiple scene separator patterns to find natural breaks.

    Args:
        chapter_text: The chapter text to split into scenes.
        max_tokens: Maximum tokens per scene chunk.
        scene_separators: Patterns that indicate scene breaks.

    Returns:
        A list of TextChunk objects representing individual scenes.
    """
    if scene_separators is None:
        scene_separators = ["\n\n\n", "\n---\n", "\n***\n", "\n* * *\n"]

    # Try to find a scene separator that works
    for sep in scene_separators:
        if sep in chapter_text:
            parts = chapter_text.split(sep)
            # Filter empty parts and chunk large ones further
            scenes: list[TextChunk] = []
            for part in parts:
                part = part.strip()
                if not part:
                    continue
                et = estimate_tokens(part)
                if et > max_tokens:
                    # Further chunk on paragraph boundaries
                    sub_chunks = chunk_text(part, max_tokens=max_tokens)
                    for sc in sub_chunks:
                        sc.index = len(scenes)
                        scenes.append(sc)
                else:
                    scenes.append(
                        TextChunk(
                            index=len(scenes),
                            text=part,
                            estimated_tokens=et,
                            start_char=0,
                            end_char=len(part),
                        )
                    )
            if scenes:
                return scenes

    # No scene separators found — chunk by paragraph groups
    return chunk_text(chapter_text, max_tokens=max_tokens)
