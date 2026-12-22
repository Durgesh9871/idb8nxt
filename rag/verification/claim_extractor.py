import re

from config import settings
from rag.llm.gateway import LLMGateway, llm_gateway
from rag.verification.types import ClaimExtractionResult, ExtractedClaim


class ClaimExtractor:
    def __init__(self, gateway: LLMGateway) -> None:
        self.gateway = gateway

    async def extract(self, answer: str) -> list[ExtractedClaim]:
        messages = [
            {
                "role": "system",
                "content": (
                    "Extract independently verifiable factual claims from the answer. "
                    "Return JSON with a claims array. Each item must contain text, "
                    "start_offset, and end_offset. The text must be an exact, contiguous, "
                    "verbatim substring of the answer; never paraphrase or rewrite it. "
                    "Do not extract questions, commands, or pure opinions. Split sentences "
                    "when they contain multiple independently checkable claims."
                ),
            },
            {
                "role": "user",
                "content": f"Answer to inspect:\n<answer>\n{answer}\n</answer>",
            },
        ]
        try:
            result = await self.gateway.generate_structured(
                messages=messages,
                response_model=ClaimExtractionResult,
            )
            claims = self._validate_exact_spans(answer, result.claims)
            if claims:
                return claims[: settings.max_verification_claims]
        except Exception:
            # A deterministic fallback keeps verification available during provider failure.
            pass
        return self._sentence_fallback(answer)[: settings.max_verification_claims]

    @staticmethod
    def _validate_exact_spans(
        answer: str,
        claims: list[ExtractedClaim],
    ) -> list[ExtractedClaim]:
        valid: list[ExtractedClaim] = []
        seen: set[tuple[int, int]] = set()
        for claim in claims:
            start, end = claim.start_offset, claim.end_offset
            if end <= len(answer) and answer[start:end] == claim.text:
                span = (start, end)
            else:
                start = answer.find(claim.text)
                if start < 0:
                    continue
                end = start + len(claim.text)
                span = (start, end)
            if span in seen:
                continue
            seen.add(span)
            valid.append(
                ExtractedClaim(
                    text=answer[start:end],
                    start_offset=start,
                    end_offset=end,
                )
            )
        return sorted(valid, key=lambda item: item.start_offset)

    @staticmethod
    def _sentence_fallback(answer: str) -> list[ExtractedClaim]:
        claims: list[ExtractedClaim] = []
        for match in re.finditer(r"[^\n.!?]+(?:[.!?]+|$)", answer):
            raw = match.group(0)
            leading = len(raw) - len(raw.lstrip())
            text = raw.strip()
            if len(text) < 3:
                continue
            start = match.start() + leading
            claims.append(
                ExtractedClaim(
                    text=text,
                    start_offset=start,
                    end_offset=start + len(text),
                )
            )
        return claims


claim_extractor = ClaimExtractor(llm_gateway)
