from typing import Optional
from .base import BaseProvider
from .groq_provider import GroqProvider
from .gemini_provider import GeminiProvider
from .openrouter_provider import OpenRouterProvider
from .nvidia_provider import NvidiaProvider
from ..config import ai_settings
from ..exceptions import AuthenticationError, ProviderError

class ProviderFactory:
    """Factory to instantiate Cloud AI providers based on configuration without silent fallback."""

    @staticmethod
    def get_provider(provider_name: Optional[str] = None) -> BaseProvider:
        name = (provider_name or ai_settings.ai_provider).lower().strip()

        if name == "groq":
            return GroqProvider(api_key=ai_settings.groq_api_key, model=ai_settings.groq_model)
        elif name == "gemini":
            return GeminiProvider(api_key=ai_settings.gemini_api_key, model=ai_settings.gemini_model)
        elif name == "openrouter":
            return OpenRouterProvider(api_key=ai_settings.openrouter_api_key, model=ai_settings.openrouter_model)
        elif name == "nvidia":
            return NvidiaProvider(api_key=ai_settings.nvidia_api_key, model=ai_settings.nvidia_model)
        else:
            raise ProviderError(f"Unsupported AI provider configured: '{name}'. Choose from 'groq', 'gemini', 'openrouter', 'nvidia'.")
