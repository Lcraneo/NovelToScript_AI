"""
Token counting utilities for managing LLM context windows.

Provides accurate token counting via tiktoken when available,
with character-based fallback estimation.
"""

from __future__ import annotations

from enum import Enum
from typing import Optional


class TokenCounter:
    """Token counter with tiktoken integration for accurate counts."""

    def __init__(self, model: str = "deepseek-chat"):
        """Initialize the token counter.

        Args:
            model: Model name — used to select the right tokenizer.
        """
        self.model = model
        self._encoder: Optional[object] = None
        self._init_encoder()

    def _init_encoder(self) -> None:
        """Try to initialize tiktoken encoder."""
        try:
            import tiktoken

            # Map model families to tiktoken encodings
            encoding_name = "cl100k_base"

            model_lower = self.model.lower()
            if any(m in model_lower for m in ("gpt-4", "gpt-3.5", "claude", "deepseek")):
                encoding_name = "cl100k_base"

            self._encoder = tiktoken.get_encoding(encoding_name)
        except (ImportError, Exception):
            self._encoder = None

    def count(self, text: str) -> int:
        """Count tokens in text.

        Returns:
            Exact token count if tiktoken is available, otherwise a conservative estimate.
        """
        if self._encoder is not None:
            try:
                return len(self._encoder.encode(text))  # type: ignore[arg-type]
            except Exception:
                pass

        # Fallback: conservative character-based estimate
        # ~3.5 chars per token for English, ~1.5 for Chinese/Japanese
        return self._estimate_tokens(text)

    @staticmethod
    def _estimate_tokens(text: str) -> int:
        """Character-based token estimation with language awareness."""
        if not text:
            return 0

        total = 0
        for char in text:
            code_point = ord(char)
            if code_point < 128:
                # ASCII — ~4 chars per token
                total += 1
            elif 0x4E00 <= code_point <= 0x9FFF:
                # CJK Unified — ~1.5 chars per token (each CJK char ≈ 0.7 tokens)
                total += 2
            elif code_point > 0xFFFF:
                # Emoji and rare characters
                total += 4
            else:
                # Other Unicode
                total += 2

        return max(1, total // 4)

    def fits_in_context(self, text: str, max_tokens: int) -> bool:
        """Check if text fits within a token budget."""
        return self.count(text) <= max_tokens

    def remaining_budget(self, current_text: str, max_tokens: int) -> int:
        """How many tokens remain under the budget."""
        used = self.count(current_text)
        return max(0, max_tokens - used)


# Module-level convenience function
def count_tokens(text: str, model: str = "deepseek-chat") -> int:
    """Count tokens in a text string."""
    counter = TokenCounter(model)
    return counter.count(text)


def format_token_count(count: int) -> str:
    """Format a token count for human-readable display."""
    if count >= 1_000_000:
        return f"{count / 1_000_000:.1f}M"
    elif count >= 1_000:
        return f"{count / 1_000:.1f}K"
    return str(count)
