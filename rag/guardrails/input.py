import re

from config import settings


_CONTROL_CHARACTERS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def validate_text(value: str, *, field_name: str, max_characters: int) -> str:
    clean = value.strip()
    if not clean:
        raise ValueError(f"{field_name} cannot be empty.")
    if len(clean) > max_characters:
        raise ValueError(f"{field_name} exceeds the {max_characters}-character limit.")
    if _CONTROL_CHARACTERS.search(clean):
        raise ValueError(f"{field_name} contains unsupported control characters.")
    return clean


def validate_query(query: str) -> str:
    return validate_text(
        query, field_name="Query", max_characters=settings.max_query_characters
    )


def validate_answer(answer: str) -> str:
    return validate_text(
        answer, field_name="Answer", max_characters=settings.max_answer_characters
    )
