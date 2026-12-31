"""People, Organizations / Institutions and onboarding."""

from app.modules.assistant.guidance.guides.guide import Guide

GUIDES = (
    Guide(
        "people.volunteers",
        "Find volunteers in the directory",
        "Open People, then Volunteers. Search the directory and open a volunteer to see the "
        "profile and programme information available within your scope. Use the available "
        "filters to narrow your list. Personal records and evidence remain subject to "
        "record-level access.",
        "people.volunteers",
        any_permissions=("volunteers.read_all", "volunteers.read_scoped"),
    ),
    Guide(
        "people.shortlists",
        "Build and manage a volunteer shortlist",
        "Open Volunteer Shortlisting. Create or open a shortlist, set the relevant criteria "
        "and review matches within your scope. Use the candidate actions to add or update "
        "selections. To use Vimo, open the assistant and describe the volunteers you need. "
        "Choose or create a shortlist, review Vimo's criteria and preview the selection. "
        "Confirm to save the result, then view the roster or download the PDF in the chat.",
        "people.shortlists",
        version=2,
        any_permissions=("volunteers.read_all", "volunteers.read_scoped"),
    ),
    Guide(
        "people.coordinators",
        "View coordinator assignments and manage appointments",
        "Open People, then Coordinators to browse current assignments. Open an entry to "
        "review its details. Authorized users can appoint an eligible coordinator to an "
        "Organization / Institution or Dzongkhag or deactivate an assignment using the "
        "available actions.",
        "people.coordinators",
        permissions=("coordinators.assignments.read",),
    ),
    Guide(
        "people.public_profile",
        "Edit and submit a public coordinator profile",
        "If you hold an eligible active coordinator assignment, open My public coordinator "
        "profile. Review your assignments, edit public profile details, preview what "
        "visitors can see and submit your changes for review. Directory visibility depends "
        "on approval and a current eligible assignment.",
        "people.public_profile",
        permissions=("coordinators.assignments.read",),
    ),
    Guide(
        "people.public_directory",
        "Find a public coordinator",
        "Open the public Coordinators directory and browse the published profiles. Use the "
        "available filters to find an assignment or area and open a visible coordinator's "
        "profile.",
        "people.public_directory",
    ),
    Guide(
        "people.public_review",
        "Review public coordinator profiles",
        "Open Coordinators, then Public Profiles if that review option is available. Open a "
        "submitted profile, review the proposed public information and use the available "
        "approval or revision actions. Published visibility also depends on an active "
        "appointment.",
        "people.public_review",
        permissions=(
            "coordinators.assignments.read",
            "coordinators.assignments.manage",
        ),
    ),
    Guide(
        "people.coordinator_shortlists",
        "Create and manage coordinator shortlists",
        "Open Coordinators and use its shortlisting option if available. Open or create a "
        "shortlist, set the criteria and review candidates within your scope. Use the "
        "candidate actions to manage the selection.",
        "people.coordinators",
        permissions=("coordinators.assignments.read",),
    ),
    Guide(
        "people.applicant",
        "Apply for a coordinator role and track a decision",
        "Open My coordinator applications to start a Cluster Coordinator or Dzongkhag "
        "Coordinator application. Select the relevant Organization / Institution or "
        "Dzongkhag, complete the requirements and submit. Reopen your application to track "
        "its status or respond to a revision request. Administrator accounts cannot hold "
        "a coordinator appointment, so they cannot apply.",
        "people.applicant",
        version=2,
    ),
    Guide(
        "people.application_review",
        "Review coordinator applications",
        "From Reviews & Requests, open Coordinator Applications and select a submission. "
        "Check the applicant, requested appointment and prerequisites. If you have decision "
        "access, use the available review action. Approval grants the associated role and "
        "assignment.",
        "people.application_review",
        permissions=("coordinators.applications.read_all",),
    ),
    Guide(
        "organizations.directory",
        "Find and manage Organizations / Institutions",
        "Open People, then Organizations / Institutions. Search, filter or open a record to "
        "review its type, location and details. Authorized managers can add or edit a "
        "record and change its status. Linked activity can restrict deletion.",
        "organizations.directory",
        permissions=("organizations.read",),
    ),
    Guide(
        "organizations.requests",
        "Review Organization / Institution proposals",
        "Open Reviews & Requests, then Organization / Institution Requests. Review the "
        "proposed name, location and supporting information. Use the available decision "
        "actions to resolve the request or request revisions. Approval resolves the "
        "Organization / Institution request. Coordinator appointment follows its own "
        "application process.",
        "organizations.requests",
        any_permissions=(
            "organizations.requests.read_all",
            "organizations.requests.read_scoped",
        ),
    ),
    Guide(
        "organizations.memberships",
        "Review Organization / Institution membership requests",
        "Open Membership Requests to find applicants within your current assignments. "
        "Review a request and use the available decision action. The applicant can track "
        "the decision under My Organizations / Institutions.",
        "organizations.memberships",
        permissions=("organizations.memberships.read_scoped",),
    ),
    Guide(
        "onboarding.consent_review",
        "Verify volunteer consent documents",
        "Open Reviews & Requests, then Consent Verification. Open a record in your scope "
        "and review its private supporting document. If you have review access, verify it, "
        "request revisions or reject using the available actions and record a reason when "
        "required.",
        "onboarding.consent_review",
        any_permissions=(
            "volunteers.consents.read_all",
            "volunteers.consents.read_scoped",
        ),
    ),
    Guide(
        "onboarding.settings",
        "Configure participation and onboarding requirements",
        "Open Onboarding Settings to review current account, participation, affiliation and "
        "consent rules. If you can manage settings, update the relevant policy fields and "
        "save. Requirements shown to applicants depend on the active policy.",
        "onboarding.settings",
        permissions=("onboarding.settings.read",),
    ),
)
