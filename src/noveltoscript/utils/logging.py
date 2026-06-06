"""
Structured logging setup for NovelToScript AI.

Uses Python's built-in logging with Rich handler integration for
beautiful terminal output. Supports both verbose (debug) and
normal (info) modes.
"""

from __future__ import annotations

import logging
import sys
from typing import Optional


def setup_logging(verbose: bool = False, log_file: Optional[str] = None) -> logging.Logger:
    """Configure logging for the application.

    Args:
        verbose: If True, set level to DEBUG. Otherwise INFO.
        log_file: Optional path to write logs to a file.

    Returns:
        The root logger for noveltoscript.
    """
    logger = logging.getLogger("noveltoscript")
    logger.setLevel(logging.DEBUG if verbose else logging.INFO)

    # Clear existing handlers
    logger.handlers.clear()

    # Console handler
    console_handler = logging.StreamHandler(sys.stderr)
    console_handler.setLevel(logging.DEBUG if verbose else logging.INFO)
    console_format = logging.Formatter(
        fmt="%(levelname)-8s %(name)s — %(message)s" if verbose
        else "%(message)s",
    )
    console_handler.setFormatter(console_format)
    logger.addHandler(console_handler)

    # File handler (optional)
    if log_file:
        file_handler = logging.FileHandler(log_file, encoding="utf-8")
        file_handler.setLevel(logging.DEBUG)
        file_format = logging.Formatter(
            fmt="%(asctime)s [%(levelname)-8s] %(name)s:%(lineno)d — %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        file_handler.setFormatter(file_format)
        logger.addHandler(file_handler)

    return logger


def get_logger(name: str = "noveltoscript") -> logging.Logger:
    """Get a logger for a specific module."""
    return logging.getLogger(name)
