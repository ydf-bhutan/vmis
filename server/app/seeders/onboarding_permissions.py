PERMISSION_DESCRIPTIONS = {
    "organizations.read": "Read canonical organizations including inactive lifecycle states.",
    "organizations.create": "Create accepted canonical organizations.",
    "organizations.update": "Update canonical organization attributes.",
    "organizations.activate": "Activate organizations.",
    "organizations.suspend": "Suspend organizations.",
    "organizations.archive": "Archive organizations while retaining history.",
    "organizations.types.manage": "Manage organization type master data.",
    "organizations.types.delete": "Permanently delete unused organization types while preserving referenced records.",
    "organizations.requests.read_all": "Read all organization registration proposals.",
    "organizations.requests.review": "Review organization proposals nationally with authorized administrative authority.",
    "organizations.requests.read_scoped": "Read organization proposals within assigned administrative areas.",
    "organizations.requests.approve": "Approve organization proposals within authorized scope.",
    "organizations.requests.reject": "Reject organization proposals within authorized scope.",
    "organizations.requests.request_revision": "Request revisions to organization proposals.",
    "organizations.memberships.read_scoped": "Read affiliations within authorized organization scope.",
    "organizations.memberships.review": "Review affiliations within authorized organization scope.",
    "organizations.memberships.manage": "Administer affiliation review across organizations.",
    "volunteers.read_scoped": "Read safe Volunteer summaries within coordinator scope.",
    "volunteers.read_all": "Read safe Volunteer summaries across scopes.",
    "volunteers.consents.read_scoped": "Read private consent within authorized coordinator scope.",
    "volunteers.consents.read_all": "Read private consent nationally.",
    "volunteers.consents.verify": "Verify consent within authorized scope.",
    "volunteers.consents.request_revision": "Request correction of consent within authorized scope.",
    "volunteers.consents.reject": "Reject consent within authorized scope.",
    "volunteers.consents.admin_override": "Authorized administrative override of consent review scope.",
    "coordinators.applications.read_all": "Read coordinator applications.",
    "coordinators.applications.approve": "Approve applications and atomically assign role and scope.",
    "coordinators.applications.request_revision": "Request coordinator application revisions.",
    "coordinators.applications.reject": "Reject coordinator applications.",
    "coordinators.assignments.read": "Read current and historical coordinator assignments.",
    "coordinators.assignments.manage": "Manage coordinator assignment lifecycle; manual grants require explicit policy.",
}
ONBOARDING_PERMISSIONS = {
    code: (code.replace(".", " ").replace("_", " ").title(), text)
    for code, text in PERMISSION_DESCRIPTIONS.items()
}
SCOPED_CONSENT_PERMISSIONS = {
    "volunteers.consents.read_scoped",
    "volunteers.consents.verify",
    "volunteers.consents.request_revision",
    "volunteers.consents.reject",
}
