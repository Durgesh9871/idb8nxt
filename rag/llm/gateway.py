import asyncio
import json
import logging
from collections.abc import Callable
from typing import TypeVar

from litellm import acompletion
from pydantic import BaseModel

from config import settings


logger = logging.getLogger(__name__)
SchemaT = TypeVar("SchemaT", bound=BaseModel)
ResultT = TypeVar("ResultT")


class LLMGatewayError(RuntimeError):
    pass


class LLMGateway:
    def _providers(self) -> list[tuple[str, str]]:
        return [
            (settings.llm_primary_model, settings.groq_api_key.get_secret_value()),
            (settings.llm_fallback_model, settings.gemini_api_key.get_secret_value()),
        ]

    async def generate_text(
        self,
        *,
        messages: list[dict[str, str]],
        temperature: float = 0.0,
    ) -> str:
        return await self._generate(
            messages=messages,
            temperature=temperature,
            parser=lambda content: content,
        )

    async def generate_structured(
        self,
        *,
        messages: list[dict[str, str]],
        response_model: type[SchemaT],
        temperature: float = 0.0,
    ) -> SchemaT:
        return await self._generate(
            messages=messages,
            temperature=temperature,
            json_mode=True,
            parser=lambda content: response_model.model_validate(
                json.loads(self._strip_fences(content))
            ),
        )

    async def _generate(
        self,
        *,
        messages: list[dict[str, str]],
        temperature: float,
        json_mode: bool = False,
        parser: Callable[[str], ResultT],
    ) -> ResultT:
        failures: list[str] = []
        for model, api_key in self._providers():
            for attempt in range(settings.llm_max_retries_per_provider + 1):
                try:
                    kwargs = {
                        "model": model,
                        "messages": messages,
                        "api_key": api_key,
                        "temperature": temperature,
                        "max_tokens": settings.llm_max_output_tokens,
                        "drop_params": True,
                    }
                    if json_mode:
                        kwargs["response_format"] = {"type": "json_object"}
                    response = await asyncio.wait_for(
                        acompletion(**kwargs), timeout=settings.llm_timeout_seconds
                    )
                    content = response.choices[0].message.content
                    if not content or not content.strip():
                        raise ValueError("LLM returned empty content.")
                    # Parsing and Pydantic validation happen inside the provider
                    # attempt so malformed primary output triggers the fallback.
                    return parser(content.strip())
                except Exception as error:
                    detail = " ".join(str(error).split())[:300]
                    failures.append(
                        f"{model} attempt {attempt + 1}: "
                        f"{type(error).__name__}: {detail}"
                    )
                    logger.warning(
                        "LLM provider attempt failed: model=%s attempt=%s error=%s",
                        model,
                        attempt + 1,
                        detail,
                    )
        raise LLMGatewayError("All configured LLM providers failed: " + "; ".join(failures))

    @staticmethod
    def _strip_fences(content: str) -> str:
        clean = content.strip()
        if clean.startswith("```"):
            lines = clean.splitlines()[1:]
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            clean = "\n".join(lines).strip()
        return clean


llm_gateway = LLMGateway()
