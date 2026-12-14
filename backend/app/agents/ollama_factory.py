import json
from typing import Any, Type, TypeVar
from pydantic import BaseModel, ValidationError
from autogen_core.models import ModelInfo, UserMessage
from autogen_ext.models.openai import OpenAIChatCompletionClient
from app.core.config import get_settings

try:
    from autogen_ext.models.ollama import OllamaChatCompletionClient
except ImportError:
    OllamaChatCompletionClient = None

T = TypeVar("T", bound=BaseModel)


def _normalize_ollama_v1_url(base_url: str) -> str:
    trimmed = base_url.rstrip("/")
    return trimmed if trimmed.endswith("/v1") else f"{trimmed}/v1"


def create_reasoning_client() -> Any:
    """
    Creates a chat completion client for tool-calling and structured reasoning against Ollama.
    """
    settings = get_settings()
    model_info = ModelInfo(
        vision=False,
        function_calling=True,
        json_output=True,
        family="unknown",
        structured_output=True,
    )
    if OllamaChatCompletionClient is not None:
        return OllamaChatCompletionClient(
            model=settings.ollama_reasoning_model,
            host=settings.ollama_base_url,
            model_info=model_info,
        )
    return OpenAIChatCompletionClient(
        model=settings.ollama_reasoning_model,
        base_url=_normalize_ollama_v1_url(settings.ollama_base_url),
        api_key="ollama",
        model_info=model_info,
    )


def create_vision_client() -> Any:
    """Creates a chat completion client configured for vision-capable local models on Ollama."""
    settings = get_settings()
    model_info = ModelInfo(
        vision=True,
        function_calling=False,
        json_output=True,
        family="unknown",
        structured_output=True,
    )
    if OllamaChatCompletionClient is not None:
        return OllamaChatCompletionClient(
            model=settings.ollama_vision_model,
            host=settings.ollama_base_url,
            model_info=model_info,
        )
    return OpenAIChatCompletionClient(
        model=settings.ollama_vision_model,
        base_url=_normalize_ollama_v1_url(settings.ollama_base_url),
        api_key="ollama",
        model_info=model_info,
    )


async def generate_validated_json(
    client: Any,
    prompt: str,
    schema_cls: Type[T],
    max_retries: int = 2,
) -> T:
    """
    Bounded retry & repair loop for local Ollama models: parses JSON and validates
    against a Pydantic schema, feeding exact validation errors back on failure.
    """
    schema_json = json.dumps(schema_cls.model_json_schema(), indent=2)
    messages = [
        UserMessage(
            content=(
                f"{prompt}\n\nRespond ONLY with valid JSON conforming strictly to this schema:\n"
                f"```json\n{schema_json}\n```"
            ),
            source="system",
        )
    ]

    last_err = ""
    for attempt in range(max_retries + 1):
        result = await client.create(messages=messages)
        raw = str(result.content).strip()
        if raw.startswith("```"):
            raw = raw.strip("`")
            if raw.startswith("json"):
                raw = raw[4:].strip()
        try:
            parsed = json.loads(raw)
            return schema_cls.model_validate(parsed)
        except (json.JSONDecodeError, ValidationError) as exc:
            last_err = str(exc)
            messages.append(
                UserMessage(
                    content=(
                        f"Your previous output failed Pydantic schema validation (attempt {attempt + 1}):\n"
                        f"{last_err}\nFix the JSON and return ONLY valid JSON."
                    ),
                    source="system",
                )
            )
    raise ValueError(f"Model failed schema validation after {max_retries + 1} attempts: {last_err}")