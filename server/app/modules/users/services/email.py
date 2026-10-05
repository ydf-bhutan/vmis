import logging
import smtplib
from email.message import EmailMessage
from urllib.parse import urlencode

from fastapi import HTTPException, status

from app.core.config import Settings

logger = logging.getLogger(__name__)


def send_account_link(
    settings: Settings, recipient: str, purpose: str, raw_token: str
) -> None:
    if settings.from_email is None or settings.smtp_host is None:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "Email delivery is not configured",
        )
    if bool(settings.smtp_username) != bool(settings.smtp_password):
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "Email delivery is not configured",
        )
    link = f"{settings.frontend_url}/set-password?{urlencode({'token': raw_token})}"
    action = (
        "accept your VMIS invitation"
        if purpose == "INVITATION"
        else "recover your VMIS account"
    )
    message = EmailMessage()
    message["Subject"] = "Set your VMIS password"
    message["From"] = str(settings.from_email)
    message["To"] = recipient
    message.set_content(
        f"Use the following link to {action}. This link expires in "
        f"{settings.account_action_token_hours} hours.\n\n{link}\n"
    )
    try:
        smtp_class = smtplib.SMTP_SSL if settings.smtp_port == 465 else smtplib.SMTP
        with smtp_class(settings.smtp_host, settings.smtp_port, timeout=30) as client:
            if settings.smtp_port != 465:
                client.starttls()
            if settings.smtp_username and settings.smtp_password:
                password = settings.smtp_password.get_secret_value()
                if settings.smtp_host.lower() in {
                    "smtp.gmail.com",
                    "smtp.googlemail.com",
                }:
                    # Google displays 16-character app passwords in groups.
                    password = "".join(password.split())
                client.login(
                    settings.smtp_username,
                    password,
                )
            client.send_message(message)
    except Exception as exc:
        logger.exception(
            "SMTP delivery failed for host=%s port=%s",
            settings.smtp_host,
            settings.smtp_port,
        )
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "Unable to send account email",
        ) from exc
