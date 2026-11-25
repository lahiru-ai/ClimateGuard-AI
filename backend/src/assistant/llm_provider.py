"""
ClimateGuard AI - Modular LLM Provider Abstraction & Ollama Client (Day 12)
Zero-cost local LLM integration using Ollama (default: qwen2.5:3b).
Keeps provider swappable and handles unavailability/timeouts cleanly.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
import json
import os
from typing import Dict, List, Optional
import urllib.error
import urllib.request


class LLMProviderUnavailableError(RuntimeError):
    """Raised when the local LLM service or requested model is unreachable."""


class LLMProviderTimeoutError(TimeoutError):
    """Raised when the local LLM request exceeds timeout_seconds."""


@dataclass(frozen=True)
class ProviderHealth:
    provider_name: str
    model_name: str
    available: bool
    detail: str


class LLMProvider(ABC):
    """Abstract interface for local or future LLM backends."""

    @abstractmethod
    def check_health(self) -> ProviderHealth:
        """Check whether the LLM provider and target model are available."""

    @abstractmethod
    def generate(
        self,
        system_prompt: str,
        messages: List[Dict[str, str]],
        timeout_seconds: float = 15.0,
    ) -> str:
        """Generate an assistant completion given system prompt and message history."""


class OllamaLLMProvider(LLMProvider):
    """Local Ollama REST client (default model: qwen2.5:3b)."""

    def __init__(
        self,
        base_url: Optional[str] = None,
        model_name: Optional[str] = None,
    ):
        self.base_url = (base_url or os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")).rstrip("/")
        self.model_name = (model_name or os.getenv("OLLAMA_MODEL", "qwen2.5:3b")).strip()

    def check_health(self) -> ProviderHealth:
        url = f"{self.base_url}/api/tags"
        req = urllib.request.Request(url, headers={"Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=2.5) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                models = [m.get("name", "") for m in data.get("models", [])]
                has_model = any(self.model_name in m for m in models)
                if not has_model:
                    return ProviderHealth(
                        provider_name="ollama",
                        model_name=self.model_name,
                        available=False,
                        detail=f"Ollama is running, but model '{self.model_name}' is not installed. Run: ollama pull {self.model_name}",
                    )
                return ProviderHealth(
                    provider_name="ollama",
                    model_name=self.model_name,
                    available=True,
                    detail=f"Ollama running with model '{self.model_name}'.",
                )
        except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError):
            return ProviderHealth(
                provider_name="ollama",
                model_name=self.model_name,
                available=False,
                detail="Local Ollama service is not reachable at " + self.base_url,
            )

    def generate(
        self,
        system_prompt: str,
        messages: List[Dict[str, str]],
        timeout_seconds: float = 15.0,
    ) -> str:
        payload = {
            "model": self.model_name,
            "stream": False,
            "messages": [{"role": "system", "content": system_prompt}, *messages],
            "options": {"temperature": 0.2},
        }
        req = urllib.request.Request(
            f"{self.base_url}/api/chat",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout_seconds) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                content = data.get("message", {}).get("content", "").strip()
                if not content:
                    raise LLMProviderUnavailableError("Ollama returned an empty response.")
                return content
        except TimeoutError as e:
            raise LLMProviderTimeoutError(f"Ollama request timed out after {timeout_seconds}s.") from e
        except (urllib.error.URLError, OSError, json.JSONDecodeError) as e:
            if "timed out" in str(e).lower():
                raise LLMProviderTimeoutError(f"Ollama request timed out: {e}") from e
            raise LLMProviderUnavailableError(f"Ollama unavailable: {e}") from e
