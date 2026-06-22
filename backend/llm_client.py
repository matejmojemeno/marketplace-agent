"""Async client for Ollama's HTTP API.

Provides a thin wrapper around Ollama's chat completion endpoint with
support for JSON mode (structured output).
"""

from __future__ import annotations

import logging
from typing import Any

import aiohttp

logger = logging.getLogger(__name__)

DEFAULT_MODEL = "qwen2.5:7b"
DEFAULT_BASE_URL = "http://localhost:11434"
DEFAULT_TIMEOUT_S = 120  # LLM inference can be slow on CPU


class OllamaError(Exception):
    """Raised when an Ollama API call fails."""


class OllamaClient:
    """Async client for the Ollama REST API."""

    def __init__(
        self,
        model: str = DEFAULT_MODEL,
        base_url: str = DEFAULT_BASE_URL,
        timeout: float = DEFAULT_TIMEOUT_S,
    ) -> None:
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.timeout = aiohttp.ClientTimeout(total=timeout)

    async def is_available(self) -> bool:
        """Check whether Ollama is running and the model is loaded.

        Pings ``GET /api/tags`` and verifies that ``self.model`` appears
        in the list of available models.
        """
        try:
            async with aiohttp.ClientSession(timeout=self.timeout) as session:
                async with session.get(f"{self.base_url}/api/tags") as resp:
                    if resp.status != 200:
                        return False
                    data = await resp.json()
                    model_names = [m.get("name", "") for m in data.get("models", [])]
                    # Ollama model names may include a tag (e.g. "qwen2.5:7b").
                    # Accept a match on the base name too.
                    base = self.model.split(":")[0]
                    return any(
                        self.model in name or name.startswith(base)
                        for name in model_names
                    )
        except (aiohttp.ClientError, OSError):
            return False

    async def chat(
        self,
        messages: list[dict[str, str]],
        *,
        json_mode: bool = False,
        temperature: float = 0.3,
    ) -> str:
        """Send a chat completion request to Ollama.

        Args:
            messages: List of ``{"role": ..., "content": ...}`` dicts.
            json_mode: If True, instructs Ollama to return valid JSON.
            temperature: Sampling temperature (lower = more deterministic).

        Returns:
            The assistant's response text.

        Raises:
            OllamaError: If the request fails or Ollama is unreachable.
        """
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "options": {
                "temperature": temperature,
            },
        }
        if json_mode:
            payload["format"] = "json"

        logger.debug(
            "Ollama request: model=%s json_mode=%s messages=%d",
            self.model,
            json_mode,
            len(messages),
        )

        try:
            async with aiohttp.ClientSession(timeout=self.timeout) as session:
                async with session.post(
                    f"{self.base_url}/api/chat",
                    json=payload,
                ) as resp:
                    if resp.status != 200:
                        body = await resp.text()
                        raise OllamaError(
                            f"Ollama returned HTTP {resp.status}: {body}"
                        )
                    data = await resp.json()
        except aiohttp.ClientError as exc:
            raise OllamaError(
                f"Failed to connect to Ollama at {self.base_url}. "
                f"Is Ollama running? (ollama serve): {exc}"
            ) from exc

        content = data.get("message", {}).get("content", "")
        if not content:
            raise OllamaError("Ollama returned an empty response.")

        logger.debug("Ollama response (%d chars): %s...", len(content), content[:200])
        return content
