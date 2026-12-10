from typing import Optional
from .base import BaseProvider
from .groq_provider import GroqProvider
from .gemini_provider import GeminiProvider
from .openrouter_provider import OpenRouterProvider
from .nvidia_provider import NvidiaProvider
from ..config import ai_settings
from ..exceptions import AuthenticationError, ProviderError

class ProviderFactory:
    """Factory to instantiate Cloud AI providers based on configuration without silent fallback.

    Per-feature helpers (``get_resume_analysis_provider`` /
    ``get_roadmap_generation_provider``) keep the two Groq configurations
    independent: Resume Analysis always targets
    ``ai_settings.resume_analysis_model`` (openai/gpt-oss-120b) and Roadmap
    Generation always targets ``ai_settings.roadmap_generation_model``
    (openai/gpt-oss-20b), unless the caller explicitly overrides the
    provider/model for tests or experimentation.
    """

    @staticmethod
    def get_provider(
        provider_name: Optional[str] = None,
        model_override: Optional[str] = None,
    ) -> BaseProvider:
        name = (provider_name or ai_settings.ai_provider).lower().strip()

        if name == "groq":
            return GroqProvider(
                api_key=ai_settings.groq_api_key,
                model=model_override or ai_settings.groq_model,
                base_url=ai_settings.groq_base_url,
            )
        elif name == "gemini":
            return GeminiProvider(api_key=ai_settings.gemini_api_key, model=model_override or ai_settings.gemini_model)
        elif name == "openrouter":
            return OpenRouterProvider(api_key=ai_settings.openrouter_api_key, model=model_override or ai_settings.openrouter_model)
        elif name == "nvidia":
            return NvidiaProvider(api_key=ai_settings.nvidia_api_key, model=model_override or ai_settings.nvidia_model)
        else:
            raise ProviderError(f"Unsupported AI provider configured: '{name}'. Choose from 'groq', 'gemini', 'openrouter', 'nvidia'.")

    @staticmethod
    def _get_feature_groq_provider(
        default_model: str,
        provider_name: Optional[str] = None,
        model_override: Optional[str] = None,
    ) -> BaseProvider:
        """Route a feature through Groq with an independent model, delegating via get_provider."""
        name = (provider_name or "groq").lower().strip()
        if name == "groq":
            return ProviderFactory.get_provider("groq", model_override=model_override or default_model)
        if model_override:
            return ProviderFactory.get_provider(name, model_override=model_override)
        return ProviderFactory.get_provider(name)

    @staticmethod
    def get_resume_analysis_provider(
        provider_name: Optional[str] = None,
        model_override: Optional[str] = None,
    ) -> BaseProvider:
        """Provider for Resume Analysis (Groq openai/gpt-oss-120b by default)."""
        return ProviderFactory._get_feature_groq_provider(
            default_model=ai_settings.resume_analysis_model,
            provider_name=provider_name,
            model_override=model_override,
        )

    @staticmethod
    def get_roadmap_generation_provider(
        provider_name: Optional[str] = None,
        model_override: Optional[str] = None,
    ) -> BaseProvider:
        """Provider for Roadmap Generation (Groq openai/gpt-oss-20b by default)."""
        return ProviderFactory._get_feature_groq_provider(
            default_model=ai_settings.roadmap_generation_model,
            provider_name=provider_name,
            model_override=model_override,
        )

    @staticmethod
    def get_interview_provider(
        provider_name: Optional[str] = None,
        model_override: Optional[str] = None,
    ) -> BaseProvider:
        """Provider for Interview Practice (Groq openai/gpt-oss-120b by default)."""
        return ProviderFactory._get_feature_groq_provider(
            default_model=ai_settings.interview_practice_model,
            provider_name=provider_name,
            model_override=model_override,
        )
