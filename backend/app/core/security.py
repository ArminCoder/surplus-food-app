"""Password hashing (argon2) and signed tokens (HS256) for cookie auth.

The token is a standard JWT (HS256) implemented with the standard library, so no
extra dependency is needed. Each role gets its own audience so a partner token can
never be used on an admin endpoint.
"""

import base64
import hashlib
import hmac
import json

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError

from app.core.clock import Clock, RealClock
from app.core.config import settings

_hasher = PasswordHasher()
_REAL_CLOCK = RealClock()

# Token audiences (one per role).
AUD_USER = "user"
AUD_PARTNER = "partner"
AUD_ADMIN = "admin"


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerifyMismatchError, InvalidHashError):
        return False


class TokenError(Exception):
    """Raised when a token is malformed, mis-signed, wrong-audience or expired."""


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    return base64.urlsafe_b64decode(data + "=" * (-len(data) % 4))


def _sign(signing_input: str) -> bytes:
    return hmac.new(settings.JWT_SECRET.encode(), signing_input.encode(), hashlib.sha256).digest()


def create_token(
    subject: str,
    audience: str,
    ttl_seconds: int,
    clock: Clock = _REAL_CLOCK,
) -> str:
    now = int(clock.now().timestamp())
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {"sub": subject, "aud": audience, "iat": now, "exp": now + ttl_seconds}
    header_b64 = _b64url_encode(json.dumps(header, separators=(",", ":")).encode())
    payload_b64 = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode())
    signing_input = f"{header_b64}.{payload_b64}"
    return f"{signing_input}.{_b64url_encode(_sign(signing_input))}"


def decode_token(token: str, audience: str, clock: Clock = _REAL_CLOCK) -> dict:
    parts = token.split(".")
    if len(parts) != 3:
        raise TokenError("malformed token")
    header_b64, payload_b64, sig_b64 = parts
    signing_input = f"{header_b64}.{payload_b64}"
    if not hmac.compare_digest(_sign(signing_input), _b64url_decode(sig_b64)):
        raise TokenError("bad signature")
    try:
        payload = json.loads(_b64url_decode(payload_b64))
    except (ValueError, json.JSONDecodeError) as exc:
        raise TokenError("bad payload") from exc
    if payload.get("aud") != audience:
        raise TokenError("wrong audience")
    if int(clock.now().timestamp()) >= int(payload.get("exp", 0)):
        raise TokenError("expired")
    return payload
