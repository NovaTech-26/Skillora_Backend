import pytest
from unittest.mock import MagicMock, patch
from ..exceptions import AuthenticationError, RateLimitError, MalformedResponseError
from ..providers.groq_provider import GroqProvider
from ..providers.gemini_provider import GeminiProvider
from ..providers.openrouter_provider import OpenRouterProvider
from ..providers.nvidia_provider import NvidiaProvider
from ..providers.factory import ProviderFactory

def test_groq_provider_missing_key():
    with pytest.raises(AuthenticationError):
        GroqProvider(api_key="")

def test_gemini_provider_missing_key():
    with pytest.raises(AuthenticationError):
        GeminiProvider(api_key="")

def test_openrouter_provider_missing_key():
    with pytest.raises(AuthenticationError):
        OpenRouterProvider(api_key="")

def test_nvidia_provider_missing_key():
    with pytest.raises(AuthenticationError):
        NvidiaProvider(api_key="")

@patch("backend.app.ai.providers.groq_provider.Groq")
def test_groq_success(mock_groq_client_class):
    mock_client = MagicMock()
    mock_response = MagicMock()
    mock_choice = MagicMock()
    mock_choice.message.content = "Groq test response"
    mock_response.choices = [mock_choice]
    mock_client.chat.completions.create.return_value = mock_response
    mock_groq_client_class.return_value = mock_client

    provider = GroqProvider(api_key="fake_groq_key")
    res = provider.generate_text("Hello")
    assert res == "Groq test response"

@patch("backend.app.ai.providers.gemini_provider.genai.Client")
def test_gemini_success(mock_genai_client_class):
    mock_client = MagicMock()
    mock_response = MagicMock()
    mock_response.text = "Gemini test response"
    mock_client.models.generate_content.return_value = mock_response
    mock_genai_client_class.return_value = mock_client

    provider = GeminiProvider(api_key="fake_gemini_key")
    res = provider.generate_text("Hello")
    assert res == "Gemini test response"

@patch("backend.app.ai.providers.openrouter_provider.httpx.Client")
def test_openrouter_success(mock_httpx_client_class):
    mock_client = MagicMock()
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {"choices": [{"message": {"content": "OpenRouter test response"}}]}
    mock_client.post.return_value = mock_response
    mock_httpx_client_class.return_value.__enter__.return_value = mock_client

    provider = OpenRouterProvider(api_key="fake_openrouter_key")
    res = provider.generate_text("Hello")
    assert res == "OpenRouter test response"

def test_provider_factory_invalid():
    with pytest.raises(Exception):
        ProviderFactory.get_provider("invalid_provider_name")

def test_provider_factory_defaults_to_gemini():
    """Test that factory defaults to Gemini when no provider specified."""
    with patch("backend.app.ai.providers.factory.ai_settings") as mock_settings:
        mock_settings.ai_provider = "gemini"
        mock_settings.gemini_api_key = "test_key"
        mock_settings.gemini_model = "gemini-2.5-flash"

        with patch("backend.app.ai.providers.factory.GeminiProvider") as mock_gemini:
            ProviderFactory.get_provider()
            mock_gemini.assert_called_once_with(api_key="test_key", model="gemini-2.5-flash")

def test_provider_factory_groq_explicit():
    """Test that factory creates Groq when explicitly requested."""
    with patch("backend.app.ai.providers.factory.ai_settings") as mock_settings:
        mock_settings.groq_api_key = "test_key"
        mock_settings.groq_model = "llama-3.3-70b-versatile"
        mock_settings.groq_base_url = "https://api.groq.com/openai/v1"

        with patch("backend.app.ai.providers.factory.GroqProvider") as mock_groq:
            ProviderFactory.get_provider("groq")
            mock_groq.assert_called_once_with(
                api_key="test_key",
                model="llama-3.3-70b-versatile",
                base_url="https://api.groq.com/openai/v1",
            )

def test_provider_factory_openrouter_explicit():
    """Test that factory creates OpenRouter when explicitly requested."""
    with patch("backend.app.ai.providers.factory.ai_settings") as mock_settings:
        mock_settings.openrouter_api_key = "test_key"
        mock_settings.openrouter_model = "anthropic/claude-3.5-sonnet"

        with patch("backend.app.ai.providers.factory.OpenRouterProvider") as mock_or:
            ProviderFactory.get_provider("openrouter")
            mock_or.assert_called_once_with(api_key="test_key", model="anthropic/claude-3.5-sonnet")

@patch("backend.app.ai.providers.nvidia_provider.httpx.Client")
def test_nvidia_success(mock_httpx_client_class):
    mock_client = MagicMock()
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {"choices": [{"message": {"content": "<think>reasoning</think>NVIDIA test response"}}]}
    mock_client.post.return_value = mock_response
    mock_httpx_client_class.return_value.__enter__.return_value = mock_client

    provider = NvidiaProvider(api_key="fake_nvidia_key")
    res = provider.generate_text("Hello")
    assert res == "NVIDIA test response"

def test_provider_factory_nvidia_explicit():
    """Test that factory creates NvidiaProvider when explicitly requested."""
    with patch("backend.app.ai.providers.factory.ai_settings") as mock_settings:
        mock_settings.nvidia_api_key = "test_key"
        mock_settings.nvidia_model = "nvidia/nemotron-3-ultra-550b-a55b"

        with patch("backend.app.ai.providers.factory.NvidiaProvider") as mock_nv:
            ProviderFactory.get_provider("nvidia")
            mock_nv.assert_called_once_with(api_key="test_key", model="nvidia/nemotron-3-ultra-550b-a55b")


@patch("backend.app.ai.providers.gemini_provider.genai.Client")
def test_gemini_thought_parts_and_json_response(mock_genai_client_class):
    """Thinking parts are skipped and non-thought JSON text is returned cleanly."""
    from google.genai import types

    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = types.GenerateContentResponse(
        candidates=[
            types.Candidate(
                finish_reason=types.FinishReason.STOP,
                content=types.Content(
                    role="model",
                    parts=[
                        types.Part(text="Internal reasoning about the resume...", thought=True),
                        types.Part(text='{"technical_skills": []}'),
                    ],
                ),
            )
        ]
    )
    mock_genai_client_class.return_value = mock_client

    provider = GeminiProvider(api_key="fake_gemini_key", model="gemini-3.8-flash")
    res = provider.generate_text("Extract", response_format={"type": "json_object"})
    assert res == '{"technical_skills": []}'


@patch("backend.app.ai.providers.gemini_provider.genai.Client")
def test_gemini_max_tokens_thought_exhaustion_raises_malformed(mock_genai_client_class):
    """Exhausting max_output_tokens during thinking must raise MalformedResponseError, not ProviderError."""
    from google.genai import types

    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = types.GenerateContentResponse(
        candidates=[
            types.Candidate(
                finish_reason=types.FinishReason.MAX_TOKENS,
                content=types.Content(
                    role="model",
                    parts=[
                        types.Part(text="Thinking consumed entire budget...", thought=True),
                    ],
                ),
            )
        ]
    )
    mock_genai_client_class.return_value = mock_client

    provider = GeminiProvider(api_key="fake_gemini_key", model="gemini-3.8-flash")
    with pytest.raises(MalformedResponseError, match="MAX_TOKENS"):
        provider.generate_text("Extract", response_format={"type": "json_object"})


@patch("backend.app.ai.providers.gemini_provider.genai.Client")
def test_gemini_max_tokens_truncated_json_raises_malformed(mock_genai_client_class):
    """Truncated JSON output with finish_reason=MAX_TOKENS must raise MalformedResponseError."""
    from google.genai import types

    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = types.GenerateContentResponse(
        candidates=[
            types.Candidate(
                finish_reason=types.FinishReason.MAX_TOKENS,
                content=types.Content(
                    role="model",
                    parts=[types.Part(text='{"technical_skills": [{"skill_name": "Py')],
                ),
            )
        ]
    )
    mock_genai_client_class.return_value = mock_client

    provider = GeminiProvider(api_key="fake_gemini_key", model="gemini-3.8-flash")
    with pytest.raises(MalformedResponseError, match="MAX_TOKENS"):
        provider.generate_text("Extract", response_format={"type": "json_object"})


@patch("backend.app.ai.providers.gemini_provider.genai.Client")
def test_gemini_safety_and_function_call_raise_malformed(mock_genai_client_class):
    """Blocked safety candidates and unexpected function_call responses raise MalformedResponseError."""
    from google.genai import types

    mock_client = MagicMock()
    mock_genai_client_class.return_value = mock_client
    provider = GeminiProvider(api_key="fake_gemini_key", model="gemini-3.8-flash")

    mock_client.models.generate_content.return_value = types.GenerateContentResponse(
        candidates=[types.Candidate(finish_reason=types.FinishReason.SAFETY)]
    )
    with pytest.raises(MalformedResponseError, match="SAFETY"):
        provider.generate_text("Extract")

    mock_client.models.generate_content.return_value = types.GenerateContentResponse(
        candidates=[
            types.Candidate(
                finish_reason=types.FinishReason.STOP,
                content=types.Content(
                    role="model",
                    parts=[types.Part(function_call=types.FunctionCall(name="lookup", args={}))],
                ),
            )
        ]
    )
    with pytest.raises(MalformedResponseError, match="function_call"):
        provider.generate_text("Extract")


@patch("backend.app.ai.providers.gemini_provider.genai.Client")
def test_gemini_empty_candidates_prompt_feedback_raises_malformed(mock_genai_client_class):
    """Empty candidate list with prompt_feedback block reason raises MalformedResponseError."""
    from google.genai import types

    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = types.GenerateContentResponse(
        candidates=[],
        prompt_feedback=types.GenerateContentResponsePromptFeedback(
            block_reason=types.BlockedReason.SAFETY
        ),
    )
    mock_genai_client_class.return_value = mock_client

    provider = GeminiProvider(api_key="fake_gemini_key", model="gemini-3.8-flash")
    with pytest.raises(MalformedResponseError, match="SAFETY"):
        provider.generate_text("Extract")


def test_feature_providers_are_independent_groq_configs():
    """Resume Analysis uses openai/gpt-oss-120b and Roadmap Generation uses openai/gpt-oss-20b independently."""
    from ..config import ai_settings

    with patch("backend.app.ai.providers.groq_provider.Groq") as mock_groq_cls:
        with patch.object(ai_settings, "groq_api_key", "env-groq-key"):
            resume_provider = ProviderFactory.get_resume_analysis_provider()
            roadmap_provider = ProviderFactory.get_roadmap_generation_provider()

            assert resume_provider.model == "openai/gpt-oss-120b"
            assert roadmap_provider.model == "openai/gpt-oss-20b"
            assert resume_provider.base_url == "https://api.groq.com/openai/v1"
            assert roadmap_provider.base_url == "https://api.groq.com/openai/v1"

            # Changing one model setting must not affect the other
            with patch.object(ai_settings, "roadmap_generation_model", "custom/roadmap-model"):
                assert ProviderFactory.get_resume_analysis_provider().model == "openai/gpt-oss-120b"
                assert ProviderFactory.get_roadmap_generation_provider().model == "custom/roadmap-model"

            with patch.object(ai_settings, "resume_analysis_model", "custom/resume-model"):
                assert ProviderFactory.get_resume_analysis_provider().model == "custom/resume-model"
                assert ProviderFactory.get_roadmap_generation_provider().model == "openai/gpt-oss-20b"

        # groq SDK receives normalized root so requests hit /openai/v1/chat/completions once
        assert mock_groq_cls.call_args_list[0].kwargs["base_url"] == "https://api.groq.com"


def test_groq_provider_hits_openai_v1_chat_completions_url():
    """Verify GroqProvider sends requests to https://api.groq.com/openai/v1/chat/completions without double prefix."""
    import httpx
    from groq import Groq

    seen_urls: list[str] = []
    seen_bodies: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_urls.append(str(request.url))
        import json as _json
        seen_bodies.append(_json.loads(request.content.decode("utf-8")))
        return httpx.Response(
            200,
            json={
                "id": "chatcmpl-1",
                "object": "chat.completion",
                "created": 1,
                "model": "openai/gpt-oss-20b",
                "choices": [
                    {
                        "index": 0,
                        "message": {"role": "assistant", "content": '{"roadmap_steps": []}'},
                        "finish_reason": "stop",
                    }
                ],
            },
        )

    provider = GroqProvider(
        api_key="test_key",
        model="openai/gpt-oss-20b",
        base_url="https://api.groq.com/openai/v1",
    )
    provider.client = Groq(
        api_key="test_key",
        base_url="https://api.groq.com",
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    out = provider.generate_text(
        "Generate roadmap",
        max_tokens=100_000,
        response_format={"type": "json_object"},
    )
    assert out == '{"roadmap_steps": []}'
    assert seen_urls == ["https://api.groq.com/openai/v1/chat/completions"]
    assert seen_bodies[0]["max_completion_tokens"] == 65_536
    assert "max_tokens" not in seen_bodies[0]


@patch("backend.app.ai.providers.groq_provider.Groq")
def test_groq_finish_reason_length_truncated_json_raises_malformed(mock_groq_cls):
    """finish_reason='length' with truncated or empty JSON must raise MalformedResponseError."""
    mock_client = MagicMock()
    mock_groq_cls.return_value = mock_client

    truncated_choice = MagicMock()
    truncated_choice.finish_reason = "length"
    truncated_choice.message.content = '{"roadmap_steps": [{"skill_name": "Kuber'
    mock_client.chat.completions.create.return_value = MagicMock(choices=[truncated_choice])

    provider = GroqProvider(api_key="fake_groq_key", model="openai/gpt-oss-20b")
    with pytest.raises(MalformedResponseError, match="finish_reason=length"):
        provider.generate_text("Generate", max_tokens=12288, response_format={"type": "json_object"})

    empty_choice = MagicMock()
    empty_choice.finish_reason = "length"
    empty_choice.message.content = "   "
    mock_client.chat.completions.create.return_value = MagicMock(choices=[empty_choice])
    with pytest.raises(MalformedResponseError, match="finish_reason=length"):
        provider.generate_text("Generate", max_tokens=12288, response_format={"type": "json_object"})

    complete_choice = MagicMock()
    complete_choice.finish_reason = "length"
    complete_choice.message.content = '{"roadmap_steps": []}'
    mock_client.chat.completions.create.return_value = MagicMock(choices=[complete_choice])
    assert provider.generate_text("Generate", max_tokens=12288, response_format={"type": "json_object"}) == '{"roadmap_steps": []}'


@patch("backend.app.ai.providers.groq_provider.Groq")
def test_groq_timeout_and_connection_errors_mapped(mock_groq_cls):
    """groq.APITimeoutError and APIConnectionError must map to TimeoutError and NetworkError, not ProviderError."""
    import httpx
    from groq import APIConnectionError, APITimeoutError
    from ..exceptions import NetworkError, TimeoutError as AITimeoutError

    mock_client = MagicMock()
    mock_groq_cls.return_value = mock_client
    provider = GroqProvider(api_key="fake_groq_key", model="openai/gpt-oss-20b")
    req = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")

    mock_client.chat.completions.create.side_effect = APITimeoutError(request=req)
    with pytest.raises(AITimeoutError):
        provider.generate_text("Hello")

    mock_client.chat.completions.create.side_effect = APIConnectionError(request=req)
    with pytest.raises(NetworkError):
        provider.generate_text("Hello")
