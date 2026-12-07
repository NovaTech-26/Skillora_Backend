from abc import ABC, abstractmethod
from typing import Optional, Dict, Any

class BaseProvider(ABC):
    """Abstract Base Provider interface for all Cloud AI providers in Skillora."""

    @abstractmethod
    def generate_text(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.2,
        max_tokens: int = 2048,
        response_format: Optional[Dict[str, Any]] = None
    ) -> str:
        """
        Generate text response from the cloud LLM provider.
        Returns normalized raw string response.
        """
        pass
