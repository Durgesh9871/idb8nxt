import uuid

import pytest

from backend.repositories.verification import VerificationRepository
from backend.services.verification_history import VerificationHistoryService


@pytest.mark.asyncio
async def test_stats_aggregate_all_claims_and_runs(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_rows(*_: object) -> list[tuple[str, int, dict]]:
        return [
            ("SUPPORTED", 2, {"SUPPORTED": 2}),
            ("NEEDS_REVIEW", 3, {"SUPPORTED": 1, "UNSUPPORTED": 2}),
        ]

    monkeypatch.setattr(VerificationRepository, "list_stats_rows", staticmethod(fake_rows))

    result = await VerificationHistoryService().stats(
        object(),  # type: ignore[arg-type]
        guest_session_id=uuid.uuid4(),
    )

    assert result.total_runs == 2
    assert result.total_claims == 5
    assert result.supported_claims == 3
    assert result.supported_claim_percentage == 60.0
    assert result.needs_review_runs == 1
    assert result.verdict_distribution == {"SUPPORTED": 1, "NEEDS_REVIEW": 1}


def test_answer_preview_is_normalized_and_bounded() -> None:
    answer = "  A first claim.\n\n" + ("x" * 300)

    preview = VerificationHistoryService._preview(answer, limit=40)

    assert "\n" not in preview
    assert len(preview) == 40
    assert preview.endswith("…")
