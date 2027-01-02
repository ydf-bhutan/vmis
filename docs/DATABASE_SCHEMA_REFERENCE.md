# PostgreSQL schema reference

Physical schema at Alembic revision `20270102_0185`, reflected from a fresh PostgreSQL 17 database.
For business purpose, the architecture diagram, and normalization decisions, see [Database architecture](DATABASE.md).

The public schema contains 143 tables, 272 foreign keys, 285 check constraints, 74 unique constraints, and 432 indexes including constraint indexes.
The `event_reporting_dzongkhags` view derives event reporting scope from geographic and audience records.

## Table inventory

| Table | Owning module | Primary key | Columns |
| --- | --- | --- | ---: |
| `account_action_tokens` | [`auth`](../server/app/modules/auth) | `id` | 7 |
| `achievement_categories` | [`portfolio_records`](../server/app/modules/portfolio_records) | `id` | 7 |
| `administrative_area_coordinator_assignments` | [`coordinators`](../server/app/modules/coordinators) | `id` | 11 |
| `alembic_version` | Alembic | `version_num` | 1 |
| `announcement_attachments` | [`announcements`](../server/app/modules/announcements) | `id` | 7 |
| `announcement_locations` | [`announcements`](../server/app/modules/announcements) | `announcement_id, location_id` | 2 |
| `announcement_organizations` | [`announcements`](../server/app/modules/announcements) | `announcement_id, organization_id` | 2 |
| `announcement_receipts` | [`announcements`](../server/app/modules/announcements) | `announcement_id, user_id` | 3 |
| `announcement_roles` | [`announcements`](../server/app/modules/announcements) | `announcement_id, role_id` | 2 |
| `announcements` | [`announcements`](../server/app/modules/announcements) | `id` | 18 |
| `annual_work_plans` | [`reports`](../server/app/modules/reports) | `id` | 7 |
| `assistant_actions` | [`assistant`](../server/app/modules/assistant) | `id` | 12 |
| `assistant_chat_rate_limits` | [`assistant`](../server/app/modules/assistant) | `user_id` | 3 |
| `assistant_conversation_turns` | [`assistant`](../server/app/modules/assistant) | `conversation_id, id` | 10 |
| `assistant_conversations` | [`assistant`](../server/app/modules/assistant) | `id` | 10 |
| `assistant_credentials` | [`assistant`](../server/app/modules/assistant) | `provider` | 2 |
| `assistant_daily_usage` | [`assistant`](../server/app/modules/assistant) | `user_id, day` | 3 |
| `assistant_monthly_spend` | [`assistant`](../server/app/modules/assistant) | `month` | 2 |
| `assistant_name_proposals` | [`assistant`](../server/app/modules/assistant) | `id` | 8 |
| `assistant_operations` | [`assistant`](../server/app/modules/assistant) | `user_id, operation, request_id` | 6 |
| `assistant_provider_models` | [`assistant`](../server/app/modules/assistant) | `provider` | 2 |
| `assistant_settings` | [`assistant`](../server/app/modules/assistant) | `id` | 10 |
| `assistant_spend_reservations` | [`assistant`](../server/app/modules/assistant) | `id` | 5 |
| `audit_cleanup_runs` | [`audit`](../server/app/modules/audit) | `id` | 9 |
| `audit_logs` | [`audit`](../server/app/modules/audit) | `id` | 13 |
| `audit_outbox` | [`audit`](../server/app/modules/audit) | `id` | 7 |
| `audit_retention_settings` | [`audit`](../server/app/modules/audit) | `id` | 7 |
| `auth_sessions` | [`auth`](../server/app/modules/auth) | `id` | 10 |
| `consolidated_report_sources` | [`reports`](../server/app/modules/reports) | `id` | 3 |
| `consolidated_reports` | [`reports`](../server/app/modules/reports) | `id` | 18 |
| `coordinator_application_actions` | [`coordinators`](../server/app/modules/coordinators) | `id` | 7 |
| `coordinator_application_drafts` | [`coordinators`](../server/app/modules/coordinators) | `id` | 14 |
| `coordinator_applications` | [`coordinators`](../server/app/modules/coordinators) | `id` | 21 |
| `coordinator_service_actions` | [`service_hours`](../server/app/modules/service_hours) | `id` | 8 |
| `coordinator_service_contributions` | [`service_hours`](../server/app/modules/service_hours) | `id` | 11 |
| `email_jobs` | [`emails`](../server/app/modules/emails) | `id` | 19 |
| `email_send_reservations` | [`emails`](../server/app/modules/emails) | `id` | 4 |
| `email_sender_pauses` | [`emails`](../server/app/modules/emails) | `sender_scope` | 4 |
| `email_settings` | [`emails`](../server/app/modules/emails) | `id` | 5 |
| `email_verifications` | [`onboarding`](../server/app/modules/onboarding) | `id` | 8 |
| `event_approval_actions` | [`events`](../server/app/modules/events) | `id` | 7 |
| `event_approval_requests` | [`events`](../server/app/modules/events) | `id` | 12 |
| `event_audience_users` | [`events`](../server/app/modules/events) | `event_id, user_id` | 2 |
| `event_certificate_documents` | [`events`](../server/app/modules/events) | `certificate_id` | 5 |
| `event_certificate_recipients` | [`events`](../server/app/modules/events) | `request_id, registration_id` | 4 |
| `event_certificate_requests` | [`events`](../server/app/modules/events) | `id` | 14 |
| `event_certificate_template_assets` | [`events`](../server/app/modules/events) | `template_version_id, file_id` | 2 |
| `event_certificate_template_versions` | [`events`](../server/app/modules/events) | `id` | 30 |
| `event_certificates` | [`events`](../server/app/modules/events) | `id` | 24 |
| `event_dzongkhags` | [`events`](../server/app/modules/events) | `event_id, dzongkhag_id` | 2 |
| `event_feedback` | [`events`](../server/app/modules/events) | `id` | 12 |
| `event_files` | [`events`](../server/app/modules/events) | `event_id, file_id` | 4 |
| `event_focus_areas` | [`events`](../server/app/modules/events) | `event_id, focus_area_id` | 2 |
| `event_gnh_pillars` | [`events`](../server/app/modules/events) | `event_id, gnh_pillar_id` | 2 |
| `event_organizations` | [`events`](../server/app/modules/events) | `event_id, organization_id` | 2 |
| `event_registrations` | [`events`](../server/app/modules/events) | `id` | 17 |
| `event_report_actions` | [`events`](../server/app/modules/events) | `id` | 5 |
| `event_report_files` | [`events`](../server/app/modules/events) | `report_id, file_id` | 4 |
| `event_reports` | [`events`](../server/app/modules/events) | `id` | 35 |
| `event_required_skills` | [`events`](../server/app/modules/events) | `event_id, skill_id` | 3 |
| `event_saved_events` | [`events`](../server/app/modules/events) | `id` | 5 |
| `event_sdgs` | [`events`](../server/app/modules/events) | `event_id, sdg_id` | 2 |
| `event_session_attendance` | [`events`](../server/app/modules/events) | `id` | 12 |
| `event_session_files` | [`events`](../server/app/modules/events) | `event_session_id, file_id` | 4 |
| `event_sessions` | [`events`](../server/app/modules/events) | `id` | 9 |
| `event_settings` | [`events`](../server/app/modules/events) | `id` | 8 |
| `event_types` | [`event_types`](../server/app/modules/event_types) | `id` | 6 |
| `events` | [`events`](../server/app/modules/events) | `id` | 39 |
| `feedback_answers` | [`feedback`](../server/app/modules/feedback) | `id` | 8 |
| `feedback_form_versions` | [`feedback`](../server/app/modules/feedback) | `id` | 7 |
| `feedback_questions` | [`feedback`](../server/app/modules/feedback) | `id` | 12 |
| `feedback_submissions` | [`feedback`](../server/app/modules/feedback) | `id` | 6 |
| `file_image_variants` | [`files`](../server/app/modules/files) | `file_id` | 17 |
| `file_upload_sessions` | [`files`](../server/app/modules/files) | `id` | 19 |
| `files` | [`files`](../server/app/modules/files) | `id` | 25 |
| `focus_areas` | [`focus_areas`](../server/app/modules/focus_areas) | `id` | 7 |
| `gnh_pillars` | [`gnh_pillars`](../server/app/modules/gnh_pillars) | `id` | 5 |
| `knowledge_chunks` | [`knowledge`](../server/app/modules/knowledge) | `id` | 10 |
| `knowledge_document_roles` | [`knowledge`](../server/app/modules/knowledge) | `document_id, role_id` | 2 |
| `knowledge_documents` | [`knowledge`](../server/app/modules/knowledge) | `id` | 14 |
| `knowledge_guide_vectors` | [`knowledge`](../server/app/modules/knowledge) | `text_hash` | 2 |
| `knowledge_guides` | [`knowledge`](../server/app/modules/knowledge) | `id` | 11 |
| `knowledge_jobs` | [`knowledge`](../server/app/modules/knowledge) | `id` | 13 |
| `knowledge_sections` | [`knowledge`](../server/app/modules/knowledge) | `id` | 7 |
| `knowledge_versions` | [`knowledge`](../server/app/modules/knowledge) | `id` | 15 |
| `location_type_parent_rules` | [`locations`](../server/app/modules/locations) | `parent_type_id, child_type_id` | 3 |
| `location_types` | [`locations`](../server/app/modules/locations) | `id` | 10 |
| `locations` | [`locations`](../server/app/modules/locations) | `id` | 11 |
| `notification_messages` | [`notifications`](../server/app/modules/notifications) | `id` | 15 |
| `notification_preferences` | [`notifications`](../server/app/modules/notifications) | `id` | 7 |
| `notification_receipts` | [`notifications`](../server/app/modules/notifications) | `id` | 10 |
| `occupations` | [`occupations`](../server/app/modules/occupations) | `id` | 6 |
| `onboarding_review_policy` | [`onboarding`](../server/app/modules/onboarding) | `id` | 14 |
| `organization_coordinator_assignments` | [`coordinators`](../server/app/modules/coordinators) | `id` | 12 |
| `organization_membership_actions` | [`organizations`](../server/app/modules/organizations) | `id` | 7 |
| `organization_memberships` | [`organizations`](../server/app/modules/organizations) | `id` | 16 |
| `organization_registration_request_actions` | [`organizations`](../server/app/modules/organizations) | `id` | 7 |
| `organization_registration_requests` | [`organizations`](../server/app/modules/organizations) | `id` | 25 |
| `organization_types` | [`organizations`](../server/app/modules/organizations) | `id` | 7 |
| `organizations` | [`organizations`](../server/app/modules/organizations) | `id` | 24 |
| `permissions` | [`permissions`](../server/app/modules/permissions) | `id` | 9 |
| `portfolio_record_actions` | [`portfolio_records`](../server/app/modules/portfolio_records) | `id` | 10 |
| `portfolio_records` | [`portfolio_records`](../server/app/modules/portfolio_records) | `id` | 23 |
| `portfolio_review_policies` | [`portfolio_records`](../server/app/modules/portfolio_records) | `kind` | 6 |
| `profile_setup_drafts` | [`portfolios`](../server/app/modules/portfolios) | `id` | 11 |
| `programme_report_routing` | [`reports`](../server/app/modules/reports) | `id` | 3 |
| `programme_reports` | [`reports`](../server/app/modules/reports) | `id` | 14 |
| `public_coordinator_events` | [`public_coordinators`](../server/app/modules/public_coordinators) | `id` | 9 |
| `public_coordinator_profiles` | [`public_coordinators`](../server/app/modules/public_coordinators) | `user_id` | 6 |
| `public_coordinator_revisions` | [`public_coordinators`](../server/app/modules/public_coordinators) | `id` | 10 |
| `qualifications` | [`qualifications`](../server/app/modules/qualifications) | `id` | 6 |
| `read_cache_changes` | [`read_cache`](../server/app/db/read_cache.py) | `transaction_id` | 2 |
| `read_cache_revisions` | [`read_cache`](../server/app/db/read_cache.py) | `domain, shard` | 3 |
| `recognition_levels` | [`badge_rules`](../server/app/modules/badge_rules) | `id` | 9 |
| `recognition_rules` | [`badge_rules`](../server/app/modules/badge_rules) | `id` | 12 |
| `resource_attachments` | [`resources`](../server/app/modules/resources) | `id` | 7 |
| `resource_categories` | [`resource_categories`](../server/app/modules/resource_categories) | `id` | 6 |
| `resource_roles` | [`resources`](../server/app/modules/resources) | `resource_id, role_id` | 2 |
| `resources` | [`resources`](../server/app/modules/resources) | `id` | 18 |
| `role_permission_backups` | [`roles`](../server/app/modules/roles) | `role_id, permission_code` | 2 |
| `role_permissions` | [`roles`](../server/app/modules/roles) | `role_id, permission_id` | 3 |
| `roles` | [`roles`](../server/app/modules/roles) | `id` | 8 |
| `sdgs` | [`sdgs`](../server/app/modules/sdgs) | `id` | 5 |
| `service_hour_actions` | [`service_hours`](../server/app/modules/service_hours) | `id` | 7 |
| `service_hour_records` | [`service_hours`](../server/app/modules/service_hours) | `id` | 14 |
| `shortlist_selection_results` | [`volunteer_shortlists`](../server/app/modules/volunteer_shortlists) | `run_id, position` | 4 |
| `shortlist_selection_runs` | [`volunteer_shortlists`](../server/app/modules/volunteer_shortlists) | `id` | 18 |
| `skills` | [`skills`](../server/app/modules/skills) | `id` | 6 |
| `system_reports` | [`reports`](../server/app/modules/reports) | `id` | 11 |
| `testimonial_status_events` | [`testimonials`](../server/app/modules/testimonials) | `id` | 6 |
| `testimonials` | [`testimonials`](../server/app/modules/testimonials) | `id` | 17 |
| `upshift_monthly_reports` | [`reports`](../server/app/modules/reports) | `id` | 8 |
| `user_profiles` | [`users`](../server/app/modules/users) | `user_id` | 23 |
| `user_roles` | [`roles`](../server/app/modules/roles) | `user_id, role_id` | 6 |
| `users` | [`users`](../server/app/modules/users) | `id` | 21 |
| `volunteer_applications` | [`volunteers`](../server/app/modules/volunteers) | `id` | 9 |
| `volunteer_awards` | [`service_hours`](../server/app/modules/service_hours) | `id` | 11 |
| `volunteer_consent_actions` | [`volunteers`](../server/app/modules/volunteers) | `id` | 9 |
| `volunteer_consents` | [`volunteers`](../server/app/modules/volunteers) | `id` | 16 |
| `volunteer_shortlist_members` | [`volunteer_shortlists`](../server/app/modules/volunteer_shortlists) | `shortlist_id, volunteer_user_id` | 3 |
| `volunteer_shortlists` | [`volunteer_shortlists`](../server/app/modules/volunteer_shortlists) | `id` | 9 |
| `workflow_events` | [`onboarding`](../server/app/modules/onboarding) | `id` | 13 |
| `yvia_period_reports` | [`reports`](../server/app/modules/reports) | `id` | 12 |

## Foreign keys and cardinality

The cardinality column gives child rows per parent, followed by the referenced parents per child. It describes the foreign key itself. Partial unique indexes and workflow checks can tighten this cardinality for particular states. Composite nullable keys use PostgreSQL's default MATCH SIMPLE semantics.

| Child columns | Referenced columns | Child / parent cardinality | On delete | On update |
| --- | --- | --- | --- | --- |
| `account_action_tokens(user_id)` | `users(id)` | 0..N / 1 | CASCADE | NO ACTION |
| `administrative_area_coordinator_assignments(administrative_area_id)` | `locations(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `administrative_area_coordinator_assignments(source_application_id)` | `coordinator_applications(id)` | 0..1 / 0..1 | RESTRICT | NO ACTION |
| `administrative_area_coordinator_assignments(assigned_by_user_id)` | `users(id)` | 0..N / 0..1 | SET NULL | NO ACTION |
| `administrative_area_coordinator_assignments(user_id)` | `users(id)` | 0..N / 0..1 | SET NULL | NO ACTION |
| `announcement_attachments(announcement_id)` | `announcements(id)` | 0..N / 1 | CASCADE | NO ACTION |
| `announcement_attachments(file_id)` | `files(id)` | 0..1 / 1 | RESTRICT | NO ACTION |
| `announcement_locations(announcement_id)` | `announcements(id)` | 0..N / 1 | CASCADE | NO ACTION |
| `announcement_locations(location_id)` | `locations(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `announcement_organizations(announcement_id)` | `announcements(id)` | 0..N / 1 | CASCADE | NO ACTION |
| `announcement_organizations(organization_id)` | `organizations(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `announcement_receipts(announcement_id)` | `announcements(id)` | 0..N / 1 | CASCADE | NO ACTION |
| `announcement_receipts(user_id)` | `users(id)` | 0..N / 1 | CASCADE | NO ACTION |
| `announcement_roles(announcement_id)` | `announcements(id)` | 0..N / 1 | CASCADE | NO ACTION |
| `announcement_roles(role_id)` | `roles(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `announcements(created_by_user_id)` | `users(id)` | 0..N / 0..1 | SET NULL | NO ACTION |
| `announcements(updated_by_user_id)` | `users(id)` | 0..N / 0..1 | SET NULL | NO ACTION |
| `announcements(deleted_by_user_id)` | `users(id)` | 0..N / 0..1 | SET NULL | NO ACTION |
| `annual_work_plans(created_by_user_id)` | `users(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `assistant_actions(owner_id)` | `users(id)` | 0..N / 1 | CASCADE | NO ACTION |
| `assistant_actions(conversation_id, turn_id)` | `assistant_conversation_turns(conversation_id, id)` | 0..N / 1 | CASCADE | NO ACTION |
| `assistant_chat_rate_limits(user_id)` | `users(id)` | 0..1 / 1 | CASCADE | NO ACTION |
| `assistant_conversation_turns(conversation_id)` | `assistant_conversations(id)` | 0..N / 1 | CASCADE | NO ACTION |
| `assistant_conversation_turns(proposal_id)` | `assistant_name_proposals(id)` | 0..N / 0..1 | SET NULL | NO ACTION |
| `assistant_conversations(owner_id)` | `users(id)` | 0..N / 1 | CASCADE | NO ACTION |
| `assistant_daily_usage(user_id)` | `users(id)` | 0..N / 1 | CASCADE | NO ACTION |
| `assistant_name_proposals(actor_user_id)` | `users(id)` | 0..N / 1 | CASCADE | NO ACTION |
| `assistant_name_proposals(target_user_id)` | `users(id)` | 0..N / 1 | CASCADE | NO ACTION |
| `assistant_operations(user_id)` | `users(id)` | 0..N / 1 | CASCADE | NO ACTION |
| `assistant_settings(updated_by_user_id)` | `users(id)` | 0..N / 0..1 | SET NULL | NO ACTION |
| `assistant_spend_reservations(month)` | `assistant_monthly_spend(month)` | 0..N / 1 | NO ACTION | NO ACTION |
| `auth_sessions(user_id)` | `users(id)` | 0..N / 1 | CASCADE | NO ACTION |
| `consolidated_report_sources(consolidated_report_id)` | `consolidated_reports(id)` | 0..N / 1 | CASCADE | NO ACTION |
| `consolidated_report_sources(event_report_id)` | `event_reports(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `consolidated_reports(dzongkhag_id)` | `locations(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `consolidated_reports(reviewed_by_user_id)` | `users(id)` | 0..N / 0..1 | SET NULL | NO ACTION |
| `consolidated_reports(submitted_by_user_id)` | `users(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `coordinator_application_actions(actor_user_id)` | `users(id)` | 0..N / 0..1 | SET NULL | NO ACTION |
| `coordinator_application_actions(application_id)` | `coordinator_applications(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `coordinator_application_drafts(organization_supporting_file_id)` | `files(id)` | 0..N / 0..1 | RESTRICT | NO ACTION |
| `coordinator_application_drafts(applicant_user_id)` | `users(id)` | 0..N / 1 | CASCADE | NO ACTION |
| `coordinator_application_drafts(organization_request_id)` | `organization_registration_requests(id)` | 0..N / 0..1 | RESTRICT | NO ACTION |
| `coordinator_application_drafts(psea_certificate_file_id)` | `files(id)` | 0..N / 0..1 | RESTRICT | NO ACTION |
| `coordinator_application_drafts(supporting_file_id)` | `files(id)` | 0..N / 0..1 | RESTRICT | NO ACTION |
| `coordinator_application_drafts(organization_logo_file_id)` | `files(id)` | 0..N / 0..1 | RESTRICT | NO ACTION |
| `coordinator_applications(administrative_area_id)` | `locations(id)` | 0..N / 0..1 | RESTRICT | NO ACTION |
| `coordinator_applications(applicant_user_id)` | `users(id)` | 0..N / 0..1 | SET NULL | NO ACTION |
| `coordinator_applications(organization_id)` | `organizations(id)` | 0..N / 0..1 | RESTRICT | NO ACTION |
| `coordinator_applications(organization_registration_request_id)` | `organization_registration_requests(id)` | 0..N / 0..1 | RESTRICT | NO ACTION |
| `coordinator_applications(psea_certificate_file_id)` | `files(id)` | 0..N / 0..1 | RESTRICT | NO ACTION |
| `coordinator_applications(reviewed_by_user_id)` | `users(id)` | 0..N / 0..1 | SET NULL | NO ACTION |
| `coordinator_applications(supporting_file_id)` | `files(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `coordinator_service_actions(actor_user_id)` | `users(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `coordinator_service_actions(contribution_id)` | `coordinator_service_contributions(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `coordinator_service_contributions(event_id)` | `events(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `coordinator_service_contributions(user_id)` | `users(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `email_jobs(recipient_user_id)` | `users(id)` | 0..N / 0..1 | SET NULL | NO ACTION |
| `email_jobs(workflow_event_id)` | `workflow_events(id)` | 0..N / 0..1 | RESTRICT | NO ACTION |
| `email_verifications(user_id)` | `users(id)` | 0..N / 1 | CASCADE | NO ACTION |
| `event_approval_actions(actor_user_id)` | `users(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `event_approval_actions(approval_request_id)` | `event_approval_requests(id)` | 0..N / 1 | CASCADE | NO ACTION |
| `event_approval_requests(event_id)` | `events(id)` | 0..N / 1 | CASCADE | NO ACTION |
| `event_approval_requests(reviewed_by_user_id)` | `users(id)` | 0..N / 0..1 | SET NULL | NO ACTION |
| `event_approval_requests(submitted_by_user_id)` | `users(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `event_audience_users(event_id)` | `events(id)` | 0..N / 1 | CASCADE | NO ACTION |
| `event_audience_users(user_id)` | `users(id)` | 0..N / 1 | CASCADE | NO ACTION |
| `event_certificate_documents(certificate_id)` | `event_certificates(id)` | 0..1 / 1 | RESTRICT | NO ACTION |
| `event_certificate_recipients(registration_id, event_id)` | `event_registrations(id, event_id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `event_certificate_recipients(request_id, event_id)` | `event_certificate_requests(id, event_id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `event_certificate_requests(decided_by_user_id)` | `users(id)` | 0..N / 0..1 | RESTRICT | NO ACTION |
| `event_certificate_requests(event_id)` | `events(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `event_certificate_requests(requested_by_user_id)` | `users(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `event_certificate_requests(template_version_id)` | `event_certificate_template_versions(id)` | 0..N / 0..1 | RESTRICT | NO ACTION |
| `event_certificate_template_assets(file_id)` | `files(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `event_certificate_template_assets(template_version_id)` | `event_certificate_template_versions(id)` | 0..N / 1 | CASCADE | NO ACTION |
| `event_certificate_template_versions(created_by_user_id)` | `users(id)` | 0..N / 0..1 | SET NULL | NO ACTION |
| `event_certificates(event_id)` | `events(id)` | 0..N / 0..1 | RESTRICT | NO ACTION |
| `event_certificates(issued_by_user_id)` | `users(id)` | 0..N / 0..1 | RESTRICT | NO ACTION |
| `event_certificates(registration_id)` | `event_registrations(id)` | 0..1 / 0..1 | RESTRICT | NO ACTION |
| `event_certificates(revoked_by_user_id)` | `users(id)` | 0..N / 0..1 | SET NULL | NO ACTION |
| `event_certificates(template_version_id)` | `event_certificate_template_versions(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `event_certificates(volunteer_user_id)` | `users(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `event_certificates(badge_award_id, volunteer_user_id)` | `volunteer_awards(id, volunteer_user_id)` | 0..1 / 0..1 | RESTRICT | NO ACTION |
| `event_certificates(registration_id, event_id, volunteer_user_id)` | `event_registrations(id, event_id, volunteer_user_id)` | 0..1 / 0..1 | RESTRICT | NO ACTION |
| `event_dzongkhags(dzongkhag_id)` | `locations(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `event_dzongkhags(event_id)` | `events(id)` | 0..N / 1 | CASCADE | NO ACTION |
| `event_feedback(event_id)` | `events(id)` | 0..N / 1 | CASCADE | NO ACTION |
| `event_feedback(volunteer_user_id)` | `users(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `event_feedback(event_id, volunteer_user_id)` | `event_registrations(event_id, volunteer_user_id)` | 0..1 / 1 | CASCADE | NO ACTION |
| `event_files(event_id)` | `events(id)` | 0..N / 1 | CASCADE | NO ACTION |
| `event_files(file_id)` | `files(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `event_files(uploaded_by_user_id)` | `users(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `event_focus_areas(event_id)` | `events(id)` | 0..N / 1 | CASCADE | NO ACTION |
| `event_focus_areas(focus_area_id)` | `focus_areas(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `event_gnh_pillars(event_id)` | `events(id)` | 0..N / 1 | CASCADE | NO ACTION |
| `event_gnh_pillars(gnh_pillar_id)` | `gnh_pillars(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `event_organizations(event_id)` | `events(id)` | 0..N / 1 | CASCADE | NO ACTION |
| `event_organizations(organization_id)` | `organizations(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `event_registrations(attendance_updated_by_user_id)` | `users(id)` | 0..N / 0..1 | SET NULL | NO ACTION |
| `event_registrations(event_id)` | `events(id)` | 0..N / 1 | CASCADE | NO ACTION |
| `event_registrations(volunteer_user_id)` | `users(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `event_report_actions(actor_user_id)` | `users(id)` | 0..N / 0..1 | SET NULL | NO ACTION |
| `event_report_actions(report_id)` | `event_reports(id)` | 0..N / 1 | CASCADE | NO ACTION |
| `event_report_files(file_id)` | `files(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `event_report_files(report_id)` | `event_reports(id)` | 0..N / 1 | CASCADE | NO ACTION |
| `event_report_files(uploaded_by_user_id)` | `users(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `event_reports(event_id)` | `events(id)` | 0..1 / 1 | CASCADE | NO ACTION |
| `event_reports(reviewed_by_user_id)` | `users(id)` | 0..N / 0..1 | SET NULL | NO ACTION |
| `event_reports(submitted_by_user_id)` | `users(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `event_required_skills(event_id)` | `events(id)` | 0..N / 1 | CASCADE | NO ACTION |
| `event_required_skills(skill_id)` | `skills(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `event_saved_events(event_id)` | `events(id)` | 0..N / 1 | CASCADE | NO ACTION |
| `event_saved_events(volunteer_user_id)` | `users(id)` | 0..N / 1 | CASCADE | NO ACTION |
| `event_sdgs(event_id)` | `events(id)` | 0..N / 1 | CASCADE | NO ACTION |
| `event_sdgs(sdg_id)` | `sdgs(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `event_session_attendance(updated_by_user_id)` | `users(id)` | 0..N / 0..1 | SET NULL | NO ACTION |
| `event_session_attendance(registration_id, event_id)` | `event_registrations(id, event_id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `event_session_attendance(event_session_id, event_id)` | `event_sessions(id, event_id)` | 0..N / 1 | CASCADE | NO ACTION |
| `event_session_files(event_session_id)` | `event_sessions(id)` | 0..N / 1 | CASCADE | NO ACTION |
| `event_session_files(file_id)` | `files(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `event_session_files(uploaded_by_user_id)` | `users(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `event_sessions(event_id)` | `events(id)` | 0..N / 1 | CASCADE | NO ACTION |
| `event_settings(updated_by_user_id)` | `users(id)` | 0..N / 0..1 | SET NULL | NO ACTION |
| `events(created_by_user_id)` | `users(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `events(event_type_id)` | `event_types(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `events(banner_file_id)` | `files(id)` | 0..N / 0..1 | RESTRICT | NO ACTION |
| `events(certificate_template_version_id)` | `event_certificate_template_versions(id)` | 0..N / 0..1 | RESTRICT | NO ACTION |
| `feedback_answers(question_id, form_version_id)` | `feedback_questions(id, form_version_id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `feedback_answers(submission_id, form_version_id)` | `feedback_submissions(id, form_version_id)` | 0..N / 1 | CASCADE | NO ACTION |
| `feedback_form_versions(published_by_user_id)` | `users(id)` | 0..N / 0..1 | SET NULL | NO ACTION |
| `feedback_questions(form_version_id)` | `feedback_form_versions(id)` | 0..N / 1 | CASCADE | NO ACTION |
| `feedback_submissions(form_version_id)` | `feedback_form_versions(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `feedback_submissions(user_id)` | `users(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `file_image_variants(file_id)` | `files(id)` | 0..1 / 1 | CASCADE | NO ACTION |
| `file_upload_sessions(created_by_user_id)` | `users(id)` | 0..N / 0..1 | SET NULL | NO ACTION |
| `file_upload_sessions(file_id)` | `files(id)` | 0..1 / 1 | RESTRICT | NO ACTION |
| `files(uploaded_by_user_id)` | `users(id)` | 0..N / 0..1 | SET NULL | NO ACTION |
| `knowledge_chunks(section_id)` | `knowledge_sections(id)` | 0..N / 1 | CASCADE | NO ACTION |
| `knowledge_chunks(version_id)` | `knowledge_versions(id)` | 0..N / 1 | CASCADE | NO ACTION |
| `knowledge_document_roles(document_id)` | `knowledge_documents(id)` | 0..N / 1 | CASCADE | NO ACTION |
| `knowledge_document_roles(role_id)` | `roles(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `knowledge_documents(published_version_id)` | `knowledge_versions(id)` | 0..N / 0..1 | SET NULL | NO ACTION |
| `knowledge_documents(created_by_user_id)` | `users(id)` | 0..N / 0..1 | SET NULL | NO ACTION |
| `knowledge_documents(updated_by_user_id)` | `users(id)` | 0..N / 0..1 | SET NULL | NO ACTION |
| `knowledge_guides(updated_by_user_id)` | `users(id)` | 0..N / 0..1 | SET NULL | NO ACTION |
| `knowledge_jobs(document_id)` | `knowledge_documents(id)` | 0..N / 1 | CASCADE | NO ACTION |
| `knowledge_jobs(version_id)` | `knowledge_versions(id)` | 0..N / 0..1 | CASCADE | NO ACTION |
| `knowledge_sections(version_id)` | `knowledge_versions(id)` | 0..N / 1 | CASCADE | NO ACTION |
| `knowledge_versions(original_version_id)` | `knowledge_versions(id)` | 0..N / 0..1 | CASCADE | NO ACTION |
| `knowledge_versions(created_by_user_id)` | `users(id)` | 0..N / 0..1 | SET NULL | NO ACTION |
| `knowledge_versions(document_id)` | `knowledge_documents(id)` | 0..N / 1 | CASCADE | NO ACTION |
| `knowledge_versions(file_id)` | `files(id)` | 0..1 / 0..1 | RESTRICT | NO ACTION |
| `location_type_parent_rules(child_type_id)` | `location_types(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `location_type_parent_rules(parent_type_id)` | `location_types(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `locations(parent_id)` | `locations(id)` | 0..N / 0..1 | RESTRICT | NO ACTION |
| `locations(location_type_id)` | `location_types(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `notification_preferences(user_id)` | `users(id)` | 0..N / 1 | CASCADE | NO ACTION |
| `notification_receipts(email_job_id)` | `email_jobs(id)` | 0..N / 0..1 | SET NULL | NO ACTION |
| `notification_receipts(message_id)` | `notification_messages(id)` | 0..N / 1 | CASCADE | NO ACTION |
| `notification_receipts(user_id)` | `users(id)` | 0..N / 1 | CASCADE | NO ACTION |
| `onboarding_review_policy(updated_by_user_id)` | `users(id)` | 0..N / 0..1 | SET NULL | NO ACTION |
| `organization_coordinator_assignments(assigned_by_user_id)` | `users(id)` | 0..N / 0..1 | SET NULL | NO ACTION |
| `organization_coordinator_assignments(organization_id)` | `organizations(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `organization_coordinator_assignments(source_application_id)` | `coordinator_applications(id)` | 0..1 / 0..1 | RESTRICT | NO ACTION |
| `organization_coordinator_assignments(user_id)` | `users(id)` | 0..N / 0..1 | SET NULL | NO ACTION |
| `organization_membership_actions(actor_user_id)` | `users(id)` | 0..N / 0..1 | SET NULL | NO ACTION |
| `organization_membership_actions(membership_id)` | `organization_memberships(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `organization_memberships(approved_by_user_id)` | `users(id)` | 0..N / 0..1 | SET NULL | NO ACTION |
| `organization_memberships(organization_id)` | `organizations(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `organization_memberships(user_id)` | `users(id)` | 0..N / 0..1 | SET NULL | NO ACTION |
| `organization_registration_request_actions(actor_user_id)` | `users(id)` | 0..N / 0..1 | SET NULL | NO ACTION |
| `organization_registration_request_actions(request_id)` | `organization_registration_requests(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `organization_registration_requests(registration_certificate_file_id)` | `files(id)` | 0..N / 0..1 | RESTRICT | NO ACTION |
| `organization_registration_requests(logo_file_id)` | `files(id)` | 0..N / 0..1 | RESTRICT | NO ACTION |
| `organization_registration_requests(approved_organization_id)` | `organizations(id)` | 0..N / 0..1 | RESTRICT | NO ACTION |
| `organization_registration_requests(applicant_user_id)` | `users(id)` | 0..N / 0..1 | SET NULL | NO ACTION |
| `organization_registration_requests(address_location_id)` | `locations(id)` | 0..N / 0..1 | RESTRICT | NO ACTION |
| `organization_registration_requests(organization_type_id)` | `organization_types(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `organization_registration_requests(reviewed_by_user_id)` | `users(id)` | 0..N / 0..1 | SET NULL | NO ACTION |
| `organization_registration_requests(supporting_file_id)` | `files(id)` | 0..N / 0..1 | RESTRICT | NO ACTION |
| `organizations(logo_file_id)` | `files(id)` | 0..N / 0..1 | RESTRICT | NO ACTION |
| `organizations(registration_certificate_file_id)` | `files(id)` | 0..N / 0..1 | RESTRICT | NO ACTION |
| `organizations(approved_by_user_id)` | `users(id)` | 0..N / 0..1 | SET NULL | NO ACTION |
| `organizations(created_by_user_id)` | `users(id)` | 0..N / 0..1 | SET NULL | NO ACTION |
| `organizations(address_location_id)` | `locations(id)` | 0..N / 0..1 | RESTRICT | NO ACTION |
| `organizations(organization_type_id)` | `organization_types(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `portfolio_record_actions(actor_user_id)` | `users(id)` | 0..N / 0..1 | SET NULL | NO ACTION |
| `portfolio_record_actions(document_file_id)` | `files(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `portfolio_record_actions(record_id)` | `portfolio_records(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `portfolio_records(kind)` | `portfolio_review_policies(kind)` | 0..N / 1 | RESTRICT | NO ACTION |
| `portfolio_records(category_id)` | `achievement_categories(id)` | 0..N / 0..1 | RESTRICT | NO ACTION |
| `portfolio_records(document_file_id)` | `files(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `portfolio_records(reviewed_by_user_id)` | `users(id)` | 0..N / 0..1 | SET NULL | NO ACTION |
| `portfolio_records(skill_id)` | `skills(id)` | 0..N / 0..1 | RESTRICT | NO ACTION |
| `portfolio_records(user_id)` | `users(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `portfolio_review_policies(updated_by_user_id)` | `users(id)` | 0..N / 0..1 | SET NULL | NO ACTION |
| `profile_setup_drafts(consent_file_id)` | `files(id)` | 0..N / 0..1 | RESTRICT | NO ACTION |
| `profile_setup_drafts(organization_logo_file_id)` | `files(id)` | 0..N / 0..1 | RESTRICT | NO ACTION |
| `profile_setup_drafts(organization_request_id)` | `organization_registration_requests(id)` | 0..N / 0..1 | RESTRICT | NO ACTION |
| `profile_setup_drafts(supporting_file_id)` | `files(id)` | 0..N / 0..1 | RESTRICT | NO ACTION |
| `profile_setup_drafts(user_id)` | `users(id)` | 0..1 / 1 | CASCADE | NO ACTION |
| `programme_reports(dzongkhag_id)` | `locations(id)` | 0..N / 0..1 | RESTRICT | NO ACTION |
| `programme_reports(file_id)` | `files(id)` | 0..1 / 1 | RESTRICT | NO ACTION |
| `programme_reports(forwarded_in_id)` | `programme_reports(id)` | 0..N / 0..1 | RESTRICT | NO ACTION |
| `programme_reports(organization_id)` | `organizations(id)` | 0..N / 0..1 | RESTRICT | NO ACTION |
| `programme_reports(submitted_by_user_id)` | `users(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `public_coordinator_events(user_id, revision_id)` | `public_coordinator_revisions(user_id, id)` | 0..N / 0..1 | RESTRICT | NO ACTION |
| `public_coordinator_events(actor_user_id)` | `users(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `public_coordinator_events(user_id)` | `public_coordinator_profiles(user_id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `public_coordinator_profiles(user_id, draft_revision_id)` | `public_coordinator_revisions(user_id, id)` | 0..1 / 0..1 | NO ACTION | NO ACTION |
| `public_coordinator_profiles(user_id, published_revision_id)` | `public_coordinator_revisions(user_id, id)` | 0..1 / 0..1 | NO ACTION | NO ACTION |
| `public_coordinator_profiles(user_id)` | `users(id)` | 0..1 / 1 | RESTRICT | NO ACTION |
| `public_coordinator_revisions(created_by_user_id)` | `users(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `public_coordinator_revisions(portrait_file_id)` | `files(id)` | 0..N / 0..1 | RESTRICT | NO ACTION |
| `public_coordinator_revisions(user_id)` | `public_coordinator_profiles(user_id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `recognition_levels(badge_file_id)` | `files(id)` | 0..1 / 0..1 | RESTRICT | NO ACTION |
| `recognition_rules(recognition_level_id)` | `recognition_levels(id)` | 0..1 / 1 | RESTRICT | NO ACTION |
| `resource_attachments(file_id)` | `files(id)` | 0..1 / 1 | RESTRICT | NO ACTION |
| `resource_attachments(resource_id)` | `resources(id)` | 0..N / 1 | CASCADE | NO ACTION |
| `resource_roles(resource_id)` | `resources(id)` | 0..N / 1 | CASCADE | NO ACTION |
| `resource_roles(role_id)` | `roles(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `resources(deleted_by_user_id)` | `users(id)` | 0..N / 0..1 | SET NULL | NO ACTION |
| `resources(created_by_user_id)` | `users(id)` | 0..N / 0..1 | SET NULL | NO ACTION |
| `resources(resource_category_id)` | `resource_categories(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `resources(updated_by_user_id)` | `users(id)` | 0..N / 0..1 | SET NULL | NO ACTION |
| `role_permission_backups(role_id)` | `roles(id)` | 0..N / 1 | CASCADE | NO ACTION |
| `role_permissions(permission_id)` | `permissions(id)` | 0..N / 1 | CASCADE | NO ACTION |
| `role_permissions(role_id)` | `roles(id)` | 0..N / 1 | CASCADE | NO ACTION |
| `service_hour_actions(actor_user_id)` | `users(id)` | 0..N / 0..1 | SET NULL | NO ACTION |
| `service_hour_actions(service_hour_record_id)` | `service_hour_records(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `service_hour_records(registration_id, event_id, volunteer_user_id)` | `event_registrations(id, event_id, volunteer_user_id)` | 0..1 / 1 | RESTRICT | NO ACTION |
| `service_hour_records(event_id)` | `events(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `service_hour_records(registration_id)` | `event_registrations(id)` | 0..1 / 1 | RESTRICT | NO ACTION |
| `service_hour_records(reviewed_by_user_id)` | `users(id)` | 0..N / 0..1 | SET NULL | NO ACTION |
| `service_hour_records(submitted_by_user_id)` | `users(id)` | 0..N / 0..1 | SET NULL | NO ACTION |
| `service_hour_records(volunteer_user_id)` | `users(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `shortlist_selection_results(run_id)` | `shortlist_selection_runs(id)` | 0..N / 1 | CASCADE | NO ACTION |
| `shortlist_selection_runs(shortlist_id)` | `volunteer_shortlists(id)` | 0..N / 1 | CASCADE | NO ACTION |
| `system_reports(created_by_user_id)` | `users(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `testimonial_status_events(actor_user_id)` | `users(id)` | 0..N / 0..1 | SET NULL | NO ACTION |
| `testimonial_status_events(testimonial_id)` | `testimonials(id)` | 0..N / 1 | CASCADE | NO ACTION |
| `testimonials(created_by_user_id)` | `users(id)` | 0..N / 0..1 | SET NULL | NO ACTION |
| `testimonials(deleted_by_user_id)` | `users(id)` | 0..N / 0..1 | SET NULL | NO ACTION |
| `testimonials(status_changed_by_user_id)` | `users(id)` | 0..N / 0..1 | SET NULL | NO ACTION |
| `testimonials(submitter_user_id)` | `users(id)` | 0..N / 0..1 | RESTRICT | NO ACTION |
| `upshift_monthly_reports(created_by_user_id)` | `users(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `upshift_monthly_reports(organization_id)` | `organizations(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `user_profiles(profile_image_file_id)` | `files(id)` | 0..N / 0..1 | SET NULL | NO ACTION |
| `user_profiles(qualification_id)` | `qualifications(id)` | 0..N / 0..1 | RESTRICT | NO ACTION |
| `user_profiles(current_location_id)` | `locations(id)` | 0..N / 0..1 | RESTRICT | NO ACTION |
| `user_profiles(user_id)` | `users(id)` | 0..1 / 1 | CASCADE | NO ACTION |
| `user_roles(assigned_by_user_id)` | `users(id)` | 0..N / 0..1 | NO ACTION | NO ACTION |
| `user_roles(role_id)` | `roles(id)` | 0..N / 1 | NO ACTION | NO ACTION |
| `user_roles(user_id)` | `users(id)` | 0..1 / 1 | CASCADE | NO ACTION |
| `users(deleted_by_user_id)` | `users(id)` | 0..N / 0..1 | RESTRICT | NO ACTION |
| `volunteer_applications(reviewed_by_user_id)` | `users(id)` | 0..N / 0..1 | SET NULL | NO ACTION |
| `volunteer_applications(user_id)` | `users(id)` | 0..N / 1 | CASCADE | NO ACTION |
| `volunteer_awards(recognition_rule_id)` | `recognition_rules(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `volunteer_awards(volunteer_user_id)` | `users(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `volunteer_consent_actions(actor_user_id)` | `users(id)` | 0..N / 0..1 | SET NULL | NO ACTION |
| `volunteer_consent_actions(consent_id)` | `volunteer_consents(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `volunteer_consent_actions(document_file_id)` | `files(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `volunteer_consents(document_file_id)` | `files(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `volunteer_consents(organization_id)` | `organizations(id)` | 0..N / 0..1 | RESTRICT | NO ACTION |
| `volunteer_consents(reviewed_by_user_id)` | `users(id)` | 0..N / 0..1 | SET NULL | NO ACTION |
| `volunteer_consents(volunteer_user_id)` | `users(id)` | 0..N / 0..1 | SET NULL | NO ACTION |
| `volunteer_shortlist_members(shortlist_id)` | `volunteer_shortlists(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `volunteer_shortlist_members(volunteer_user_id)` | `users(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `volunteer_shortlists(owner_user_id)` | `users(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `workflow_events(recipient_user_id)` | `users(id)` | 0..N / 0..1 | SET NULL | NO ACTION |
| `yvia_period_reports(created_by_user_id)` | `users(id)` | 0..N / 1 | RESTRICT | NO ACTION |
| `yvia_period_reports(organization_id)` | `organizations(id)` | 0..N / 1 | RESTRICT | NO ACTION |

## Inspect columns, constraints, and indexes

Run these read-only queries against the database revision being audited.

```sql
SELECT table_name, ordinal_position, column_name, data_type, udt_name,
       is_nullable, character_maximum_length, column_default
FROM information_schema.columns WHERE table_schema = 'public'
ORDER BY table_name, ordinal_position;

SELECT conrelid::regclass AS relation, conname, pg_get_constraintdef(oid)
FROM pg_constraint WHERE connamespace = 'public'::regnamespace
ORDER BY conrelid::regclass::text, conname;

SELECT tablename, indexname, indexdef FROM pg_indexes
WHERE schemaname = 'public' ORDER BY tablename, indexname;
```
