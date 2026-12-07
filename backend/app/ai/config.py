from pydantic_settings import BaseSettings, SettingsConfigDict
from dotenv import load_dotenv

load_dotenv()

class AISettings(BaseSettings):
    ai_provider: str = "gemini"
    groq_api_key: str = ""
    gemini_api_key: str = ""
    openrouter_api_key: str = ""
    nvidia_api_key: str = ""

    groq_model: str = "llama-3.3-70b-versatile"
    gemini_model: str = "gemini-2.5-flash"
    openrouter_model: str = "anthropic/claude-3.5-sonnet"
    nvidia_model: str = "nvidia/nemotron-3-ultra-550b-a55b"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

ai_settings = AISettings()
