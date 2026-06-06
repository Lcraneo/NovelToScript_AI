"""
Prompt caching management for Anthropic Claude API.

Prompt caching dramatically reduces costs for repeated system prompts.
When processing multiple scenes within the same chapter, the system prompt
(which includes schema definitions, character profiles, and setting descriptions)
is largely identical — caching means it costs ~10% of the normal input price.

Cache strategy:
- System prompts are written once per chapter and reused across scenes
- Cache breakpoints are placed at natural boundaries (before the user message)
- Ephemeral cache: cleared after each chapter to avoid stale context
"""

from __future__ import annotations

import hashlib
import logging
from dataclasses import dataclass, field
from typing import Optional

logger = logging.getLogger("noveltoscript.llm.cache")


@dataclass
class CacheEntry:
    """A cached prompt with its metadata."""

    cache_key: str
    system_prompt: str
    token_count: int
    hit_count: int = 0
    last_used_chapter: int = -1
    # Anthropic cache control: we track whether this has been registered
    # with the API so we know to include cache_control blocks
    registered_with_api: bool = False


@dataclass
class PromptCache:
    """Manages prompt caching across pipeline stages.

    Tracks which prompts are cached, their cache keys, and hit/miss statistics
    for cost reporting.
    """

    entries: dict[str, CacheEntry] = field(default_factory=dict)
    total_input_tokens: int = 0
    cached_input_tokens: int = 0
    cache_hits: int = 0
    cache_misses: int = 0

    def get_cache_key(
        self, chapter_number: int, stage_name: str, extra_context: str = ""
    ) -> str:
        """Generate a deterministic cache key.

        Args:
            chapter_number: The chapter being processed.
            stage_name: Pipeline stage name (e.g., 'character_extraction').
            extra_context: Optional extra string to include in the hash.

        Returns:
            A unique cache key string.
        """
        content = f"ch{chapter_number}:{stage_name}:{extra_context}"
        return hashlib.sha256(content.encode()).hexdigest()[:16]

    def get(self, cache_key: str) -> Optional[CacheEntry]:
        """Retrieve a cached entry if it exists."""
        entry = self.entries.get(cache_key)
        if entry:
            entry.hit_count += 1
            self.cache_hits += 1
            self.cached_input_tokens += entry.token_count
            logger.debug(f"Cache hit: {cache_key} (hit #{entry.hit_count})")
        else:
            self.cache_misses += 1
            logger.debug(f"Cache miss: {cache_key}")
        return entry

    def put(
        self,
        cache_key: str,
        system_prompt: str,
        token_count: int,
        chapter_number: int,
    ) -> CacheEntry:
        """Store a prompt in the cache."""
        entry = CacheEntry(
            cache_key=cache_key,
            system_prompt=system_prompt,
            token_count=token_count,
            last_used_chapter=chapter_number,
        )
        self.entries[cache_key] = entry
        self.total_input_tokens += token_count
        logger.debug(
            f"Cached prompt: {cache_key} ({token_count} tokens, chapter {chapter_number})"
        )
        return entry

    def invalidate_chapter(self, chapter_number: int) -> int:
        """Remove all cache entries for a specific chapter.

        Returns the number of entries removed.
        """
        to_remove = [
            k
            for k, v in self.entries.items()
            if v.last_used_chapter == chapter_number
        ]
        for key in to_remove:
            del self.entries[key]
        if to_remove:
            logger.debug(
                f"Invalidated {len(to_remove)} cache entries for chapter {chapter_number}"
            )
        return len(to_remove)

    def clear(self) -> None:
        """Clear all cached entries."""
        count = len(self.entries)
        self.entries.clear()
        self.cache_hits = 0
        self.cache_misses = 0
        self.cached_input_tokens = 0
        logger.debug(f"Cleared {count} cache entries")

    @property
    def hit_rate(self) -> float:
        """Cache hit rate as a fraction (0.0 to 1.0)."""
        total = self.cache_hits + self.cache_misses
        if total == 0:
            return 0.0
        return self.cache_hits / total

    @property
    def estimated_cost_savings(self) -> float:
        """Estimated cost savings from caching (in USD, approximate).

        Based on Anthropic's pricing where cached input tokens cost ~10%
        of regular input tokens.
        """
        # Approximate: cached tokens cost 10% of regular price
        # Regular: $3/M input tokens (Sonnet), Cached: $0.30/M
        regular_cost = self.cached_input_tokens * 3.0 / 1_000_000
        cached_cost = self.cached_input_tokens * 0.30 / 1_000_000
        return regular_cost - cached_cost

    def stats(self) -> dict:
        """Return cache statistics as a dict."""
        return {
            "entries": len(self.entries),
            "hits": self.cache_hits,
            "misses": self.cache_misses,
            "hit_rate": f"{self.hit_rate:.1%}",
            "total_input_tokens": self.total_input_tokens,
            "cached_tokens": self.cached_input_tokens,
            "estimated_savings_usd": f"${self.estimated_cost_savings:.4f}",
        }


def build_cache_control_system_prompt(
    system_prompt: str, cache_control_position: str = "auto"
) -> dict:
    """Wrap a system prompt with Anthropic cache control markers.

    This prepares the system prompt for Anthropic's prompt caching by
    adding cache_control breakpoints, while keeping the same content.

    Args:
        system_prompt: The system prompt text.
        cache_control_position: Where to place the cache breakpoint.
            "auto" — end of system prompt (standard use case).
            "manual" — caller will specify positions.

    Returns:
        A content block dict with cache_control markers.
    """
    if cache_control_position == "auto":
        return {
            "type": "text",
            "text": system_prompt,
            "cache_control": {"type": "ephemeral"},
        }

    # Manual: just the text content without cache markers
    # Caller is responsible for adding cache_control where needed
    return {
        "type": "text",
        "text": system_prompt,
    }
