"""Cryptographic primitives: salted HMAC-SHA256 OTP, JWT tokens, session hashing, TOTP."""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import struct
import time
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID

import jwt
from jwt import InvalidTokenError

from app.core.config import Settings
from app.core.exceptions import UnauthorizedError


@dataclass(frozen=True, slots=True)
class AccessTokenPayload:
    """Verified claims extracted from a JWT access token."""

    user_id: UUID
    role: str
    session_id: UUID
    jti: str
    expires_at: datetime


def generate_otp_code(length: int = 6) -> str:
    """Generate a cryptographically secure numeric OTP zero-padded to length."""
    upper_bound = 10**length
    return f"{secrets.randbelow(upper_bound):0{length}d}"


def generate_salt(num_bytes: int = 16) -> bytes:
    """Generate a random cryptographic salt."""
    return secrets.token_bytes(num_bytes)


def _password_digest(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(
        password.encode("utf-8"), salt=salt, n=2**15, r=8, p=3,
        maxmem=64 * 1024 * 1024, dklen=32,
    )


def hash_password(password: str) -> str:
    salt = generate_salt()
    return f"scrypt-v1${salt.hex()}${_password_digest(password, salt).hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    scheme, salt, digest = stored_hash.split("$")
    return scheme == "scrypt-v1" and hmac.compare_digest(
        _password_digest(password, bytes.fromhex(salt)), bytes.fromhex(digest)
    )


def hash_otp_code(
    *,
    code: str,
    salt: bytes,
    destination: str,
    purpose: str,
    secret_key: str,
) -> bytes:
    """Compute a salted HMAC-SHA256 digest binding code, destination, and purpose."""
    normalized_dest = destination.strip().lower().encode("utf-8")
    message = b"|".join(
        [
            salt,
            normalized_dest,
            purpose.encode("utf-8"),
            code.encode("utf-8"),
        ]
    )
    return hmac.new(
        secret_key.encode("utf-8"),
        message,
        hashlib.sha256,
    ).digest()


def verify_otp_code(
    *,
    candidate_code: str,
    salt: bytes,
    expected_hash: bytes,
    destination: str,
    purpose: str,
    secret_key: str,
) -> bool:
    """Verify an OTP candidate in constant time using hmac.compare_digest."""
    computed = hash_otp_code(
        code=candidate_code,
        salt=salt,
        destination=destination,
        purpose=purpose,
        secret_key=secret_key,
    )
    return hmac.compare_digest(computed, expected_hash)


def generate_opaque_token(num_bytes: int = 32) -> str:
    """Generate a 256-bit URL-safe opaque token for revocable refresh sessions."""
    return secrets.token_urlsafe(num_bytes)


def hash_session_token(token: str, secret_key: str) -> bytes:
    """Compute keyed HMAC-SHA256 hash of a refresh/session token."""
    return hmac.new(
        secret_key.encode("utf-8"),
        token.encode("utf-8"),
        hashlib.sha256,
    ).digest()


def verify_session_token(token: str, expected_hash: bytes, secret_key: str) -> bool:
    """Constant-time verification of a session/refresh token."""
    computed = hash_session_token(token, secret_key)
    return hmac.compare_digest(computed, expected_hash)


def create_access_token(
    *,
    user_id: UUID,
    role: str,
    session_id: UUID,
    settings: Settings,
) -> tuple[str, int]:
    """Sign a short-lived JWT access token tied to a revocable server-side session."""
    now = datetime.now(UTC)
    ttl_seconds = settings.access_token_expire_minutes * 60
    expires_at = now + timedelta(seconds=ttl_seconds)

    payload = {
        "sub": str(user_id),
        "role": role,
        "sid": str(session_id),
        "jti": secrets.token_hex(16),
        "type": "access",
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
    }
    token = jwt.encode(
        payload,
        settings.jwt_secret_key.get_secret_value(),
        algorithm=settings.jwt_algorithm,
    )
    return token, ttl_seconds


def decode_access_token(token: str, settings: Settings) -> AccessTokenPayload:
    """Decode and strictly verify a JWT access token."""
    try:
        claims = jwt.decode(
            token,
            settings.jwt_secret_key.get_secret_value(),
            algorithms=[settings.jwt_algorithm],
            audience=settings.jwt_audience,
            issuer=settings.jwt_issuer,
            options={"require": ["sub", "role", "sid", "jti", "type", "exp", "iat"]},
        )
    except InvalidTokenError as exc:
        raise UnauthorizedError("Invalid or expired access token.") from exc

    if claims.get("type") != "access":
        raise UnauthorizedError("Invalid token type.")

    try:
        user_id = UUID(str(claims["sub"]))
        session_id = UUID(str(claims["sid"]))
        expires_at = datetime.fromtimestamp(int(claims["exp"]), tz=UTC)
    except (ValueError, TypeError) as exc:
        raise UnauthorizedError("Malformed token claims.") from exc

    return AccessTokenPayload(
        user_id=user_id,
        role=str(claims["role"]),
        session_id=session_id,
        jti=str(claims["jti"]),
        expires_at=expires_at,
    )


def generate_totp_code(
    secret_b32: str,
    *,
    for_time: int | None = None,
    step_seconds: int = 30,
    digits: int = 6,
) -> tuple[str, int]:
    """Compute an RFC 6238 TOTP code and its integer time-step counter."""
    timestamp = int(time.time()) if for_time is None else for_time
    counter = timestamp // step_seconds
    padded = secret_b32.strip().upper().replace(" ", "")
    padding_needed = (-len(padded)) % 8
    key = base64.b32decode(padded + ("=" * padding_needed), casefold=True)
    msg = struct.pack(">Q", counter)
    digest = hmac.new(key, msg, hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    binary = struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF
    code = f"{binary % (10**digits):0{digits}d}"
    return code, counter


def verify_totp_code(
    secret_b32: str,
    candidate_code: str,
    *,
    last_used_step: int | None = None,
    for_time: int | None = None,
    step_seconds: int = 30,
    window: int = 1,
) -> int | None:
    """Verify a TOTP code across [-window, +window] steps with replay protection.

    Returns the matched integer time-step if valid and strictly greater than
    last_used_step; otherwise returns None.
    """
    timestamp = int(time.time()) if for_time is None else for_time
    for drift in range(-window, window + 1):
        expected, step = generate_totp_code(
            secret_b32,
            for_time=timestamp + (drift * step_seconds),
            step_seconds=step_seconds,
        )
        if hmac.compare_digest(expected, candidate_code.strip()):
            if last_used_step is not None and step <= last_used_step:
                return None
            return step
    return None
