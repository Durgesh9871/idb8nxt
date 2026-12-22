import pytest

from rag.verification.claim_extractor import ClaimExtractor
from rag.verification.types import ClaimExtractionResult, ExtractedClaim


ANSWER = (
    "durgesh has worked on chain logistic project as well dr reddy, "
    "and google project"
)


class StubGateway:
    def __init__(self, claims: list[ExtractedClaim]) -> None:
        self.claims = claims

    async def generate_structured(self, **_: object) -> ClaimExtractionResult:
        return ClaimExtractionResult(claims=self.claims)


def claim(text: str) -> ExtractedClaim:
    start = ANSWER.index(text)
    return ExtractedClaim(
        text=text,
        start_offset=start,
        end_offset=start + len(text),
    )


@pytest.mark.asyncio
async def test_recovers_factual_tail_when_model_returns_only_first_clause() -> None:
    extractor = ClaimExtractor(
        StubGateway([claim("durgesh has worked on chain logistic project")])  # type: ignore[arg-type]
    )

    claims = await extractor.extract(ANSWER)

    assert [item.text for item in claims] == [
        "durgesh has worked on chain logistic project",
        "dr reddy",
        "google project",
    ]
    assert all(ANSWER[item.start_offset:item.end_offset] == item.text for item in claims)


@pytest.mark.asyncio
async def test_atomizes_compound_claim_returned_as_one_span() -> None:
    extractor = ClaimExtractor(StubGateway([claim(ANSWER)]))  # type: ignore[arg-type]

    claims = await extractor.extract(ANSWER)

    assert [item.text for item in claims] == [
        "durgesh has worked on chain logistic project",
        "dr reddy",
        "google project",
    ]


@pytest.mark.asyncio
async def test_provider_failure_fallback_still_atomizes_coordinated_list() -> None:
    class FailingGateway:
        async def generate_structured(self, **_: object) -> ClaimExtractionResult:
            raise RuntimeError("provider unavailable")

    extractor = ClaimExtractor(FailingGateway())  # type: ignore[arg-type]

    claims = await extractor.extract(ANSWER)

    assert [item.text for item in claims] == [
        "durgesh has worked on chain logistic project",
        "dr reddy",
        "google project",
    ]
