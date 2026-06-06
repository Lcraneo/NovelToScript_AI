"""
LLM client abstraction layer.

Provides a unified interface for calling LLMs (DeepSeek, Anthropic Claude, OpenAI)
with support for structured output, prompt caching, and automatic retries.

Architecture:
- DeepSeekClient: OpenAI SDK with DeepSeek base URL (primary, default)
- AnthropicClient: Direct Anthropic SDK calls with prompt caching support
- OpenAIAdapter: LiteLLM-based adapter for OpenAI compatibility
- LLMClient: Unified facade that routes to the appropriate backend

All clients expose async methods. A sync wrapper is provided for convenience.
"""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any, Optional, TypeVar

from pydantic import BaseModel

from noveltoscript.config.settings import LLMSettings, Settings, get_settings
from noveltoscript.llm.cache import PromptCache
from noveltoscript.llm.retry import async_retry

logger = logging.getLogger("noveltoscript.llm.client")

T = TypeVar("T", bound=BaseModel)


class LLMError(Exception):
    """Base exception for LLM client errors."""

    def __init__(self, message: str, provider: str = "", model: str = ""):
        self.provider = provider
        self.model = model
        super().__init__(f"[{provider}/{model}] {message}")


class StructuredOutputError(LLMError):
    """Raised when the LLM fails to produce valid structured output."""

    pass


class RateLimitError(LLMError):
    """Raised when the API rate limit is exceeded."""

    pass


class LLMClient:
    """Unified LLM client facade.

    Routes calls to the appropriate provider backend (Anthropic or OpenAI)
    based on configuration. Handles structured output, retries, and caching.
    """

    def __init__(self, settings: Optional[Settings] = None):
        """Initialize the LLM client.

        Args:
            settings: Application settings. Uses global settings if not provided.
        """
        self._settings = settings or get_settings()
        self.llm_config = self._settings.llm
        self.cache = PromptCache()
        self._anthropic_client: Any = None
        self._litellm_available: bool = False
        self._init_clients()

    def _init_clients(self) -> None:
        """Initialize provider-specific clients."""
        # Try to import Anthropic SDK
        try:
            import anthropic  # noqa: F401

            self._anthropic_available = True
        except ImportError:
            self._anthropic_available = False
            if self.llm_config.provider == "anthropic":
                logger.warning(
                    "Anthropic SDK not installed. Install with: pip install anthropic"
                )

        # Try to import OpenAI SDK (used for DeepSeek + OpenAI)
        try:
            from openai import AsyncOpenAI  # noqa: F401

            self._openai_sdk_available = True
        except ImportError:
            self._openai_sdk_available = False
            if self.llm_config.provider in ("deepseek", "openai"):
                logger.warning(
                    "OpenAI SDK not installed. Install with: pip install openai"
                )

        # Try to import LiteLLM (fallback)
        try:
            import litellm  # noqa: F401

            self._litellm_available = True
        except ImportError:
            self._litellm_available = False

    def _get_api_key(self) -> str:
        """Resolve API key from config or environment."""
        import os

        if self.llm_config.api_key:
            return self.llm_config.api_key

        env_map = {
            "deepseek": "DEEPSEEK_API_KEY",
            "anthropic": "ANTHROPIC_API_KEY",
            "openai": "OPENAI_API_KEY",
        }
        env_var = env_map.get(self.llm_config.provider, "")
        key = os.environ.get(env_var, "")

        if not key:
            raise LLMError(
                f"No API key found for {self.llm_config.provider}. "
                f"Set {env_var} environment variable.",
                provider=self.llm_config.provider,
                model=self.llm_config.model,
            )
        return key

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def complete_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        output_model: type[T],
        *,
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        cache_system_prompt: bool = False,
        cache_key: Optional[str] = None,
    ) -> T:
        """Send a prompt and get structured (Pydantic model) output back.

        This is the primary method for pipeline stages that need structured
        data extraction from the LLM.

        Args:
            system_prompt: The system prompt (role, format instructions).
            user_prompt: The user prompt (the actual task content).
            output_model: Pydantic model class defining the expected output shape.
            model: Override the default model.
            temperature: Override the default temperature.
            max_tokens: Override max output tokens.
            cache_system_prompt: Whether to use prompt caching for the system prompt.
            cache_key: Explicit cache key. Generated from content if not provided.

        Returns:
            An instance of output_model populated from the LLM response.

        Raises:
            StructuredOutputError: If the LLM output doesn't match the schema.
            LLMError: For other LLM-related errors.
        """
        model = model or self.llm_config.model
        temperature = temperature or self.llm_config.temperature_generation
        max_tokens = max_tokens or self.llm_config.max_tokens_per_request

        # Check cache
        if cache_system_prompt and cache_key:
            cached = self.cache.get(cache_key)
            if cached:
                logger.debug(f"Using cached system prompt: {cache_key}")

        # Route to appropriate backend
        if self.llm_config.provider == "deepseek" and self._openai_sdk_available:
            result = await self._deepseek_structured(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                output_model=output_model,
                model=model,
                temperature=temperature,
                max_tokens=max_tokens,
            )
        elif self.llm_config.provider == "anthropic" and self._anthropic_available:
            result = await self._anthropic_structured(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                output_model=output_model,
                model=model,
                temperature=temperature,
                max_tokens=max_tokens,
                use_cache=cache_system_prompt,
            )
        elif self._openai_sdk_available:
            result = await self._openai_structured(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                output_model=output_model,
                model=model,
                temperature=temperature,
                max_tokens=max_tokens,
            )
        elif self._litellm_available:
            result = await self._litellm_structured(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                output_model=output_model,
                model=model,
                temperature=temperature,
                max_tokens=max_tokens,
            )
        else:
            raise LLMError(
                f"No LLM backend available. Provider: {self.llm_config.provider}. "
                f"Install 'openai' or 'anthropic' package.",
                provider=self.llm_config.provider,
                model=model,
            )

        return result

    async def complete_text(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> str:
        """Send a prompt and get raw text output back.

        Used for simpler stages that don't need structured output (e.g.,
        quick summaries, or when the output is already well-defined text).

        Args:
            system_prompt: The system prompt.
            user_prompt: The user prompt.
            model: Override the default model.
            temperature: Override the default temperature.
            max_tokens: Override max output tokens.

        Returns:
            The LLM's text response.
        """
        model = model or self.llm_config.model
        temperature = temperature or self.llm_config.temperature_generation
        max_tokens = max_tokens or self.llm_config.max_tokens_per_request

        if self.llm_config.provider == "deepseek" and self._openai_sdk_available:
            return await self._deepseek_text(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                model=model,
                temperature=temperature,
                max_tokens=max_tokens,
            )
        elif self.llm_config.provider == "anthropic" and self._anthropic_available:
            return await self._anthropic_text(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                model=model,
                temperature=temperature,
                max_tokens=max_tokens,
            )
        elif self._openai_sdk_available:
            return await self._openai_text(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                model=model,
                temperature=temperature,
                max_tokens=max_tokens,
            )
        elif self._litellm_available:
            return await self._litellm_text(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                model=model,
                temperature=temperature,
                max_tokens=max_tokens,
            )
        else:
            raise LLMError(
                "No LLM backend available.",
                provider=self.llm_config.provider,
                model=model,
            )

    # ------------------------------------------------------------------
    # DeepSeek backend (OpenAI-compatible API)
    # ------------------------------------------------------------------

    async def _deepseek_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        output_model: type[T],
        model: str,
        temperature: float,
        max_tokens: int,
    ) -> T:
        """Call DeepSeek API (OpenAI-compatible) with tool-use for structured output."""
        return await self._openai_compatible_structured(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            output_model=output_model,
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
            base_url=self.llm_config.deepseek_base_url,
            api_key=self._get_api_key(),
            provider="deepseek",
        )

    async def _deepseek_text(
        self,
        system_prompt: str,
        user_prompt: str,
        model: str,
        temperature: float,
        max_tokens: int,
    ) -> str:
        """Call DeepSeek API for plain text completion."""
        return await self._openai_compatible_text(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
            base_url=self.llm_config.deepseek_base_url,
            api_key=self._get_api_key(),
            provider="deepseek",
        )

    # ------------------------------------------------------------------
    # OpenAI backend (native OpenAI SDK)
    # ------------------------------------------------------------------

    async def _openai_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        output_model: type[T],
        model: str,
        temperature: float,
        max_tokens: int,
    ) -> T:
        """Call OpenAI API with tool-use for structured output."""
        return await self._openai_compatible_structured(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            output_model=output_model,
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
            base_url=None,  # Use default OpenAI base URL
            api_key=self._get_api_key(),
            provider="openai",
        )

    async def _openai_text(
        self,
        system_prompt: str,
        user_prompt: str,
        model: str,
        temperature: float,
        max_tokens: int,
    ) -> str:
        """Call OpenAI API for plain text completion."""
        return await self._openai_compatible_text(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
            base_url=None,
            api_key=self._get_api_key(),
            provider="openai",
        )

    # ------------------------------------------------------------------
    # Shared OpenAI-compatible backend (DeepSeek, OpenAI, and others)
    # ------------------------------------------------------------------

    async def _openai_compatible_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        output_model: type[T],
        model: str,
        temperature: float,
        max_tokens: int,
        base_url: str | None,
        api_key: str,
        provider: str,
    ) -> T:
        """Call an OpenAI-compatible API with tool-use for structured output.

        Works with DeepSeek, OpenAI, and any other OpenAI-compatible API
        by setting the appropriate base_url.
        """
        from openai import AsyncOpenAI

        client_kwargs: dict[str, Any] = {"api_key": api_key}
        if base_url:
            client_kwargs["base_url"] = base_url
        client = AsyncOpenAI(**client_kwargs)

        tool = self._model_to_tool_openai(output_model)

        async def _call() -> T:
            response = await client.chat.completions.create(
                model=model,
                temperature=temperature,
                max_tokens=max_tokens,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                tools=[tool],
                tool_choice={"type": "function", "function": {"name": tool["function"]["name"]}},
            )

            choice = response.choices[0]
            if choice.message.tool_calls:
                tool_call = choice.message.tool_calls[0]
                tool_input = json.loads(tool_call.function.arguments)
                try:
                    return output_model.model_validate(tool_input)
                except Exception as e:
                    raise StructuredOutputError(
                        f"Failed to parse structured output: {e}\n"
                        f"Raw input: {json.dumps(tool_input, indent=2)[:500]}",
                        provider=provider,
                        model=model,
                    )

            # Fallback: try to parse the message content as JSON
            if choice.message.content:
                try:
                    data = json.loads(choice.message.content)
                    return output_model.model_validate(data)
                except (json.JSONDecodeError, Exception):
                    pass

            raise StructuredOutputError(
                f"No tool call or valid JSON found in {provider} response",
                provider=provider,
                model=model,
            )

        return await async_retry(
            _call,
            max_retries=self.llm_config.max_retries,
        )

    async def _openai_compatible_text(
        self,
        system_prompt: str,
        user_prompt: str,
        model: str,
        temperature: float,
        max_tokens: int,
        base_url: str | None,
        api_key: str,
        provider: str,
    ) -> str:
        """Call an OpenAI-compatible API for plain text completion."""
        from openai import AsyncOpenAI

        client_kwargs: dict[str, Any] = {"api_key": api_key}
        if base_url:
            client_kwargs["base_url"] = base_url
        client = AsyncOpenAI(**client_kwargs)

        async def _call() -> str:
            response = await client.chat.completions.create(
                model=model,
                temperature=temperature,
                max_tokens=max_tokens,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            )
            return response.choices[0].message.content or ""

        return await async_retry(
            _call,
            max_retries=self.llm_config.max_retries,
        )

    # ------------------------------------------------------------------
    # Anthropic backend
    # ------------------------------------------------------------------

    async def _anthropic_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        output_model: type[T],
        model: str,
        temperature: float,
        max_tokens: int,
        use_cache: bool = False,
    ) -> T:
        """Call Anthropic API with tool-use for structured output."""
        from anthropic import AsyncAnthropic

        api_key = self._get_api_key()
        client = AsyncAnthropic(api_key=api_key)

        # Build system prompt with optional cache control
        system_content: Any = system_prompt
        if use_cache:
            system_content = [
                {
                    "type": "text",
                    "text": system_prompt,
                    "cache_control": {"type": "ephemeral"},
                }
            ]

        # Build the tool definition from the Pydantic model schema
        tool = self._model_to_tool_anthropic(output_model)

        async def _call() -> T:
            response = await client.messages.create(
                model=model,
                max_tokens=max_tokens,
                temperature=temperature,
                system=system_content,
                messages=[{"role": "user", "content": user_prompt}],
                tools=[tool],
                tool_choice={"type": "tool", "name": tool["name"]},
            )

            # Extract structured output from tool call
            for content_block in response.content:
                if content_block.type == "tool_use":
                    tool_input = content_block.input
                    try:
                        return output_model.model_validate(tool_input)
                    except Exception as e:
                        raise StructuredOutputError(
                            f"Failed to parse structured output: {e}\n"
                            f"Raw input: {json.dumps(tool_input, indent=2)[:500]}",
                            provider="anthropic",
                            model=model,
                        )

            raise StructuredOutputError(
                "No tool_use block found in Anthropic response",
                provider="anthropic",
                model=model,
            )

        return await async_retry(
            _call,
            max_retries=self.llm_config.max_retries,
        )

    async def _anthropic_text(
        self,
        system_prompt: str,
        user_prompt: str,
        model: str,
        temperature: float,
        max_tokens: int,
    ) -> str:
        """Call Anthropic API for plain text completion."""
        from anthropic import AsyncAnthropic

        api_key = self._get_api_key()
        client = AsyncAnthropic(api_key=api_key)

        async def _call() -> str:
            response = await client.messages.create(
                model=model,
                max_tokens=max_tokens,
                temperature=temperature,
                system=system_prompt,
                messages=[{"role": "user", "content": user_prompt}],
            )
            # Extract text from response
            text_parts: list[str] = []
            for block in response.content:
                if block.type == "text":
                    text_parts.append(block.text)
            return "\n".join(text_parts)

        return await async_retry(
            _call,
            max_retries=self.llm_config.max_retries,
        )

    # ------------------------------------------------------------------
    # LiteLLM backend (OpenAI, etc.)
    # ------------------------------------------------------------------

    async def _litellm_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        output_model: type[T],
        model: str,
        temperature: float,
        max_tokens: int,
    ) -> T:
        """Call LLM via LiteLLM with structured output."""
        import litellm

        api_key = self._get_api_key()

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

        # Use LiteLLM's response_format for structured output (OpenAI-compatible)
        tool = self._model_to_tool_openai(output_model)

        async def _call() -> T:
            response = await litellm.acompletion(
                model=model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
                api_key=api_key,
                tools=[tool],
                tool_choice={"type": "function", "function": {"name": tool["function"]["name"]}},
            )

            # Extract tool call
            choice = response.choices[0]
            if hasattr(choice.message, "tool_calls") and choice.message.tool_calls:
                tool_call = choice.message.tool_calls[0]
                tool_input = json.loads(tool_call.function.arguments)
                try:
                    return output_model.model_validate(tool_input)
                except Exception as e:
                    raise StructuredOutputError(
                        f"Failed to parse structured output: {e}",
                        provider="openai",
                        model=model,
                    )

            raise StructuredOutputError(
                "No tool call found in response",
                provider="openai",
                model=model,
            )

        return await async_retry(
            _call,
            max_retries=self.llm_config.max_retries,
        )

    async def _litellm_text(
        self,
        system_prompt: str,
        user_prompt: str,
        model: str,
        temperature: float,
        max_tokens: int,
    ) -> str:
        """Call LLM via LiteLLM for plain text."""
        import litellm

        api_key = self._get_api_key()

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

        async def _call() -> str:
            response = await litellm.acompletion(
                model=model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
                api_key=api_key,
            )
            return response.choices[0].message.content or ""

        return await async_retry(
            _call,
            max_retries=self.llm_config.max_retries,
        )

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _model_to_tool_anthropic(model_class: type[BaseModel]) -> dict:
        """Convert a Pydantic model to an Anthropic tool definition.

        Anthropic format: {name, description, input_schema}
        """
        schema = model_class.model_json_schema()
        description = (
            model_class.__doc__ or f"Extract {model_class.__name__}"
        ).strip().split("\n")[0]

        return {
            "name": model_class.__name__,
            "description": description,
            "input_schema": {
                "type": "object",
                "properties": schema.get("properties", {}),
                "required": schema.get("required", []),
            },
        }

    @staticmethod
    def _model_to_tool_openai(model_class: type[BaseModel]) -> dict:
        """Convert a Pydantic model to an OpenAI-compatible tool definition.

        OpenAI format: {type: "function", function: {name, description, parameters}}
        Works with DeepSeek, OpenAI, and any OpenAI-compatible API.
        """
        schema = model_class.model_json_schema()
        description = (
            model_class.__doc__ or f"Extract {model_class.__name__}"
        ).strip().split("\n")[0]

        return {
            "type": "function",
            "function": {
                "name": model_class.__name__,
                "description": description,
                "parameters": {
                    "type": "object",
                    "properties": schema.get("properties", {}),
                    "required": schema.get("required", []),
                },
            },
        }

    def get_cache_stats(self) -> dict:
        """Get prompt cache statistics for cost reporting."""
        return self.cache.stats()


# ------------------------------------------------------------------
# Convenience: synchronous wrapper
# ------------------------------------------------------------------

class SyncLLMClient:
    """Synchronous wrapper around LLMClient for non-async contexts."""

    def __init__(self, settings: Optional[Settings] = None):
        self._async_client = LLMClient(settings)

    def complete_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        output_model: type[T],
        **kwargs,
    ) -> T:
        """Sync version of complete_structured."""
        return asyncio.run(
            self._async_client.complete_structured(
                system_prompt, user_prompt, output_model, **kwargs
            )
        )

    def complete_text(
        self,
        system_prompt: str,
        user_prompt: str,
        **kwargs,
    ) -> str:
        """Sync version of complete_text."""
        return asyncio.run(
            self._async_client.complete_text(
                system_prompt, user_prompt, **kwargs
            )
        )
