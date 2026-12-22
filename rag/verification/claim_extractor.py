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
                    "Exhaustively extract every independently verifiable factual claim from "
                    "the answer. Return JSON with a claims array. Each item must contain "
                    "text, start_offset, and end_offset. The text must be an exact, "
                    "contiguous, verbatim substring of the answer; never paraphrase it. "
                    "Do not extract questions, commands, or pure opinions. Atomize compound "
                    "sentences and coordinated lists: every named person, company, project, "
                    "product, date, quantity, and list item must have its own claim span. "
                    "Never stop after the first supported-looking clause. For example, for "
                    "'A worked on Project X, Client Y, and Project Z', return three spans, "
                    "including 'Client Y' and 'Project Z'. Before returning, check that no "
                    "factual portion of the answer is omitted."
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
                return self._atomize_and_cover(answer, claims)[
                    : settings.max_verification_claims
                ]
        except Exception:
            # A deterministic fallback keeps verification available during provider failure.
            pass
        return self._atomize_and_cover(
            answer,
            self._sentence_fallback(answer),
        )[: settings.max_verification_claims]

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

    @classmethod
    def _atomize_and_cover(
        cls,
        answer: str,
        claims: list[ExtractedClaim],
    ) -> list[ExtractedClaim]:
        """Split compound spans and recover substantive sentence text the LLM omitted."""
        atomic = [part for claim in claims for part in cls._split_compound(answer, claim)]
        covered = sorted(atomic, key=lambda item: (item.start_offset, item.end_offset))

        recovered: list[ExtractedClaim] = []
        for sentence in cls._sentence_fallback(answer):
            overlaps = [
                claim
                for claim in covered
                if claim.start_offset < sentence.end_offset
                and claim.end_offset > sentence.start_offset
            ]
            cursor = sentence.start_offset
            for claim in overlaps:
                if cursor < claim.start_offset:
                    recovered.extend(
                        cls._claims_from_gap(answer, cursor, claim.start_offset)
                    )
                cursor = max(cursor, claim.end_offset)
            if cursor < sentence.end_offset:
                recovered.extend(
                    cls._claims_from_gap(answer, cursor, sentence.end_offset)
                )

        deduplicated: list[ExtractedClaim] = []
        seen: set[tuple[int, int]] = set()
        for claim in sorted([*covered, *recovered], key=lambda item: item.start_offset):
            span = (claim.start_offset, claim.end_offset)
            if span not in seen:
                seen.add(span)
                deduplicated.append(claim)
        return deduplicated

    @classmethod
    def _split_compound(
        cls,
        answer: str,
        claim: ExtractedClaim,
    ) -> list[ExtractedClaim]:
        text = claim.text
        # Plain "A and B" is often one proposition. Lists, semicolons, and "as well"
        # are stronger signals that independently checkable items are coordinated.
        if not re.search(r"[,;]|\bas\s+well\b", text, flags=re.IGNORECASE):
            return [claim]
        separator = re.compile(
            r"\s*(?:[,;]+\s*(?:and|or)?|\bas\s+well(?:\s+as)?\b|\band\b|\bor\b)\s*",
            flags=re.IGNORECASE,
        )
        parts: list[ExtractedClaim] = []
        cursor = 0
        for match in separator.finditer(text):
            parts.extend(
                cls._claims_from_gap(
                    answer,
                    claim.start_offset + cursor,
                    claim.start_offset + match.start(),
                )
            )
            cursor = match.end()
        parts.extend(
            cls._claims_from_gap(
                answer,
                claim.start_offset + cursor,
                claim.end_offset,
            )
        )
        return parts or [claim]

    @classmethod
    def _claims_from_gap(
        cls,
        answer: str,
        start: int,
        end: int,
    ) -> list[ExtractedClaim]:
        raw = answer[start:end]
        if not raw:
            return []
        separator = re.compile(
            r"\s*(?:[,;]+\s*(?:and|or)?|\bas\s+well(?:\s+as)?\b)\s*",
            flags=re.IGNORECASE,
        )
        spans: list[tuple[int, int]] = []
        cursor = 0
        for match in separator.finditer(raw):
            spans.append((start + cursor, start + match.start()))
            cursor = match.end()
        spans.append((start + cursor, end))

        claims: list[ExtractedClaim] = []
        for span_start, span_end in spans:
            trimmed = cls._trim_claim_span(answer, span_start, span_end)
            if trimmed is None:
                continue
            clean_start, clean_end = trimmed
            claims.append(
                ExtractedClaim(
                    text=answer[clean_start:clean_end],
                    start_offset=clean_start,
                    end_offset=clean_end,
                )
            )
        return claims

    @staticmethod
    def _trim_claim_span(
        answer: str,
        start: int,
        end: int,
    ) -> tuple[int, int] | None:
        while start < end and (answer[start].isspace() or answer[start] in ",;:.-"):
            start += 1
        while end > start and (answer[end - 1].isspace() or answer[end - 1] in ",;:.-"):
            end -= 1

        connector = re.compile(r"^(?:and|or|as\s+well(?:\s+as)?)\b\s*", re.I)
        match = connector.match(answer[start:end])
        if match:
            start += match.end()
        text = answer[start:end].strip()
        if not text or not re.search(r"[A-Za-z0-9]", text):
            return None
        if text.lower() in {"and", "or", "as", "well", "as well", "as well as"}:
            return None
        leading = len(answer[start:end]) - len(answer[start:end].lstrip())
        trailing = len(answer[start:end]) - len(answer[start:end].rstrip())
        return start + leading, end - trailing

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
