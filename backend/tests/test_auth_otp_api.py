"""HTTP tests for password and email OTP authentication and session lifecycle."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest

from app.core.permissions import UserRole
from app.core.security import hash_session_token
from app.models.ops import AuditLog
from app.models.user import OtpChallenge, Session, User
from tests.conftest import (
    CapturingOtpDeliveryProvider,
    build_test_client,
    make_test_settings,
    make_user,
)

PASSWORD = "test-account-password"


class _ScalarResult:
    def __init__(self, value: Any) -> None:
        self._value = value

    def scalar_one(self) -> Any:
        return self._value

    def scalar_one_or_none(self) -> Any:
        return self._value


class _AuthFakeSession:
    """In-memory async session backing OTP & session unit/API tests."""

    def __init__(self, users: list[User]) -> None:
        self.users: dict[UUID, User] = {u.id: u for u in users}
        self.challenges: list[OtpChallenge] = []
        self.sessions: dict[UUID, Session] = {}
        self.audit_logs: list[AuditLog] = []
        self.rowcount = 0

    def add(self, obj: Any) -> None:
        now = datetime.now(UTC)
        if getattr(obj, "id", None) is None:
            obj.id = uuid4()
        if getattr(obj, "created_at", None) is None:
            obj.created_at = now
        if isinstance(obj, OtpChallenge):
            self.challenges.append(obj)
        elif isinstance(obj, Session):
            self.sessions[obj.id] = obj
        elif isinstance(obj, AuditLog):
            self.audit_logs.append(obj)

    async def flush(self) -> None:
        return None

    async def commit(self) -> None:
        return None

    async def rollback(self) -> None:
        return None

    async def get(self, model: type[Any], key: UUID, *, with_for_update: bool = False) -> Any:
        if model is User:
            return self.users.get(key)
        if model is Session:
            return self.sessions.get(key)
        return None

    async def execute(self, stmt: Any) -> _ScalarResult:
        sql = str(stmt)
        params = stmt.compile().params

        # Rate-limit cooldown lookup on otp_challenges.created_at
        if "SELECT otp_challenges.created_at" in sql:
            dest = str(params["destination_1"]).lower()
            purpose = params["purpose_1"]
            cutoff = params["created_at_1"]
            matching = [
                c.created_at
                for c in self.challenges
                if c.destination.lower() == dest
                and c.purpose == purpose
                and c.created_at > cutoff
            ]
            return _ScalarResult(max(matching) if matching else None)

        # Rate-limit count queries on otp_challenges
        if "count(otp_challenges.id)" in sql:
            cutoff = params["created_at_1"]
            if "destination_1" in params:
                dest = str(params["destination_1"]).lower()
                count = sum(
                    1
                    for c in self.challenges
                    if c.destination.lower() == dest and c.created_at >= cutoff
                )
                return _ScalarResult(count)
            ip = params.get("request_ip_1")
            count = sum(
                1
                for c in self.challenges
                if c.request_ip == ip and c.created_at >= cutoff
            )
            return _ScalarResult(count)

        # Invalidate open OTP challenges before inserting a new one
        if sql.startswith("UPDATE otp_challenges"):
            dest = str(params["destination_1"]).lower()
            purpose = params["purpose_1"]
            inv_at = params["invalidated_at"]
            for c in self.challenges:
                if (
                    c.destination.lower() == dest
                    and c.purpose == purpose
                    and c.consumed_at is None
                    and c.invalidated_at is None
                ):
                    c.invalidated_at = inv_at
            return _ScalarResult(None)

        # Lookup user by email
        if "FROM users" in sql and "email_1" in params:
            email = str(params["email_1"]).lower()
            user = next(
                (
                    u
                    for u in self.users.values()
                    if u.email.lower() == email and u.deleted_at is None
                ),
                None,
            )
            return _ScalarResult(user)

        # Lookup open OTP challenge for verification
        if "FROM otp_challenges" in sql and "destination_1" in params:
            dest = str(params["destination_1"]).lower()
            purpose = params["purpose_1"]
            challenge = next(
                (
                    c
                    for c in reversed(self.challenges)
                    if c.destination.lower() == dest
                    and c.purpose == purpose
                    and c.consumed_at is None
                    and c.invalidated_at is None
                ),
                None,
            )
            return _ScalarResult(challenge)

        # Lookup session by refresh token hash
        if "FROM sessions" in sql and "token_hash_1" in params:
            token_hash = params["token_hash_1"]
            session = next(
                (s for s in self.sessions.values() if s.token_hash == token_hash),
                None,
            )
            return _ScalarResult(session)

        # Revoke session on logout
        if sql.startswith("UPDATE sessions"):
            sid = params.get("id_1")
            if sid and sid in self.sessions and self.sessions[sid].revoked_at is None:
                self.sessions[sid].revoked_at = params["revoked_at"]
                self.sessions[sid].revoke_reason = params["revoke_reason"]
            return _ScalarResult(None)

        raise AssertionError(f"Unhandled fake query: {sql}")


@pytest.mark.asyncio
async def test_otp_full_lifecycle_refresh_and_revocation() -> None:
    settings = make_test_settings(otp_resend_cooldown_seconds=60)
    otp_capture = CapturingOtpDeliveryProvider()
    pending_admin = make_user(
        email="sara@neuroai.example",
        first_name="Sara", last_name="Ahmed",
        role=UserRole.ADMIN.value,
        status="pending",
    )
    fake_db = _AuthFakeSession([pending_admin])

    async def override_db():
        yield fake_db

    async for client in build_test_client(
        settings=settings, db_override=override_db, otp_provider=otp_capture
    ):
        # 1. Unknown email gets identical generic 200 without dispatching email
        unknown_resp = await client.post(
            "/api/v1/auth/otp/request",
            json={"email": "nobody@neuroai.example"},
        )
        assert unknown_resp.status_code == 200
        assert len(otp_capture.sent) == 0

        # 2. Eligible pending staff receives OTP and generic response matches
        req_resp = await client.post(
            "/api/v1/auth/otp/request",
            json={"email": "sara@neuroai.example"},
        )
        assert req_resp.status_code == 200
        assert req_resp.json()["message"] == unknown_resp.json()["message"]
        assert "X-Request-ID" in req_resp.headers
        assert req_resp.headers["X-Content-Type-Options"] == "nosniff"
        assert len(otp_capture.sent) == 1
        otp_code = otp_capture.sent[0]["code"]

        # 3. Immediate resend hits 429 cooldown rate limit
        cooldown_resp = await client.post(
            "/api/v1/auth/otp/request",
            json={"email": "sara@neuroai.example"},
        )
        assert cooldown_resp.status_code == 429
        assert cooldown_resp.json()["error"]["code"] == "RATE_LIMITED"
        assert "Retry-After" in cooldown_resp.headers

        # 4. Verify OTP activates pending account and issues JWT + refresh token
        verify_resp = await client.post(
            "/api/v1/auth/otp/verify",
            json={"email": "sara@neuroai.example", "code": otp_code, "password": PASSWORD},
        )
        assert verify_resp.status_code == 200
        tokens = verify_resp.json()
        assert tokens["user"]["status"] == "active"
        assert tokens["user"]["role"] == "admin"
        assert tokens["user"]["firstName"] == "Sara"
        assert tokens["user"]["lastName"] == "Ahmed"
        assert "passwordHash" not in tokens["user"]
        assert pending_admin.password_hash is not None
        assert pending_admin.password_hash != PASSWORD
        access_token = tokens["accessToken"]
        refresh_token = tokens["refreshToken"]

        # 5. Replaying consumed OTP is rejected (single-use)
        replay_resp = await client.post(
            "/api/v1/auth/otp/verify",
            json={"email": "sara@neuroai.example", "code": otp_code, "password": PASSWORD},
        )
        assert replay_resp.status_code == 401

        # 6. /me works with valid Bearer token
        me_resp = await client.get(
            "/api/v1/auth/me", headers={"Authorization": f"Bearer {access_token}"}
        )
        assert me_resp.status_code == 200
        assert me_resp.json()["email"] == "sara@neuroai.example"

        # 7. Refresh rotates refresh token and rejects old refresh token
        refresh_resp = await client.post(
            "/api/v1/auth/refresh", json={"refreshToken": refresh_token}
        )
        assert refresh_resp.status_code == 200
        rotated = refresh_resp.json()
        assert rotated["refreshToken"] != refresh_token
        old_refresh_resp = await client.post(
            "/api/v1/auth/refresh", json={"refreshToken": refresh_token}
        )
        assert old_refresh_resp.status_code == 401

        # 8. Logout revokes session so existing JWT immediately fails with 401
        logout_resp = await client.post(
            "/api/v1/auth/logout",
            headers={"Authorization": f"Bearer {rotated['accessToken']}"},
        )
        assert logout_resp.status_code == 200
        after_logout = await client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {rotated['accessToken']}"},
        )
        assert after_logout.status_code == 401

        # A fresh code cannot change the password or sign in without it.
        fake_db.challenges[-1].created_at -= timedelta(minutes=2)
        email = pending_admin.email
        new_request = await client.post("/api/v1/auth/otp/request", json={"email": email})
        assert new_request.status_code == 200
        code = otp_capture.sent[-1]["code"]
        wrong_password = await client.post(
            "/api/v1/auth/otp/verify",
            json={"email": email, "code": code, "password": "a different password"},
        )
        assert wrong_password.status_code == 401
        assert fake_db.challenges[-1].attempt_count == 1
        correct_password = await client.post(
            "/api/v1/auth/otp/verify",
            json={"email": email, "code": code, "password": PASSWORD},
        )
        assert correct_password.status_code == 200


@pytest.mark.asyncio
async def test_otp_attempt_lockout_and_strict_validation() -> None:
    settings = make_test_settings(otp_max_attempts=3, otp_resend_cooldown_seconds=0)
    otp_capture = CapturingOtpDeliveryProvider()
    admin = make_user(email="owner@neuroai.example", first_name="Imran", last_name="Siddiqui")
    fake_db = _AuthFakeSession([admin])

    async def override_db():
        yield fake_db

    async for client in build_test_client(
        settings=settings, db_override=override_db, otp_provider=otp_capture
    ):
        # Unknown extra field must be rejected with standard error envelope
        bad_payload = await client.post(
            "/api/v1/auth/otp/request",
            json={"email": "owner@neuroai.example", "unexpectedField": True},
        )
        assert bad_payload.status_code == 422
        assert bad_payload.json()["error"]["code"] == "VALIDATION_ERROR"

        await client.post(
            "/api/v1/auth/otp/request", json={"email": "owner@neuroai.example"}
        )
        valid_code = otp_capture.sent[0]["code"]
        wrong_code = "000000" if valid_code != "000000" else "999999"

        # 3 failed attempts void the challenge
        for _ in range(3):
            resp = await client.post(
                "/api/v1/auth/otp/verify",
                json={"email": "owner@neuroai.example", "code": wrong_code, "password": PASSWORD},
            )
            assert resp.status_code == 401

        # Even the previously valid code is now rejected
        final_resp = await client.post(
            "/api/v1/auth/otp/verify",
            json={"email": "owner@neuroai.example", "code": valid_code, "password": PASSWORD},
        )
        assert final_resp.status_code == 401


@pytest.mark.asyncio
async def test_expired_otp_rejected() -> None:
    settings = make_test_settings(otp_resend_cooldown_seconds=0)
    otp_capture = CapturingOtpDeliveryProvider()
    admin = make_user(email="owner@neuroai.example", first_name="Imran", last_name="Siddiqui")
    fake_db = _AuthFakeSession([admin])

    async def override_db():
        yield fake_db

    async for client in build_test_client(
        settings=settings, db_override=override_db, otp_provider=otp_capture
    ):
        await client.post(
            "/api/v1/auth/otp/request", json={"email": "owner@neuroai.example"}
        )
        valid_code = otp_capture.sent[0]["code"]
        # Force challenge expiration
        fake_db.challenges[-1].expires_at = datetime.now(UTC) - timedelta(seconds=1)

        resp = await client.post(
            "/api/v1/auth/otp/verify",
            json={"email": "owner@neuroai.example", "code": valid_code, "password": PASSWORD},
        )
        assert resp.status_code == 401
        assert "expired" in resp.json()["error"]["message"].lower()

        # Verify session token hashing helper stayed unused on failed verification
        assert len(fake_db.sessions) == 0
        assert hash_session_token("probe", "c" * 64)
