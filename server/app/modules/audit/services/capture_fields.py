"""Which records and fields the audit log may keep."""

SYSTEM_SETTINGS = {
    "email_settings": "Email Settings",
    "onboarding_policy": "Onboarding Settings",
    "assistant_settings": "Vimo Settings",
    "report_export": "Report export",
    "feedback_export": "Feedback export",
    "event_settings": "Event Settings",
    "programme_report_routing": "Programme report routing",
    "audit_log_settings": "Audit Log Settings",
    "audit_log_export": "Audit log export",
    "geography_import": "Reference geography",
    "catalog_import": "Reference catalogs",
    "access_import": "Roles and permissions",
    "feedback_settings": "Feedback form",
}


# Only these columns may be copied into target snapshots.
TARGETS = {
    "event_registration": ("event_registrations", None),
    "yvia_period_report": ("yvia_period_reports", None),
    "annual_work_plan": ("annual_work_plans", "year"),
    "upshift_monthly_report": ("upshift_monthly_reports", "month"),
    "announcement": ("announcements", "title"),
    "event": ("events", "title"),
    "event_report": ("event_reports", None),
    "service_hour_record": ("service_hour_records", None),
    "coordinator_service_contribution": ("coordinator_service_contributions", None),
    "file": ("files", "purpose"),
    "event_certificate_request": ("event_certificate_requests", None),
    "event_certificate": ("event_certificates", None),
    "organization": ("organizations", "name"),
    "organization_type": ("organization_types", "name"),
    "organization_membership": ("organization_memberships", None),
    "organization_request": ("organization_registration_requests", "organization_name"),
    "organization_registration_request": (
        "organization_registration_requests",
        "organization_name",
    ),
    "coordinator_application": ("coordinator_applications", None),
    "coordinator_application_draft": ("coordinator_application_drafts", None),
    "volunteer_application": ("volunteer_applications", None),
    "volunteer_consent": ("volunteer_consents", None),
    "qualification": ("qualifications", "name"),
    "portfolio_record": ("portfolio_records", "title"),
    "country": ("countries", "name"),
    "location": ("locations", "name"),
    "location_type": ("location_types", "name"),
    "skill": ("skills", "name"),
    "occupation": ("occupations", "name"),
    "event_type": ("event_types", "name"),
    "focus_area": ("focus_areas", "name"),
    "sdg": ("sdgs", "name"),
    "gnh_pillar": ("gnh_pillars", "name"),
    "badge_rule": ("recognition_rules", None),
    "role": ("roles", "name"),
    "achievement_category": ("achievement_categories", "name"),
    "profile_setup_draft": ("profile_setup_drafts", None),
    "resource": ("resources", "name"),
    "knowledge_document": ("knowledge_documents", "title"),
    "knowledge_guide": ("knowledge_guides", "title"),
    "resource_category": ("resource_categories", "name"),
    "testimonial": ("testimonials", "title"),
    "programme_report": ("programme_reports", "title"),
    "consolidated_report": ("consolidated_reports", "title"),
    "system_report": ("system_reports", "title"),
    "feedback_submission": ("feedback_submissions", None),
    "volunteer_shortlist": ("volunteer_shortlists", "name"),
    "volunteer_award": ("volunteer_awards", None),
    "notification_message": ("notification_messages", "category"),
    "email_job": ("email_jobs", "template_name"),
    "assistant_action": ("assistant_actions", None),
}


# These events use the account ID as their record ID.
ACCOUNT_TYPES = {
    "user",
    "user_account",
    "user_profile",
    "user_role",
    "public_coordinator_profile",
}


SUBJECT_FIELDS = {
    "event_registration": "volunteer_user_id",
    "coordinator_application": "applicant_user_id",
    "coordinator_application_draft": "applicant_user_id",
    "volunteer_application": "user_id",
    "volunteer_consent": "volunteer_user_id",
    "organization_membership": "user_id",
    "service_hour_record": "volunteer_user_id",
    "coordinator_service_contribution": "user_id",
    "profile_setup_draft": "user_id",
    "portfolio_record": "user_id",
    "event_certificate": "volunteer_user_id",
    "volunteer_award": "volunteer_user_id",
    "feedback_submission": "user_id",
    "email_job": "recipient_user_id",
}


SCOPE_TABLES = {
    "organization_id": ("organizations", "name"),
    "event_id": ("events", "title"),
    "location_id": ("locations", "name"),
    "administrative_area_id": ("locations", "name"),
}


ORGANIZATION_SCOPE_TABLES = {
    "country_id": ("countries", "name"),
    "organization_type_id": ("organization_types", "name"),
}


# Values for these keys are limited to the business states and identifiers already
# supplied at call sites. Free-text comments, credentials and file names are excluded.
SAFE_FIELDS = frozenset(
    [
        "active",
        "after",
        "added",
        "after_days",
        "archived",
        "automatic",
        "assignment_id",
        "before",
        "category",
        "changed_fields",
        "code",
        "consent_confirmed",
        "count",
        "country_id",
        "deleted_at",
        "deleted_count",
        "enabled",
        "event_id",
        "fields",
        "format",
        "form_version",
        "from",
        "generated_at",
        "is_active",
        "kind",
        "level_order",
        "location_type_id",
        "mode",
        "month",
        "organization_id",
        "parent_id",
        "password_changed",
        "permission_count",
        "permissions",
        "previous_status",
        "question_count",
        "recipient_count",
        "registration_closes_at",
        "removed",
        "request_id",
        "retention_days",
        "review_mode",
        "role",
        "role_code",
        "roles",
        "schedule",
        "scheduled_closes_at",
        "sessions_revoked",
        "source",
        "status",
        "step",
        "target_id",
        "to",
        "type",
        "version",
        "year",
        "auto_finalize_enabled",
        "auto_finalize_after_days",
        "name",
        "email",
    ]
)


ENTITY_FIELDS = {
    "event": frozenset(
        {
            "service_hours",
            "session_id",
            "start_at",
            "end_at",
            "session_count",
            "file_id",
            "registration_ids",
            "present_count",
            "absent_count",
            "previous_capacity",
            "capacity",
            "promoted_count",
        }
    ),
    "event_settings": frozenset({"minimum_gap_minutes", "admins_earn_service_hours"}),
    "event_certificate": frozenset({"matched"}),
    "catalog_import": frozenset(
        {
            "sdgs",
            "gnh_pillars",
            "focus_areas",
            "qualifications",
            "achievement_categories",
            "event_types",
            "organization_types",
            "resource_categories",
            "skills",
            "organizations",
        }
    ),
    "access_import": frozenset({"permissions_created", "roles_created"}),
    "feedback_settings": frozenset(
        {"questions_added", "questions_edited", "questions_removed"}
    ),
    "volunteer_shortlist": frozenset(
        {
            "volunteers",
            "method",
            "eligible_count",
            "selected_count",
            "waitlisted_count",
            "waitlist_capacity",
        }
    ),
    "volunteer_award": frozenset({"verified_hours", "threshold_value"}),
    "notification_message": frozenset(
        {"channels", "in_app_count", "email_count", "skipped_count"}
    ),
    "assistant_settings": frozenset(
        {
            "provider",
            "model",
            "daily_request_limit",
            "monthly_budget_cents",
            "disabled_capabilities",
            "edited_provider",
        }
    ),
    "announcement": frozenset({"scheduled_at", "target_all"}),
    "achievement_category": frozenset({"entry_limit"}),
    "sdg": frozenset({"goal_number"}),
    "badge_rule": frozenset(
        {
            "eligible_user_type",
            "measurement_type",
            "threshold_value",
            "award_method",
            "award_certificate_when_earned",
            "effective_at",
            "expires_at",
            "display_order",
        }
    ),
    "country": frozenset({"official_name", "structured_locations_enabled"}),
    "location_type": frozenset(
        {"is_required", "sort_order", "parent_type", "child_type"}
    ),
    "location": frozenset(
        {
            "location_type",
            "parent",
            "local_name",
            "latitude",
            "longitude",
            "sort_order",
            "child_locations_deactivated",
        }
    ),
    "geography_import": frozenset(
        {
            "countries_created",
            "types_created",
            "types_deleted",
            "rules_created",
            "rules_deleted",
            "locations_created",
            "locations_updated",
            "locations_deleted",
        }
    ),
    "portfolio_review_policy": frozenset(
        {"verification_required", "review_destination"}
    ),
    "resource": frozenset({"is_public", "access_all"}),
    "knowledge_document": frozenset({"access_all"}),
    "user_role": frozenset({"restored_role"}),
    "coordinator_application": frozenset(
        {"application_type", "psea_required", "psea_version"}
    ),
    "public_coordinator_profile": frozenset({"is_published"}),
    "event_registration": frozenset({"session_id"}),
    "user": frozenset({"previous_file_id", "avatar_file_id"}),
    "service_hour_record": frozenset({"hours", "verified_hours", "registration_id"}),
    "coordinator_service_contribution": frozenset(
        {"hours", "manages_event", "interval_count"}
    ),
    "organization": frozenset({"location_id", "organization_type_id"}),
    "organization_request": frozenset(
        {"approved_organization_id", "location_id", "organization_type_id"}
    ),
    "organization_membership": frozenset(
        {"is_primary", "previous_primary_membership_id"}
    ),
    "onboarding_policy": frozenset(
        {
            "review_destination",
            "membership_requires_verification",
            "consent_policy",
            "consent_age_threshold",
            "allow_manual_coordinator_assignment",
            "allow_public_registration",
            "allow_independent_volunteers",
            "require_verified_email_for_applications",
            "area_can_review_organizations",
            "consent_fallback",
        }
    ),
    "email_settings": frozenset(
        {
            "email_enabled",
            "email_smtp_security",
            "email_smtp_auth",
            "email_daily_limit",
            "email_rate_per_minute",
            "email_critical_inflight_reserve",
            "notification_max_inflight",
        }
    ),
}
