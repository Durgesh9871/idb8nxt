import hashlib
import secrets


def generate_guest_token() -> str:
    """Create a cryptographically secure token for the browser cookie."""
    return secrets.token_urlsafe(32)


def hash_guest_token(token: str) -> str:
    """Create the SHA-256 value that is stored in PostgreSQL."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
