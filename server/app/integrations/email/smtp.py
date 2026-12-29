import asyncio
import ssl
from email.message import EmailMessage

from aiosmtplib import SMTP
from aiosmtplib.errors import (
    SMTPAuthenticationError,
    SMTPException,
    SMTPRecipientsRefused,
    SMTPResponseException,
    SMTPSenderRefused,
)

from app.core.config import Settings
from app.integrations.email.base import EmailDeliveryError


class SMTPTransport:
    """Bounded reusable TLS connections; credentials/provider replies never enter logs."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self.slots: asyncio.Queue[SMTP | None] = asyncio.Queue(
            settings.email_worker_concurrency
        )
        for _ in range(settings.email_worker_concurrency):
            self.slots.put_nowait(None)

    def client(self) -> SMTP:
        authenticated = self.settings.email_smtp_auth == "PASSWORD"
        return SMTP(
            hostname=self.settings.email_smtp_host,
            port=self.settings.email_smtp_port,
            username=self.settings.email_smtp_username if authenticated else None,
            password=self.settings.email_smtp_password.get_secret_value()
            if authenticated and self.settings.email_smtp_password
            else None,
            use_tls=self.settings.email_smtp_security == "TLS",
            start_tls=self.settings.email_smtp_security == "STARTTLS",
            tls_context=ssl.create_default_context(),
            validate_certs=True,
            timeout=self.settings.email_smtp_timeout_seconds,
        )

    async def send(self, message: EmailMessage) -> None:
        client = await self.slots.get()
        connected = False
        try:
            async with asyncio.timeout(self.settings.email_smtp_timeout_seconds):
                if client is None:
                    client = self.client()
                if not client.is_connected:
                    await client.connect()
                connected = True
                refused, _ = await client.send_message(message)
                if refused:
                    raise EmailDeliveryError("SMTP_RECIPIENT_REJECTED", False)
        except BaseException as error:
            if client:
                client.close()
            client = None
            if isinstance(error, SMTPAuthenticationError):
                raise EmailDeliveryError("SMTP_AUTH_ERROR", False) from None
            if isinstance(error, SMTPRecipientsRefused):
                raise EmailDeliveryError(
                    "SMTP_RECIPIENT_REJECTED",
                    any(r.code < 500 for r in error.recipients),
                ) from None
            if isinstance(error, SMTPResponseException):
                # Classify stable enhanced codes without logging provider replies.
                if self.settings.email_smtp_host in {
                    "smtp.gmail.com",
                    "smtp-relay.gmail.com",
                }:
                    reply = str(error.message)
                    if "5.4.5" in reply:
                        raise EmailDeliveryError("SMTP_DAILY_LIMIT") from None
                    if error.code == 421 and "4.7." in reply:
                        raise EmailDeliveryError("SMTP_THROTTLED") from None
                # Nothing was offered to the server, so this is never one message's fault.
                if not connected:
                    raise EmailDeliveryError("SMTP_UNREACHABLE") from None
                # Every message uses this address; 552 only means one is too large.
                if isinstance(error, SMTPSenderRefused) and error.code != 552:
                    raise EmailDeliveryError("SMTP_SENDER_REJECTED", False) from None
                raise EmailDeliveryError(
                    "SMTP_TEMPORARY" if error.code < 500 else "SMTP_REJECTED",
                    error.code < 500,
                ) from None
            if isinstance(error, (SMTPException, OSError, TimeoutError)):
                raise EmailDeliveryError(
                    "SMTP_UNAVAILABLE" if connected else "SMTP_UNREACHABLE"
                ) from None
            raise
        finally:
            self.slots.put_nowait(client)

    async def close(self) -> None:
        while not self.slots.empty():
            client = self.slots.get_nowait()
            if client:
                client.close()
