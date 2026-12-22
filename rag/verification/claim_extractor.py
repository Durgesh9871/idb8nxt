import logging
import re

from config import settings
from rag.llm.gateway import LLMGateway, llm_gateway
from rag.verification.types import (
    ExtractedClaim,
    LLMClaimExtractionResult,
    LLMExtractedClaim,
)


logger = logging.getLogger(__name__)


class ClaimExtractor:
    def __init__(self, gateway: LLMGateway) -> None:
        self.gateway = gateway

    async def extract(self, answer: str) -> list[ExtractedClaim]:
        if not answer.strip():
            return []

        messages = [
            {
                "role": "system",
                "content": (
                    "You are a claim decomposition engine. Break the answer down into "
                    "every independently verifiable, atomic factual claim.\n\n"
                    "Rules:\n"
                    "1. Return ONLY valid JSON with a top-level \"claims\" array.\n"
                    "2. Each item must have:\n"
                    "   - \"claim\": a single, concise, standalone, self-contained factual "
                    "statement (resolve pronouns and carry over shared subjects/verbs so "
                    "the claim makes complete sense on its own).\n"
                    "   - \"source_quote\": the exact verbatim substring from the answer "
                    "that supports this claim (used to locate it in the source text).\n"
                    "3. Split compound sentences and coordinated lists into separate "
                    "atomic claims—one fact per item. Never stop after the first clause. "
                    "For example, for \"Alice worked on Project X, Client Y, and Project Z\", "
                    "return:\n"
                    "{\"claims\": ["
                    "{\"claim\": \"Alice worked on Project X.\", \"source_quote\": \"Project X\"}, "
                    "{\"claim\": \"Alice worked on Client Y.\", \"source_quote\": \"Client Y\"}, "
                    "{\"claim\": \"Alice worked on Project Z.\", \"source_quote\": \"Project Z\"}"
                    "]}\n"
                    "4. Do NOT extract questions, commands, pure opinions, greetings, or "
                    "meta-statements like \"I don't know\". If the answer contains no "
                    "verifiable factual claims, return {\"claims\": []}.\n"
                    "5. Preserve all factual details accurately (names, dates, quantities, "
                    "negations, conditions). Never invent facts not stated in the answer."
                ),
            },
            {
                "role": "user",
                "content": f"Answer to break down into atomic claims:\n<answer>\n{answer}\n</answer>",
            },
        ]
        try:
            result = await self.gateway.generate_structured(
                messages=messages,
                response_model=LLMClaimExtractionResult,
            )
        except Exception:
            logger.exception("LLM claim extraction failed.")
            raise

        return self._resolve_offsets(answer, result.claims)[
            : settings.max_verification_claims
        ]

    @classmethod
    def _resolve_offsets(
        cls,
        answer: str,
        llm_claims: list[LLMExtractedClaim],
    ) -> list[ExtractedClaim]:
        resolved: list[ExtractedClaim] = []
        seen_claims: set[str] = set()
        cursor = 0
        answer_len = len(answer)

        for item in llm_claims:
            claim_text = " ".join(item.claim.split()).strip()
            if not claim_text:
                continue

            key = claim_text.casefold()
            if key in seen_claims:
                continue
            seen_claims.add(key)

            quote = item.source_quote.strip()
            start, end, next_cursor = cls._locate_quote(answer, quote, cursor)
            if next_cursor is not None:
                cursor = next_cursor

            if end <= 0:
                start, end = 0, answer_len

            resolved.append(
                ExtractedClaim(
                    text=claim_text,
                    start_offset=start,
                    end_offset=end,
                )
            )

        return sorted(resolved, key=lambda claim: claim.start_offset)

    @staticmethod
    def _locate_quote(
        answer: str,
        quote: str,
        cursor: int,
    ) -> tuple[int, int, int | None]:
        if not quote:
            return 0, len(answer), None

        index = answer.find(quote, cursor)
        if index >= 0:
            end = index + len(quote)
            return index, end, end

        index = answer.find(quote)
        if index >= 0:
            end = index + len(quote)
            return index, end, None

        match = re.search(re.escape(quote), answer[cursor:], flags=re.IGNORECASE)
        if match:
            start = cursor + match.start()
            end = cursor + match.end()
            return start, end, end

        match = re.search(re.escape(quote), answer, flags=re.IGNORECASE)
        if match:
            return match.start(), match.end(), None

        return 0, len(answer), None


claim_extractor = ClaimExtractor(llm_gateway)
