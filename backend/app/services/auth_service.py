"""Password and email OTP authentication, revocable sessions, and JWT issuance service."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID

from anyio import CapacityLimiter, to_thread
from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.exceptions import RateLimitError, UnauthorizedError
from app.core.permissions import STAFF_ROLES, UserRole
from app.core.security import (
    create_access_token,
    generate_opaque_token,
    generate_otp_code,
    generate_salt,
    hash_otp_code,
    hash_password,
    hash_session_token,
    verify_otp_code,
    verify_password,
)
from app.models.user import OtpChallenge, Session, User
from app.schemas.auth import AuthUserOut, OtpRequestOut, TokenPairOut
from app.services.audit_service import record_audit_log
from app.services.otp_delivery import OtpDeliveryProvider

GENERIC_OTP_REQUEST_MESSAGE = (
    "If an eligible account matches that email, a 6-digit verification code has been sent."
)

_password_limiter = CapacityLimiter(4)


def _session_expiries_for_role(role: str, now: datetime, settings: Settings) -> tuple[datetime, datetime]:
    """Compute sliding idle and absolute session expiries based on role."""
    if role in {r.value for r in STAFF_ROLES}:
        idle = now + timedelta(minutes=settings.staff_session_idle_minutes)
        absolute = now + timedelta(hours=settings.staff_session_absolute_hours)
    else:
        idle = now + timedelta(days=settings.student_session_idle_days)
        absolute = now + timedelta(days=settings.student_session_absolute_days)
    return min(idle, absolute), absolute


async def _enforce_otp_rate_limits(
    db: AsyncSession,
    *,
    destination: str,
    purpose: str,
    request_ip: str | None,
    now: datetime,
    settings: Settings,
) -> None:
    """Enforce DB-backed resend cooldown, per-destination hourly/daily, and per-IP hourly caps."""
    hour_ago = now - timedelta(hours=1)
    day_ago = now - timedelta(days=1)

    if settings.otp_resend_cooldown_seconds > 0:
        cooldown_cutoff = now - timedelta(seconds=settings.otp_resend_cooldown_seconds)
        latest_res = await db.execute(
            select(OtpChallenge.created_at)
            .where(
                OtpChallenge.destination == destination,
                OtpChallenge.purpose == purpose,
                OtpChallenge.created_at > cooldown_cutoff,
            )
            .order_by(OtpChallenge.created_at.desc())
            .limit(1)
        )
        latest_created = latest_res.scalar_one_or_none()
        if latest_created is not None:
            elapsed = int((now - latest_created).total_seconds())
            retry_after = max(1, settings.otp_resend_cooldown_seconds - elapsed)
            raise RateLimitError(
                "Please wait before requesting another verification code.",
                retry_after_seconds=retry_after,
            )

    dest_hour_count = (
        await db.execute(
            select(func.count(OtpChallenge.id)).where(
                OtpChallenge.destination == destination,
                OtpChallenge.created_at >= hour_ago,
            )
        )
    ).scalar_one()
    if dest_hour_count >= settings.otp_max_requests_per_dest_hour:
        raise RateLimitError(
            "Hourly verification code limit exceeded for this destination.",
            retry_after_seconds=3600,
        )

    dest_day_count = (
        await db.execute(
            select(func.count(OtpChallenge.id)).where(
                OtpChallenge.destination == destination,
                OtpChallenge.created_at >= day_ago,
            )
        )
    ).scalar_one()
    if dest_day_count >= settings.otp_max_requests_per_dest_day:
        raise RateLimitError(
            "Daily verification code limit exceeded for this destination.",
            retry_after_seconds=86400,
        )

    if request_ip is not None:
        ip_hour_count = (
            await db.execute(
                select(func.count(OtpChallenge.id)).where(
                    OtpChallenge.request_ip == request_ip,
                    OtpChallenge.created_at >= hour_ago,
                )
            )
        ).scalar_one()
        if ip_hour_count >= settings.otp_max_requests_per_ip_hour:
            raise RateLimitError(
                "Too many verification requests from this network address.",
                retry_after_seconds=3600,
            )


async def request_email_otp(
    db: AsyncSession,
    *,
    email: str,
    purpose: str,
    request_ip: str | None,
    settings: Settings,
    delivery_provider: OtpDeliveryProvider,
) -> OtpRequestOut:
    """Create a salted HMAC-SHA256 OTP challenge and dispatch it without leaking account existence."""
    normalized_email = email.strip().lower()
    now = datetime.now(UTC)

    await _enforce_otp_rate_limits(
        db,
        destination=normalized_email,
        purpose=purpose,
        request_ip=request_ip,
        now=now,
        settings=settings,
    )

    user_result = await db.execute(
        select(User).where(User.email == normalized_email, User.deleted_at.is_(None))
    )
    user = user_result.scalar_one_or_none()
    is_eligible = user is not None and user.status in {"pending", "active"}

    code = generate_otp_code(settings.otp_code_length)
    salt = generate_salt(16)
    code_hash = hash_otp_code(
        code=code,
        salt=salt,
        destination=normalized_email,
        purpose=purpose,
        secret_key=settings.otp_hmac_secret_key.get_secret_value(),
    )

    # Void any prior open challenge to satisfy otp_challenges_open_dest_purpose_key
    await db.execute(
        update(OtpChallenge)
        .where(
            OtpChallenge.destination == normalized_email,
            OtpChallenge.purpose == purpose,
            OtpChallenge.consumed_at.is_(None),
            OtpChallenge.invalidated_at.is_(None),
        )
        .values(invalidated_at=now)
    )

    challenge = OtpChallenge(
        user_id=user.id if is_eligible and user is not None else None,
        channel="email",
        destination=normalized_email,
        purpose=purpose,
        code_salt=salt,
        code_hash=code_hash,
        attempt_count=0,
        expires_at=now + timedelta(seconds=settings.otp_ttl_seconds),
        request_ip=request_ip,
    )
    db.add(challenge)
    await db.commit()

    # Dispatch outside DB transaction so no transaction is held open across network I/O
    if is_eligible:
        await delivery_provider.send_email_otp(
            recipient=normalized_email,
            code=code,
            ttl_minutes=max(1, settings.otp_ttl_seconds // 60),
        )

    return OtpRequestOut(
        message=GENERIC_OTP_REQUEST_MESSAGE,
        expires_in_seconds=settings.otp_ttl_seconds,
        resend_after_seconds=settings.otp_resend_cooldown_seconds,
    )


async def register_student(
    db: AsyncSession,
    *,
    first_name: str,
    last_name: str,
    email: str,
    request_ip: str | None,
    settings: Settings,
    delivery_provider: OtpDeliveryProvider,
) -> OtpRequestOut:
    """Create a pending student account (if new) and send a sign-in passcode.

    An existing email gets the same response and a login passcode, and its stored name is
    left untouched, so registration never reveals or alters who already has an account.
    """
    normalized_email = email.strip().lower()

    # Rate limits run before the insert so a flood of sign-ups cannot create rows.
    await _enforce_otp_rate_limits(
        db,
        destination=normalized_email,
        purpose="sign_in",
        request_ip=request_ip,
        now=datetime.now(UTC),
        settings=settings,
    )

    # ON CONFLICT keeps concurrent or repeated registrations from raising a 409 that
    # would disclose an existing account.
    await db.execute(
        pg_insert(User)
        .values(
            email=normalized_email,
            first_name=first_name,
            last_name=last_name,
            role=UserRole.STUDENT.value,
            status="pending",
        )
        .on_conflict_do_nothing()
    )

    # Commits the new account together with the challenge.
    return await request_email_otp(
        db,
        email=normalized_email,
        purpose="sign_in",
        request_ip=request_ip,
        settings=settings,
        delivery_provider=delivery_provider,
    )


async def verify_email_otp(
    db: AsyncSession,
    *,
    email: str,
    code: str,
    password: str,
    portal: str | None,
    purpose: str,
    request_ip: str | None,
    user_agent: str | None,
    settings: Settings,
) -> TokenPairOut:
    """Atomically verify an OTP challenge, activate pending users, and create a revocable session."""
    normalized_email = email.strip().lower()
    now = datetime.now(UTC)

    challenge_res = await db.execute(
        select(OtpChallenge)
        .where(
            OtpChallenge.destination == normalized_email,
            OtpChallenge.purpose == purpose,
            OtpChallenge.consumed_at.is_(None),
            OtpChallenge.invalidated_at.is_(None),
        )
        .with_for_update()
    )
    challenge = challenge_res.scalar_one_or_none()
    if challenge is None or challenge.code_salt is None or challenge.code_hash is None:
        raise UnauthorizedError("Invalid or expired verification code.")

    if challenge.expires_at <= now:
        challenge.invalidated_at = now
        await db.commit()
        raise UnauthorizedError("Verification code has expired.")

    if challenge.attempt_count >= settings.otp_max_attempts:
        challenge.invalidated_at = now
        await db.commit()
        raise UnauthorizedError("Maximum verification attempts exceeded.")

    is_valid = verify_otp_code(
        candidate_code=code,
        salt=challenge.code_salt,
        expected_hash=challenge.code_hash,
        destination=normalized_email,
        purpose=purpose,
        secret_key=settings.otp_hmac_secret_key.get_secret_value(),
    )
    if not is_valid:
        challenge.attempt_count += 1
        if challenge.attempt_count >= settings.otp_max_attempts:
            challenge.invalidated_at = now
        await db.commit()
        raise UnauthorizedError("Invalid or expired verification code.")

    if challenge.user_id is None:
        challenge.invalidated_at = now
        await db.commit()
        raise UnauthorizedError("Invalid or expired verification code.")

    user = await db.get(User, challenge.user_id, with_for_update=True)
    if user is None or user.status not in {"pending", "active"} or user.deleted_at is not None:
        challenge.invalidated_at = now
        await db.commit()
        raise UnauthorizedError("Account is not permitted to sign in.")

    user_portal = "admin" if user.role in STAFF_ROLES else "student"
    if portal is not None and portal != user_portal:
        raise UnauthorizedError("Use the sign-in page for your account type.")

    if user.password_hash is None:
        user.password_hash = await to_thread.run_sync(
            hash_password, password, limiter=_password_limiter
        )
    elif not await to_thread.run_sync(
        verify_password, password, user.password_hash, limiter=_password_limiter
    ):
        challenge.attempt_count += 1
        if challenge.attempt_count >= settings.otp_max_attempts:
            challenge.invalidated_at = now
        await db.commit()
        raise UnauthorizedError("Incorrect password.")

    # Consume challenge and activate user inside the same atomic transaction
    challenge.consumed_at = now
    if user.email_verified_at is None:
        user.email_verified_at = now
    if user.status == "pending":
        user.status = "active"
    user.last_login_at = now

    raw_refresh_token = generate_opaque_token(32)
    refresh_hash = hash_session_token(
        raw_refresh_token, settings.session_hmac_secret_key.get_secret_value()
    )
    idle_expires_at, absolute_expires_at = _session_expiries_for_role(
        user.role, now, settings
    )

    session = Session(
        user_id=user.id,
        token_hash=refresh_hash,
        last_seen_at=now,
        idle_expires_at=idle_expires_at,
        absolute_expires_at=absolute_expires_at,
        ip=request_ip,
        user_agent=user_agent[:512] if user_agent else None,
    )
    db.add(session)
    await db.flush()

    await record_audit_log(
        db,
        actor_user_id=user.id,
        action="auth.login",
        entity_type="session",
        entity_id=session.id,
        metadata={"role": user.role, "channel": "email"},
        ip=request_ip,
    )
    await db.commit()

    access_token, expires_in = create_access_token(
        user_id=user.id,
        role=user.role,
        session_id=session.id,
        settings=settings,
    )
    return TokenPairOut(
        access_token=access_token,
        refresh_token=raw_refresh_token,
        expires_in=expires_in,
        user=AuthUserOut.model_validate(user),
    )


async def refresh_auth_session(
    db: AsyncSession,
    *,
    refresh_token: str,
    request_ip: str | None,
    settings: Settings,
) -> TokenPairOut:
    """Validate an active session by refresh token hash, rotate it, and issue a new JWT."""
    now = datetime.now(UTC)
    token_hash = hash_session_token(
        refresh_token, settings.session_hmac_secret_key.get_secret_value()
    )

    session_res = await db.execute(
        select(Session).where(Session.token_hash == token_hash).with_for_update()
    )
    session = session_res.scalar_one_or_none()
    if (
        session is None
        or session.revoked_at is not None
        or session.idle_expires_at <= now
        or session.absolute_expires_at <= now
    ):
        raise UnauthorizedError("Session is invalid, expired, or revoked.")

    user = await db.get(User, session.user_id)
    if user is None or user.status != "active" or user.deleted_at is not None:
        session.revoked_at = now
        session.revoke_reason = "suspended"
        await db.commit()
        raise UnauthorizedError("Account is inactive.")

    new_refresh_token = generate_opaque_token(32)
    new_idle, _ = _session_expiries_for_role(user.role, now, settings)
    session.token_hash = hash_session_token(
        new_refresh_token, settings.session_hmac_secret_key.get_secret_value()
    )
    session.last_seen_at = now
    session.idle_expires_at = min(new_idle, session.absolute_expires_at)
    if request_ip is not None:
        session.ip = request_ip

    await db.commit()

    access_token, expires_in = create_access_token(
        user_id=user.id,
        role=user.role,
        session_id=session.id,
        settings=settings,
    )
    return TokenPairOut(
        access_token=access_token,
        refresh_token=new_refresh_token,
        expires_in=expires_in,
        user=AuthUserOut.model_validate(user),
    )


async def logout_session(
    db: AsyncSession,
    *,
    session_id: UUID,
    actor_user_id: UUID,
    request_ip: str | None,
) -> None:
    """Immediately revoke a single server-side session."""
    now = datetime.now(UTC)
    await db.execute(
        update(Session)
        .where(Session.id == session_id, Session.revoked_at.is_(None))
        .values(revoked_at=now, revoke_reason="logout")
    )
    await record_audit_log(
        db,
        actor_user_id=actor_user_id,
        action="auth.logout",
        entity_type="session",
        entity_id=session_id,
        ip=request_ip,
    )
    await db.commit()


async def revoke_all_user_sessions(
    db: AsyncSession,
    *,
    user_id: UUID,
    reason: str,
) -> int:
    """Revoke every active session belonging to a user within the current transaction."""
    now = datetime.now(UTC)
    result = await db.execute(
        update(Session)
        .where(Session.user_id == user_id, Session.revoked_at.is_(None))
        .values(revoked_at=now, revoke_reason=reason)
    )
    return int(result.rowcount or 0)


def is_staff_role(role: str) -> bool:
    return role in {UserRole.ADMIN.value, UserRole.SUPER_ADMIN.value}
