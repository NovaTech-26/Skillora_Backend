from pydantic_settings import BaseSettings, SettingsConfigDict
from dotenv import load_dotenv

load_dotenv()

# ---------------------------------------------------------------------------
# Groq model/token facts, verified against Groq's public model pages on
# 2026-12-10 (https://console.groq.com/docs/model/openai/gpt-oss-20b and
# .../gpt-oss-120b):
#   * openai/gpt-oss-20b:  context window 131,072 / max output 65,536
#   * openai/gpt-oss-120b: context window 131,072 / max output 65,536
# Both are reasoning models: reasoning tokens count against the output
# budget, so a request budget must leave room for reasoning *and* the
# visible JSON answer.  We therefore do not set 65,536 (it would still be
# valid, but needlessly large/slow) and we do not blindly copy a value such
# as 8192 from another provider/service; budgets below are sized from the
# expected payload (see roadmap_generator.ROADMAP_MAX_TOKENS /
# resume_extractor.RESUME_MAX_TOKENS) and clamped to the documented max.
# ---------------------------------------------------------------------------

GROQ_BASE_URL = "https://api.groq.com/openai/v1"

# Documented per-model output ceiling for both gpt-oss models above.
GROQ_GPT_OSS_MAX_OUTPUT_TOKENS = 65_536

RESUME_ANALYSIS_MODEL = "openai/gpt-oss-120b"
ROADMAP_GENERATION_MODEL = "openai/gpt-oss-20b"
INTERVIEW_PRACTICE_MODEL = "openai/gpt-oss-120b"

# Reasoning models (gpt-oss-*) must use max_completion_tokens rather than
# max_tokens on Groq; the Groq SDK accepts both, max_completion_tokens wins.
GROQ_COMPLETION_TOKEN_MODELS = (
    RESUME_ANALYSIS_MODEL,
    ROADMAP_GENERATION_MODEL,
    INTERVIEW_PRACTICE_MODEL,
)


class AISettings(BaseSettings):
    ai_provider: str = "gemini"
    groq_api_key: str = ""
    gemini_api_key: str = ""
    openrouter_api_key: str = ""
    nvidia_api_key: str = ""

    # Generic/default Groq model (kept for backward compat / explicit use).
    groq_model: str = "openai/gpt-oss-120b"
    groq_base_url: str = GROQ_BASE_URL

    # Per-feature Groq models (independent configurations).
    resume_analysis_model: str = RESUME_ANALYSIS_MODEL
    roadmap_generation_model: str = ROADMAP_GENERATION_MODEL
    interview_practice_model: str = INTERVIEW_PRACTICE_MODEL

    gemini_model: str = "gemini-3.8-flash"
    openrouter_model: str = "anthropic/claude-3.5-sonnet"
    nvidia_model: str = "nvidia/nemotron-3-ultra-550b-a55b"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


ai_settings = AISettings()
