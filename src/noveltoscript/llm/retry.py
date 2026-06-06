"""
Retry logic with exponential backoff and jitter for LLM API calls.

Handles transient failures (rate limits, server errors, timeouts)
with configurable retry counts and backoff strategy.
"""

from __future__ import annotations

import asyncio
import logging
import random
import time
from typing import Callable, TypeVar

logger = logging.getLogger("noveltoscript.llm.retry")

T = TypeVar("T")

# Exception types that should trigger a retry
RETRYABLE_EXCEPTIONS = (
    "RateLimitError",
    "APITimeoutError",
    "APIConnectionError",
    "InternalServerError",
    "ServiceUnavailableError",
)


def is_retryable(exception: Exception) -> bool:
    """Determine if an exception is retryable."""
    exc_name = type(exception).__name__
    exc_module = type(exception).__module__

    # Check by class name (works across SDK versions)
    for retryable in RETRYABLE_EXCEPTIONS:
        if retryable in exc_name:
            return True

    # HTTP status code checks
    status_code = getattr(exception, "status_code", None)
    if status_code is not None:
        if status_code in (429, 500, 502, 503, 504):
            return True

    return False


def backoff_delay(attempt: int, base_delay: float = 1.0, max_delay: float = 60.0) -> float:
    """Calculate exponential backoff delay with jitter.

    Args:
        attempt: Current retry attempt number (0-indexed).
        base_delay: Initial delay in seconds.
        max_delay: Maximum delay cap in seconds.

    Returns:
        Delay in seconds before the next retry.
    """
    # Exponential: base * 2^attempt
    delay = base_delay * (2 ** attempt)
    # Add jitter: +/- 25%
    jitter = delay * 0.25 * (2 * random.random() - 1)
    delay += jitter
    # Cap at max
    return min(delay, max_delay)


async def async_retry(
    func: Callable[..., T],
    *args,
    max_retries: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 60.0,
    **kwargs,
) -> T:
    """Execute an async function with retry logic.

    Args:
        func: The async function to call.
        *args: Positional arguments for the function.
        max_retries: Maximum number of retry attempts.
        base_delay: Initial backoff delay in seconds.
        max_delay: Maximum backoff delay cap.
        **kwargs: Keyword arguments for the function.

    Returns:
        The function's return value.

    Raises:
        The last exception if all retries are exhausted.
    """
    last_exception: Exception | None = None

    for attempt in range(max_retries + 1):
        try:
            return await func(*args, **kwargs)
        except Exception as e:
            last_exception = e

            if attempt == max_retries:
                logger.error(
                    f"All {max_retries + 1} attempts failed. Last error: {e}"
                )
                raise

            if not is_retryable(e):
                logger.error(f"Non-retryable error: {e}")
                raise

            delay = backoff_delay(attempt, base_delay, max_delay)
            logger.warning(
                f"Attempt {attempt + 1}/{max_retries + 1} failed with "
                f"{type(e).__name__}: {e}. Retrying in {delay:.1f}s..."
            )
            await asyncio.sleep(delay)

    # Should not reach here, but satisfy type checker
    assert last_exception is not None
    raise last_exception


def sync_retry(
    func: Callable[..., T],
    *args,
    max_retries: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 60.0,
    **kwargs,
) -> T:
    """Execute a synchronous function with retry logic.

    Args:
        func: The sync function to call.
        *args: Positional arguments for the function.
        max_retries: Maximum number of retry attempts.
        base_delay: Initial backoff delay in seconds.
        max_delay: Maximum backoff delay cap.
        **kwargs: Keyword arguments for the function.

    Returns:
        The function's return value.

    Raises:
        The last exception if all retries are exhausted.
    """
    last_exception: Exception | None = None

    for attempt in range(max_retries + 1):
        try:
            return func(*args, **kwargs)
        except Exception as e:
            last_exception = e

            if attempt == max_retries:
                raise

            if not is_retryable(e):
                raise

            delay = backoff_delay(attempt, base_delay, max_delay)
            logger.warning(
                f"Attempt {attempt + 1}/{max_retries + 1} failed. "
                f"Retrying in {delay:.1f}s..."
            )
            time.sleep(delay)

    assert last_exception is not None
    raise last_exception
