"""Account, sign-up, profile and portfolio."""

from app.modules.assistant.guidance.guides.guide import Guide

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
        "Open My profile. In Personal details, select Edit. Update your personal information, phone number or current address and save your changes. For the address, choose the Dzongkhag first, then the smaller places within it.",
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
    Guide(
        "dashboard.overview",
        "Use the VMIS dashboard",
        "Open Dashboard for a summary of your work. Volunteers can find open opportunities, "
        "upcoming registrations, service hours and their profile. Staff dashboard links "
        "depend on the signed-in account's assignments and permissions.",
        "dashboard.overview",
    ),
    Guide(
        "account.sign_in",
        "Sign in, verify email, or recover access",
        "Use your account credentials to sign in. If VMIS asks you to verify your email, "
        "enter the code emailed to the address you registered with. Check spam and the "
        "address shown on the screen, then use Resend when available. If you receive an "
        "account recovery email, open its link to set your password. Never share a code, "
        "password or recovery link in chat.",
        "account.sign_in",
    ),
    Guide(
        "onboarding.register",
        "Register as a volunteer or apply as a coordinator",
        "Choose Volunteer, Cluster Coordinator or Dzongkhag Coordinator on the registration "
        "page. Follow the prompts for account verification and personal details. "
        "Coordinator applicants select an Organization / Institution or Dzongkhag as "
        "appropriate and submit an application for review. If you already have an account, "
        "sign in and use My coordinator applications to apply where available.",
        "onboarding.register",
    ),
    Guide(
        "onboarding.participation",
        "Complete participation setup and submit guardian consent",
        "Open My profile to check your participation requirements, including profile "
        "details, email verification and any required affiliation. If consent is required, "
        "choose Manage consent, upload the signed document and check its review status. "
        "Follow any revision instructions before resubmitting. Event registration remains "
        "subject to your current eligibility and the event's requirements.",
        "onboarding.participation",
        permissions=("profile.read",),
    ),
    Guide(
        "profile.affiliations",
        "Join, manage or propose an Organization / Institution",
        "Open My Organizations / Institutions to review memberships and requests. Search "
        "for an existing Organization / Institution and request to join. If you cannot find "
        "it, use the proposal option where available and track the decision. For eligible "
        "active memberships, you can set a primary affiliation or leave using the "
        "membership actions.",
        "profile.affiliations",
        permissions=("profile.read",),
    ),
    Guide(
        "profile.portfolio",
        "View and update your private portfolio",
        "Open My profile to review personal details, education, programme information, "
        "Organizations / Institutions and participation. Use the edit action for the "
        "section you want to update. Use My Skills & Achievements to submit evidence for "
        "review.",
        "profile",
        permissions=("profile.read",),
    ),
    Guide(
        "portfolio.submit",
        "Submit or revise skills and achievements",
        "Open My Skills & Achievements and start a new record. Choose the appropriate skill "
        "or achievement category, enter the details and attach supporting evidence when "
        "requested. Submit it for review and check the status on the record. If changes are "
        "requested, read the reviewer comments, update the record and resubmit.",
        "portfolio.submit",
        permissions=("portfolio_records.manage_own",),
    ),
    Guide(
        "portfolio.review",
        "Review volunteer skills and achievements",
        "Open Reviews & Requests, then Skills & Achievements. Filter the review queue by "
        "status and open a record within your scope. Check its details and attached "
        "evidence, then use the available decision action to approve, request revisions or "
        "reject. Include a reason where required.",
        "portfolio.review",
        any_permissions=("portfolio_records.read_all", "portfolio_records.read_scoped"),
    ),
    Guide(
        "portfolio.policy",
        "Configure skills and achievements review",
        "Open Portfolio Review Settings to review the current policy for skill and "
        "achievement submissions. With settings write access, use the available controls to "
        "adjust review behavior, limits and evidence requirements, then save. Use "
        "Achievement Categories to manage the category choices.",
        "portfolio.policy",
        permissions=("portfolio_records.settings.read",),
    ),
)
