"""Version-controlled help content. Review against the UI before publishing."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Guide:
    id: str
    title: str
    content: str
    route_key: str
    permissions: tuple[str, ...] = ()
    version: int = 1


# Only routes in this mapping can be returned as navigation links.
ROUTES = {
    "security": "/dashboard/settings/security",
    "account": "/dashboard/settings",
    "username": "/dashboard/settings/edit",
    "profile": "/dashboard/profile",
    "identity": "/dashboard/profile/identity",
    "photo": "/dashboard/profile/photo",
    "personal": "/dashboard/profile/edit",
    "bio": "/dashboard/profile/bio",
    "programme": "/dashboard/profile/programme",
}

GUIDES = (
    Guide(
        "account.change_password",
        "Change your password",
        "Open Account settings, select Security, and find Change password. Enter your current password, your new password and confirmation, then select Change password. Use 12–128 characters and choose a different password from the current one. Changing the password signs you out on all devices; sign in again with the new password. Never share passwords in chat.",
        "security",
    ),
    Guide(
        "account.change_username",
        "Change your username",
        "Open Account settings and choose Change username. Enter an available username and select Save changes. The username can contain 3–100 ASCII letters, numbers, dots, underscores or hyphens. Availability is checked while typing; the server checks again when saving.",
        "username",
        ("profile.read", "profile.update"),
    ),
    Guide(
        "account.change_email",
        "Change your sign-in email address",
        "Your sign-in email is shown in Account settings. Contact an administrator to change your sign-in email address.",
        "account",
    ),
    Guide(
        "profile.overview",
        "View your profile",
        "Open My profile to see your personal details, contact information, experience, Organization / Institution and available programme information. The sections and actions available depend on your account and permissions.",
        "profile",
        ("profile.read",),
    ),
    Guide(
        "profile.edit_name",
        "Edit your profile name",
        "Open My profile, select Edit name, change the relevant name fields and save your changes.",
        "identity",
        ("profile.read", "profile.update"),
    ),
    Guide(
        "profile.edit_photo",
        "Change your profile photo",
        "Open My profile and select Change photo. Choose an image, review it and save your changes. You can also remove your existing photo. The photo action is available when your account has permission to upload files.",
        "photo",
        ("profile.read", "profile.update", "files.upload"),
    ),
    Guide(
        "profile.edit_personal",
        "Edit personal details, phone and address",
        "Open My profile. In Personal details, select Edit. Update your personal information, phone number or current address and save your changes. Location options depend on the selected country.",
        "personal",
        ("profile.read", "profile.update"),
    ),
    Guide(
        "profile.edit_bio",
        "Edit your profile introduction",
        "Open My profile. In About me, select Edit, update your short introduction and save your changes.",
        "bio",
        ("profile.read", "profile.update"),
    ),
    Guide(
        "profile.edit_experience",
        "Edit education and experience",
        "Open My profile. In Experience & education, select Edit. Update the available education, qualification or experience fields and save your changes.",
        "programme",
        ("profile.read", "profile.update"),
    ),
)
