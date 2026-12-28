"""LLM Provider abstraction. LLMs only refine explanations; critical decisions stay deterministic."""

from dataclasses import dataclass
import json
import logging
from typing import Protocol
import urllib.request

logger = logging.getLogger("mediflow.providers")


@dataclass(frozen=True)
class ProviderResponse:
    text: str
    provider: str
    model: str
    used_fallback: bool = False


class LLMProvider(Protocol):
    name: str

    def generate_explanation(self, prompt: str, structured_facts: dict) -> ProviderResponse:
        ...


class MockProvider:
    """Deterministic offline provider for demonstrations, CI, and fallback."""

    name = "mock"

    def __init__(self, model: str = "mock-mediflow-v1") -> None:
        self.model = model

    def generate_explanation(self, prompt: str, structured_facts: dict) -> ProviderResponse:
        summary = structured_facts.get("summary") or "Operational facts verified deterministically."
        return ProviderResponse(
            text=f"{summary}",
            provider=self.name,
            model=self.model,
            used_fallback=False,
        )


class OllamaProvider:
    """Local Ollama provider with automatic fallback to MockProvider on failure."""

    name = "ollama"

    def __init__(self, base_url: str = "http://localhost:11434", model: str = "llama3.2") -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self._fallback = MockProvider()

    def generate_explanation(self, prompt: str, structured_facts: dict) -> ProviderResponse:
        body = json.dumps(
            {
                "model": self.model,
                "prompt": (
                    "Summarize these verified hospital operational facts concisely without diagnosing "
                    f"or inventing numbers:\nFacts: {json.dumps(structured_facts, default=str)}\nRequest: {prompt}"
                ),
                "stream": False,
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            f"{self.base_url}/api/generate",
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=3) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                text = (data.get("response") or "").strip()
                if text:
                    return ProviderResponse(text=text, provider=self.name, model=self.model)
        except Exception as exc:
            logger.warning("OllamaProvider unavailable (%s); using MockProvider fallback.", exc)
        fb = self._fallback.generate_explanation(prompt, structured_facts)
        return ProviderResponse(text=fb.text, provider=self.name, model=self.model, used_fallback=True)


def build_provider(provider_name: str = "mock", model: str = "mock-mediflow-v1", ollama_url: str = "http://localhost:11434") -> LLMProvider:
    if provider_name == "ollama":
        return OllamaProvider(base_url=ollama_url, model=model)
    return MockProvider(model=model)
