import json
from typing import TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from app.config import settings

T = TypeVar("T", bound=BaseModel)


async def chat_json(system: str, user: str, schema_model: type[T]) -> T:
    """Request JSON from an OpenAI-compatible endpoint and validate, retrying once."""
    error = ""
    async with httpx.AsyncClient(timeout=60.0) as client:
        for attempt in range(2):
            content = ""
            try:
                response = await client.post(
                    f"{settings.llm_base_url}/chat/completions",
                    headers={"Authorization": f"Bearer {settings.llm_api_key}"},
                    json={
                        "model": settings.llm_model,
                        "messages": [
                            {"role": "system", "content": system},
                            {"role": "user", "content": user if attempt == 0 else f"{user}\n\nReturn valid JSON matching this schema: {schema_model.model_json_schema()}\nPrevious validation error: {error}"},
                        ],
                        "response_format": {"type": "json_object"},
                        "chat_template_kwargs": {"enable_thinking": False},
                        "temperature": 0,
                    },
                )
                response.raise_for_status()
                content = response.json()["choices"][0]["message"]["content"]
                data = json.loads(content)
                return schema_model.model_validate(data)
            except (httpx.HTTPError, KeyError, IndexError, json.JSONDecodeError, ValidationError, TypeError) as exc:
                error = f"{type(exc).__name__}: {exc}; response={content[:1200]}"
                if attempt == 1:
                    raise RuntimeError(f"LLM JSON response failed validation after retry: {error}") from exc
    raise RuntimeError("LLM request failed")
