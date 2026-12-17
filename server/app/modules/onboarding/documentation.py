"""Shared API contract wording used by route metadata and client collections."""

TAGS = frozenset(
    {
        "onboarding",
        "organizations (public)",
        "organizations (admin)",
        "organization registration requests",
        "organization memberships",
        "Volunteer onboarding (own)",
        "Volunteer consent review",
        "Scoped Volunteer directory",
        "coordinator applications",
        "coordinator assignments",
    }
)


def operation_description(path: str, method: str) -> str:
    public = path in {
        "/api/v1/organizations",
        "/api/v1/organization-types",
        "/api/v1/auth/register",
        "/api/v1/onboarding/options",
    } or path.startswith("/api/v1/organizations/")
    auth = (
        "Public endpoint. Organization discovery includes only ACTIVE canonical organizations and active types."
        if public
        else "Requires an ACTIVE account and a valid bearer access token."
    )
    if path == "/api/v1/onboarding/options":
        auth = "Public registration policy flags only. SMTP credentials and internal reviewer settings are excluded."
    elif path == "/api/v1/auth/register":
        auth = "Public registration endpoint. Register once: duplicate normalized email or username returns 409; existing users must log in. Returns 403 with code REGISTRATION_CLOSED while administrators have closed sign-ups. Public registration assigns User. Volunteer applications are submitted separately from the signed-in profile and require approval."
    elif path == "/api/v1/auth/login":
        auth = "Public login using email/password and a trusted Origin header. The account must be ACTIVE. Returns an access JWT; the opaque refresh token remains in the HttpOnly vmis_refresh cookie jar."
    elif path in {"/api/v1/auth/refresh", "/api/v1/auth/logout"}:
        auth = "Uses the most recently logged-in account's HttpOnly vmis_refresh cookie and a trusted Origin header. No bearer token body or exported refresh token is required."
    if "/me/" in path or path in {
        "/api/v1/coordinator-applications",
        "/api/v1/organization-registration-requests",
    }:
        auth += " Only the current user's records are accessible. Volunteer-specific profile, affiliation and consent submission require volunteer enrollment. Coordinator applicants can use a User account."
    if "volunteer-consents" in path:
        auth += " Requires the corresponding volunteers.consents read/review permission and current review policy. Coordinator routing requires a live organization assignment and active CLUSTER_COORDINATOR role; the primary affiliation may be pending, revision-required or active. Admin override is explicit. When coordinator routing is selected, the consent fallback may include eligible Dzongkhag coordinators. Outside-scope direct access returns 403. Consent decisions accept optional expected_updated_at to reject a stale document snapshot."
    elif "/coordinator/organization-memberships" in path:
        auth += " Requires organizations.memberships read/review permission and, under coordinator routing, a live assignment for the membership's organization, or explicit Admin membership management permission. Decisions require the current membership version; stale versions return 409. Detail exposes a safe request-scoped applicant profile without expanding general directory access."
    elif path == "/api/v1/admin/onboarding-settings":
        auth += " Requires onboarding.settings.read/update. Updates require the current version (0 before first save); routing and membership/consent requirements are audited and server-authoritative."
    elif path.startswith("/api/v1/admin/organization-registration-requests"):
        auth += " Requires the corresponding organizations.requests permission. Review is Admin-only by default; optional Dzongkhag delegation remains limited to the assigned area. Global read permission does not itself grant global approval."
    elif path.startswith("/api/v1/admin/coordinator-applications"):
        auth += " Requires the corresponding coordinators.applications read_all/approve/request_revision/reject permission."
    elif path.startswith(
        ("/api/v1/admin/volunteers", "/api/v1/coordinator/volunteers")
    ):
        auth += " Requires volunteers.read_scoped with live organization/area assignments and roles, or volunteers.read_all. Lists include one active affiliation and a current-address place name, and omit guardian data and contact details."
    elif path.startswith("/api/v1/admin/"):
        auth += " Requires the corresponding organizations lifecycle/types permission or coordinators.assignments read/manage permission."
    if path.endswith("/approve"):
        auth += " Only PENDING records can be approved. Organization approval creates/resolves a canonical organization and does not approve a coordinator. Coordinator approval requires an approved ACTIVE target, a verified active applicant by default, and atomically creates the role and scoped assignment."
        if "organization-memberships" in path:
            auth += " Affiliation approval transitions PENDING to ACTIVE without granting any coordinator role."
    elif path.endswith(("/request-revision", "/reject")):
        auth += " Only PENDING submissions can be reviewed; a nonblank comment is mandatory. Revision preserves history and allows the owner to edit and resubmit."
    elif path.endswith("/verify"):
        auth += " Only PENDING consent can become VERIFIED. This changes consent status without changing account status or granting coordinator privileges."
    elif path.endswith("/resubmit"):
        auth += " Only REVISION_REQUIRED records may be resubmitted to PENDING. Previous review actions and document references remain in history."
    elif path.endswith("/cancel"):
        auth += " Only the owner can cancel PENDING or REVISION_REQUIRED records; history is retained."
    elif method == "PATCH" and any(
        s in path
        for s in [
            "registration-requests",
            "coordinator-applications",
            "volunteer-consent",
        ]
    ):
        auth += " Editing is allowed only in REVISION_REQUIRED. Status, reviewer metadata and assignment targets cannot be patched."
    if "document-url" in path:
        auth += " Returns a short-lived private download URL only after domain authorization. Treat the URL as a secret."
    if method in {"POST", "PATCH"} and path in {
        "/api/v1/me/volunteer-consent",
        "/api/v1/coordinator-applications",
        "/api/v1/organization-registration-requests",
    }:
        auth += " Attached files must be owned, PRIVATE and READY with the exact GUARDIAN_CONSENT, COORDINATOR_DOCUMENT or ORGANIZATION_DOCUMENT purpose."
    if path.endswith("/assign"):
        auth += " Manual assignment is disabled by default and can be enabled in Onboarding Settings or via its environment default."
    if path.endswith("email-verification/request"):
        auth = "Requires a password-proven verification-only credential, or a verified full bearer identity. Queues a six-digit code through the existing email worker. Delivery requires enabled/configured email delivery. Codes expire within ten minutes and are never returned by the API. Resend cooldown is 60 seconds, with at most five requests per account per hour. QUEUED does not mean delivered."
    if path.endswith("email-verification/confirm"):
        auth = "Requires the account's verification credential. Submit verification_id and a six-digit string code. Codes are account/email-bound and single-use; five incorrect attempts exhaust a challenge. Success verifies email and invalidates earlier account credentials. Sign in normally afterward."
    if "organization-memberships" in path or "volunteer-consents" in path:
        auth += " Review reasons are sanitized HTML bounded to 2,000 normalized text characters, 12,000 HTML characters and 32 nested formatting levels. Rejection and revision require meaningful text."
    return (
        auth
        + " Errors: 401 authentication; 403 permission/scope; 404 missing/private record; 409 duplicate, invalid transition or target conflict; 422 input/policy validation; 503 unavailable required service. Lists use page/page_size (maximum 100); error responses contain detail."
    )
