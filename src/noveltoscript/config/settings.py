"""
Configuration management via Pydantic Settings.

Settings are loaded with this precedence (highest to lowest):
1. CLI arguments (applied later by typer)
2. Environment variables (NOVELTOSCRIPT_* prefix)
3. Config file (noveltoscript.yaml in cwd or ~/.config/noveltoscript/)
4. Default values defined here
"""

from __future__ import annotations

from pathlib import Path
from typing import Literal, Optional

from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class LLMSettings(BaseModel):
    """LLM provider and model configuration."""

    provider: Literal["deepseek", "anthropic", "openai"] = Field(
        default="deepseek",
        description="LLM provider: 'deepseek' (default), 'anthropic', or 'openai'",
    )
    model: str = Field(
        default="deepseek-chat",
        description="Default model for script generation",
    )
    extraction_model: str = Field(
        default="deepseek-chat",
        description="Cheaper/faster model for extraction stages (1-3)",
    )
    quality_model: str = Field(
        default="deepseek-chat",
        description="High-quality model for complex literary works",
    )
    deepseek_base_url: str = Field(
        default="https://api.deepseek.com",
        description="Base URL for DeepSeek API (OpenAI-compatible endpoint)",
    )
    api_key: Optional[str] = Field(
        default=None,
        description="API key — falls back to ANTHROPIC_API_KEY or OPENAI_API_KEY env var",
    )
    max_retries: int = Field(
        default=3,
        ge=1,
        le=10,
        description="Maximum retry attempts for failed LLM calls",
    )
    request_timeout: int = Field(
        default=120,
        ge=30,
        le=600,
        description="Timeout in seconds for each LLM API request",
    )
    temperature_extraction: float = Field(
        default=0.3,
        ge=0.0,
        le=1.0,
        description="Temperature for extraction stages — lower = more consistent",
    )
    temperature_generation: float = Field(
        default=0.5,
        ge=0.0,
        le=1.0,
        description="Temperature for script generation — some creative flexibility",
    )
    max_tokens_per_request: int = Field(
        default=32000,  # Increased to max to allow full content generation per scene
        ge=1024,
        le=32000,
        description="Maximum output tokens per LLM request",
    )


class ChunkingSettings(BaseModel):
    """Text chunking and token limit configuration."""

    max_chapter_tokens: int = Field(
        default=100_000,
        ge=5_000,
        le=200_000,
        description="Maximum tokens per chapter chunk — leaves headroom below model context limit",
    )
    max_scene_tokens: int = Field(
        default=50_000,
        ge=2_000,
        le=100_000,
        description="Maximum tokens per scene sent to the LLM",
    )
    chapter_patterns: list[str] = Field(
        default=[
            r"^(?:Chapter|CHAPTER)\s+(?:\d+|[IVXLCDM]+)\b",
            r"^第[一二三四五六七八九十百千万\d]+章",
            r"^\d+\.\s+(?=[A-Z一-鿿])",
        ],
        description="Regex patterns for detecting chapter boundaries",
    )
    scene_separators: list[str] = Field(
        default=[
            "\n\n\n",
            "\n---\n",
            "\n***\n",
            "\n* * *\n",
            "\n###\n",
        ],
        description="Text patterns that indicate scene breaks within chapters",
    )


class OutputSettings(BaseModel):
    """Output format and location configuration."""

    format: Literal["yaml"] = Field(
        default="yaml",
        description="Output format (only YAML is supported in v1.0)",
    )
    output_dir: Path = Field(
        default=Path("./output"),
        description="Directory for output files",
    )
    include_schema_doc: bool = Field(
        default=True,
        description="Whether to auto-generate SCHEMA.md alongside output",
    )
    generate_processing_report: bool = Field(
        default=True,
        description="Whether to generate a processing report with token usage and timing",
    )
    pretty_print: bool = Field(
        default=True,
        description="Whether to format YAML with comments for human readability",
    )


class Settings(BaseSettings):
    """Root settings for NovelToScript AI.

    Loaded from environment variables prefixed with NOVELTOSCRIPT__,
    with nested settings separated by __ (double underscore).

    Example:
        NOVELTOSCRIPT_LLM__MODEL=deepseek-chat
        NOVELTOSCRIPT_VERBOSE=true
    """

    model_config = SettingsConfigDict(
        env_prefix="NOVELTOSCRIPT_",
        env_nested_delimiter="__",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    llm: LLMSettings = Field(default_factory=LLMSettings)
    chunking: ChunkingSettings = Field(default_factory=ChunkingSettings)
    output: OutputSettings = Field(default_factory=OutputSettings)
    verbose: bool = Field(default=False, description="Enable verbose/debug logging")
    concurrency: int = Field(
        default=3,
        ge=1,
        le=10,
        description="Maximum number of chapters to process in parallel",
    )
    config_file: Optional[Path] = Field(
        default=None,
        description="Path to an optional YAML config file for additional settings",
    )

    @classmethod
    def from_yaml(cls, path: Path) -> "Settings":
        """Load settings from a YAML configuration file."""
        import os

        from ruamel.yaml import YAML

        yaml = YAML(typ="safe")
        with open(path, encoding="utf-8") as f:
            data = yaml.load(f) or {}

        # Flatten nested dict for pydantic-settings
        flat: dict[str, object] = {}
        for key, value in data.items():
            if isinstance(value, dict):
                for subkey, subvalue in value.items():
                    flat[f"{key}__{subkey}"] = subvalue
            else:
                flat[key] = value

        # Set these as environment variables temporarily so pydantic-settings picks them up
        for k, v in flat.items():
            env_key = f"NOVELTOSCRIPT_{k.upper()}"
            if env_key not in os.environ:
                os.environ[env_key] = str(v)

        return cls()


# Global settings instance — initialized once at startup
_settings: Optional[Settings] = None


def get_settings() -> Settings:
    """Get the global settings instance, creating it if necessary."""
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings


def reset_settings() -> None:
    """Reset the global settings instance (useful for testing)."""
    global _settings
    _settings = None
