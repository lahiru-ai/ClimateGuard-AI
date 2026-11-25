"""
ClimateGuard AI - Modular LLM Provider Abstraction & Ollama Client (Day 12)
Zero-cost local LLM integration using Ollama (configurable via OLLAMA_MODEL, default: qwen3.5:9b).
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


@dataclass(frozen=True)
class LLMGenerationResult:
    """Structured LLM completion including truncation metadata."""
    content: str
    truncated: bool = False
    done_reason: str = "stop"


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
        timeout_seconds: Optional[float] = None,
    ) -> str:
        """Generate an assistant completion given system prompt and message history."""

    def generate_with_meta(
        self,
        system_prompt: str,
        messages: List[Dict[str, str]],
        timeout_seconds: Optional[float] = None,
    ) -> LLMGenerationResult:
        """Generate completion plus truncation metadata (backward-compatible default)."""
        return LLMGenerationResult(
            content=self.generate(system_prompt=system_prompt, messages=messages, timeout_seconds=timeout_seconds),
            truncated=False,
            done_reason="stop",
        )


class OllamaLLMProvider(LLMProvider):
    """Local Ollama REST client (configurable via OLLAMA_MODEL, default: qwen3.5:9b)."""

    def __init__(
        self,
        base_url: Optional[str] = None,
        model_name: Optional[str] = None,
        default_timeout_seconds: Optional[float] = None,
    ):
        self.base_url = (base_url or os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")).rstrip("/")
        self.model_name = (model_name or os.getenv("OLLAMA_MODEL", "qwen3.5:9b")).strip()
        if default_timeout_seconds is not None:
            self.default_timeout_seconds = float(default_timeout_seconds)
        else:
            raw_timeout = os.getenv("OLLAMA_TIMEOUT_SECONDS", "180.0").strip()
            try:
                self.default_timeout_seconds = max(1.0, float(raw_timeout))
            except ValueError:
                self.default_timeout_seconds = 180.0

        raw_num_predict = os.getenv("OLLAMA_NUM_PREDICT", "480").strip()
        try:
            self.num_predict = max(64, int(raw_num_predict))
        except ValueError:
            self.num_predict = 480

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
        timeout_seconds: Optional[float] = None,
    ) -> str:
        return self.generate_with_meta(
            system_prompt=system_prompt,
            messages=messages,
            timeout_seconds=timeout_seconds,
        ).content

    def generate_with_meta(
        self,
        system_prompt: str,
        messages: List[Dict[str, str]],
        timeout_seconds: Optional[float] = None,
    ) -> LLMGenerationResult:
        effective_timeout = (
            float(timeout_seconds) if timeout_seconds is not None else self.default_timeout_seconds
        )
        payload = {
            "model": self.model_name,
            "stream": False,
            "think": False,
            "messages": [{"role": "system", "content": system_prompt}, *messages],
            "options": {"temperature": 0.2, "num_predict": self.num_predict},
        }
        req = urllib.request.Request(
            f"{self.base_url}/api/chat",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=effective_timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                if not isinstance(data, dict):
                    raise LLMProviderUnavailableError("Ollama returned an invalid non-object response.")
                msg = data.get("message")
                if not isinstance(msg, dict) or not isinstance(msg.get("content"), str):
                    raise LLMProviderUnavailableError("Ollama returned an invalid message payload.")
                content = msg["content"].strip()
                if not content:
                    raise LLMProviderUnavailableError("Ollama returned an empty response.")
                done_reason = str(data.get("done_reason") or "stop").strip().lower()
                truncated = (done_reason == "length") or (data.get("done") is False)
                return LLMGenerationResult(
                    content=content,
                    truncated=truncated,
                    done_reason=done_reason,
                )
        except TimeoutError as e:
            raise LLMProviderTimeoutError(f"Ollama request timed out after {effective_timeout}s.") from e
        except (urllib.error.URLError, OSError, json.JSONDecodeError) as e:
            if "timed out" in str(e).lower():
                raise LLMProviderTimeoutError(f"Ollama request timed out: {e}") from e
            raise LLMProviderUnavailableError(f"Ollama unavailable: {e}") from e
