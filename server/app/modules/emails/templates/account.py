"""Account emails."""

import re
from datetime import datetime

from app.modules.emails.templates.formatting import EmailTemplate, readable_expiry


def verification_email(code: str, expires_at: datetime) -> EmailTemplate:
    if not re.fullmatch(r"[0-9]{6}", code):
        raise ValueError("Verification email requires six numeric digits")
    return EmailTemplate(
        subject="Your VMIS verification code",
        title="Verify your email address",
        preheader="Enter your code in VMIS to finish verifying your email address.",
        paragraphs=(
            "Thank you for joining VMIS. To confirm that this email address belongs to you, enter the code below on the verification page you already have open.",
        ),
        code=code,
        code_hint=f"This code works once and expires at {readable_expiry(expires_at)}. If it expires, you can request a new one on the verification page.",
        note="Do not share this code. YDF staff will not ask you for it. If you did not request it, you can ignore this email.",
    )


def account_action_email(
    purpose: str, action_url: str, expires_at: datetime
) -> EmailTemplate:
    hint = f"This link works once and expires at {readable_expiry(expires_at)}."
    if purpose == "INVITATION":
        return EmailTemplate(
            subject="You're invited to join VMIS",
            title="Welcome to VMIS",
            preheader="Your account is ready. Choose a password to get started.",
            paragraphs=(
                "You have been invited to join VMIS, the Volunteer Management Information System of Bhutan Youth Development Fund (YDF).",
                "VMIS is where Young Volunteers In Action is organised. You can use it to keep your profile up to date, follow events and receive updates from YDF.",
                "Your account is ready. Choose a password to finish setting it up.",
            ),
            action_url=action_url,
            action_label="Set up my account",
            code_hint=hint,
            steps_title="Getting started",
            steps=(
                "Select the button above and choose a password.",
                "Log in with this email address and your new password.",
                "Check your profile and add any missing details.",
            ),
            note="If you were not expecting this invitation, you can ignore this email. Your account will not be activated until you choose a password.",
            link_fallback=True,
        )
    if purpose != "RECOVERY":
        raise ValueError("Unknown account email purpose")
    return EmailTemplate(
        subject="Reset your VMIS password",
        title="Reset your password",
        preheader="Use this secure link to choose a new password for your VMIS account.",
        paragraphs=(
            "We received a request to reset the password for the VMIS account linked to this email address.",
            "To continue, select the button below and choose a new password. Use one that you do not use on any other website.",
        ),
        action_url=action_url,
        action_label="Reset my password",
        code_hint=hint,
        note="If you did not request a password reset, ignore this email. Your password will stay the same.",
        link_fallback=True,
    )


ACCOUNT_CONTACT = "contact YDF straight away"


RESET_PASSWORD = (
    'On the VMIS login page, choose "Forgot password" and set a new password.'
)


# Kind: (title, what happened, steps to take).
ACCOUNT_NOTICES = {
    "PASSWORD_CHANGED": (
        "Your VMIS password was changed",
        "The password for your VMIS account was changed. You have been logged out on every device, so use the new password the next time you log in.",
        (RESET_PASSWORD, f"Then {ACCOUNT_CONTACT}."),
    ),
    "TWO_FACTOR_ON": (
        "Two-factor authentication is on",
        "Two-factor authentication was turned on for your VMIS account. You now need a code from your authenticator app each time you log in.",
        (
            RESET_PASSWORD,
            f"Then {ACCOUNT_CONTACT}, because you may not be able to log in.",
        ),
    ),
    "TWO_FACTOR_OFF": (
        "Two-factor authentication is off",
        "Two-factor authentication was turned off for your VMIS account. You now need only your password to log in.",
        (
            RESET_PASSWORD,
            "Turn two-factor authentication on again in your settings.",
            f"Then {ACCOUNT_CONTACT}.",
        ),
    ),
    "EMAIL_REPLACED": (
        "Your VMIS email address was changed",
        "An administrator changed the email address of your VMIS account. This address can no longer be used to log in, and VMIS will not send any more email here.",
        (f"If you did not ask for this change, {ACCOUNT_CONTACT}.",),
    ),
    "DEACTIVATED": (
        "Your VMIS account was deactivated",
        "An administrator deactivated your VMIS account. You cannot log in while it is deactivated. Your records are kept.",
        (f"If you think this is a mistake, {ACCOUNT_CONTACT}.",),
    ),
    "REACTIVATED": (
        "Your VMIS account is active again",
        "An administrator reactivated your VMIS account. You can log in again as before.",
        (
            'If you have forgotten your password, choose "Forgot password" on the VMIS login page.',
        ),
    ),
    "DELETED_BY_ADMIN": (
        "Your VMIS account was deleted",
        "An administrator deleted your VMIS account, so you can no longer log in. YDF keeps some records of your past activities.",
        (f"If you think this is a mistake, {ACCOUNT_CONTACT}.",),
    ),
    "DELETED_BY_OWNER": (
        "Your VMIS account was deleted",
        "Your VMIS account was deleted from its security settings, so you can no longer log in. YDF keeps some records of your past activities.",
        (f"{ACCOUNT_CONTACT[:1].upper()}{ACCOUNT_CONTACT[1:]}.",),
    ),
    "USERNAME_CHANGED": (
        "Your VMIS username was changed",
        "An administrator changed the username of your VMIS account. The old username no longer works. You can still log in with this email address.",
        (
            "Your new username is shown in your account settings.",
            f"If you did not expect this change, {ACCOUNT_CONTACT}.",
        ),
    ),
    "RECOVERY_CODE_USED": (
        "A recovery code was used to log in",
        "Someone logged in to your VMIS account with one of your recovery codes instead of your authenticator app. That code cannot be used again.",
        (
            RESET_PASSWORD,
            "Turn two-factor authentication off and on again in your settings, so that you get new recovery codes.",
            f"Then {ACCOUNT_CONTACT}.",
        ),
    ),
}


# The person normally did these, so the email is a check that it really was them.
OWN_ACCOUNT_CHANGES = {
    "PASSWORD_CHANGED",
    "TWO_FACTOR_ON",
    "TWO_FACTOR_OFF",
    "DELETED_BY_OWNER",
    "RECOVERY_CODE_USED",
}


def account_notice_email(notice: str, occurred_at: datetime) -> EmailTemplate:
    """No button, code or link: people should never sign in from a security email."""
    title, summary, steps = ACCOUNT_NOTICES[notice]
    own_change = notice in OWN_ACCOUNT_CHANGES
    return EmailTemplate(
        subject=title,
        title=title,
        preheader=summary,
        paragraphs=(
            summary,
            *(("If this was you, you do not need to do anything.",) * own_change),
        ),
        facts=(("When", readable_expiry(occurred_at)),),
        steps=steps,
        steps_title="If this was not you" if own_change else "What to do next",
        note="This is a security message about your account, so it cannot be turned off. YDF staff will never ask you for your password or codes.",
    )
