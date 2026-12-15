"""Passwordless OTP email delivery via Console, Mailpit, or Postmark."""

from __future__ import annotations

import asyncio
import logging
import smtplib
import sys
from email.message import EmailMessage
from typing import Protocol

import httpx

from app.core.config import Settings
from app.core.exceptions import ExternalServiceError

logger = logging.getLogger(__name__)
OTP_EMAIL_SUBJECT = "Your NeuroAI Verification Code"


def _otp_email_text(code: str, ttl_minutes: int) -> str:
    return (
        f"Your one-time verification code is {code}. "
        f"It expires in {ttl_minutes} minutes. "
        "If you did not request this code, you can ignore this email."
    )


class OtpDeliveryProvider(Protocol):
    """Protocol implemented by all OTP delivery backends."""

    async def send_email_otp(self, *, recipient: str, code: str, ttl_minutes: int) -> None: ...


class ConsoleOtpDeliveryProvider:
    """Development/test provider that never calls external networks."""

    def __init__(self, *, app_env: str) -> None:
        self._app_env = app_env

    async def send_email_otp(self, *, recipient: str, code: str, ttl_minutes: int) -> None:
        if self._app_env == "production":
            raise ExternalServiceError(
                "Console OTP provider cannot be used in production."
            )
        if self._app_env == "development":
            print(
                f"\n[DEV ONLY] OTP for {recipient}: {code} (expires in {ttl_minutes}m)\n",
                file=sys.stderr,
                flush=True,
            )
        logger.info(
            "OTP email dispatched via console provider (recipient=%s, ttl=%dm)",
            recipient,
            ttl_minutes,
        )


class MailpitOtpDeliveryProvider:
    """Send OTP email to the local SMTP inbox."""

    def __init__(self, settings: Settings) -> None:
        self._host = settings.mailpit_smtp_host
        self._port = settings.mailpit_smtp_port
        self._from_email = settings.mailpit_from_email

    def _send(self, message: EmailMessage) -> None:
        with smtplib.SMTP(self._host, self._port, timeout=5) as client:
            client.send_message(message)

    async def send_email_otp(self, *, recipient: str, code: str, ttl_minutes: int) -> None:
        message = EmailMessage()
        message["From"] = self._from_email
        message["To"] = recipient
        message["Subject"] = OTP_EMAIL_SUBJECT
        message.set_content(_otp_email_text(code, ttl_minutes))

        try:
            await asyncio.to_thread(self._send, message)
        except OSError as exc:
            logger.error("Mailpit SMTP delivery error: %s", type(exc).__name__)
            raise ExternalServiceError("Unable to deliver verification email.") from exc


class PostmarkEmailDeliveryProvider:
    """Production Postmark transactional email delivery with explicit timeout."""

    def __init__(self, settings: Settings) -> None:
        if settings.postmark_server_token is None:
            raise ExternalServiceError("Postmark server token is not configured.")
        self._token = settings.postmark_server_token.get_secret_value()
        self._from_email = settings.postmark_from_email
        self._api_url = settings.postmark_api_url
        self._timeout = settings.external_http_timeout_seconds

    async def send_email_otp(self, *, recipient: str, code: str, ttl_minutes: int) -> None:
        payload = {
            "From": self._from_email,
            "To": recipient,
            "Subject": OTP_EMAIL_SUBJECT,
            "TextBody": _otp_email_text(code, ttl_minutes),
            "MessageStream": "outbound",
        }
        headers = {
            "Accept": "application/json",
            "Content-Type": "application/json",
            "X-Postmark-Server-Token": self._token,
        }
        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                response = await client.post(
                    self._api_url,
                    json=payload,
                    headers=headers,
                )
            if response.status_code >= 400:
                logger.error(
                    "Postmark rejected OTP email (status=%d)", response.status_code
                )
                raise ExternalServiceError("Unable to deliver verification email.")
        except httpx.HTTPError as exc:
            logger.error("Postmark HTTP delivery error: %s", type(exc).__name__)
            raise ExternalServiceError("Unable to deliver verification email.") from exc


def build_otp_delivery_provider(settings: Settings) -> OtpDeliveryProvider:
    """Construct the configured OTP delivery provider."""
    if settings.otp_delivery_provider == "postmark":
        return PostmarkEmailDeliveryProvider(settings)
    if settings.otp_delivery_provider == "mailpit":
        return MailpitOtpDeliveryProvider(settings)
    return ConsoleOtpDeliveryProvider(app_env=settings.app_env)
