import asyncio

from sqlalchemy import select

from backend.database.model import GuestSession
from backend.database.session import AsyncSessionLocal
from backend.repositories.document import DocumentRepository
from backend.services.answer_verification import answer_verification_service


DEMO_ANSWER = (
    "ID8NXT sells personal information to advertisers. "
    "A person may opt out of promotional updates at any time."
)


async def main() -> None:
    async with AsyncSessionLocal() as db:
        document = await DocumentRepository.find_system_by_filename(
            db,
            "privacy_policy.txt",
        )
        if document is None:
            raise RuntimeError("System privacy_policy.txt was not found.")
        guest = await db.scalar(select(GuestSession).limit(1))
        if guest is None:
            raise RuntimeError("Create a guest session before running this test.")
        result = await answer_verification_service.verify(
            db,
            guest_session_id=guest.id,
            document_id=document.id,
            answer_text=DEMO_ANSWER,
        )
        print(result.model_dump_json(indent=2))


if __name__ == "__main__":
    asyncio.run(main())
