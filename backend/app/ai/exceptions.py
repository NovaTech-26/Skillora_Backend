class AIError(Exception):
    """Base exception for all AI-related errors in Skillora."""
    pass

class AuthenticationError(AIError):
    """Raised when API key is invalid, missing, or unauthorized."""
    pass

class RateLimitError(AIError):
    """Raised when API rate limit is exceeded."""
    pass

class TimeoutError(AIError):
    """Raised when AI API request times out."""
    pass

class NetworkError(AIError):
    """Raised when network failure occurs during AI API call."""
    pass

class MalformedResponseError(AIError):
    """Raised when the AI response is malformed or cannot be parsed."""
    pass

class ProviderError(AIError):
    """Raised when the AI provider returns an error status."""
    pass
