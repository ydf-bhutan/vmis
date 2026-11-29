# VMIS Feature-Wise Test Cases

**Evidence date:** 2026-11-29  
**Scope:** Backend tests for events, participants, QR attendance, service hours, portfolios, reports, and volunteer/coordinator management. AI, frontend, performance, and UAT are excluded.

## Evidence used

- Latest integration report: [`integration-evidence.xml`](integration-evidence.xml), timestamp 2026-11-29 21:29 +06. It records **516 passed, 3 skipped, 0 failed** (519 collected). Assistant integration tests were excluded.
- Full backend report for unit and concurrency cases: [`junit-ca4-2026-11-29.xml`](junit-ca4-2026-11-29.xml), timestamp 2026-11-29 16:57 +06. It records **2,430 passed, 7 skipped, 0 failed** (2,437 collected), with unfinished assistant test trees excluded.

“Actual Result” records the JUnit outcome and the assertion-level behavior represented by the referenced test. It does not imply manual or production verification.

## Events and participants

This area covers event publication and visibility, volunteer eligibility and registration, capacity, participant history, and event session integrity.

| Test Case ID | Test Scenario | Test Case | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|
| EVT-01 | Publish and list an event | `tests/integration/events/test_event_workflows.py::test_publish_calendar_and_private_management` | Published event appears in the appropriate calendar; private management data stays protected. | JUnit passed; assertions confirmed publication and access behavior. | Passed |
| EVT-02 | Apply audience and onboarding eligibility gates | `tests/integration/events/test_event_workflows.py::test_event_audience_and_onboarding_gate` | Ineligible or out-of-audience volunteers cannot register. | JUnit passed; gates were enforced. | Passed |
| EVT-03 | Enforce registration capacity | `tests/unit/events/test_event_registration.py::test_registration_enforces_personal_limits_and_capacity[capacity]` | Registration is rejected at the event capacity limit. | JUnit passed; capacity rejection asserted. | Passed |
| EVT-04 | Make repeated registration idempotent | `tests/unit/events/test_event_registration.py::test_repeated_registration_returns_existing_record_without_new_write` | A repeated request returns the existing registration without creating another record. | JUnit passed; existing record was reused. | Passed |
| EVT-05 | Restore a cancelled registration safely | `tests/unit/events/test_event_registration.py::test_cancelled_registration_can_be_restored_without_old_attendance` | Restored registration does not inherit stale attendance. | JUnit passed; attendance was reset. | Passed |
| EVT-06 | Prevent cross-event session attendance | `tests/integration/events/test_event_workflows.py::test_session_attendance_rejects_registration_for_another_event` | A session cannot reference a registration from another event. | JUnit passed; database identity constraint rejected the mismatch. | Passed |
| EVT-07 | Preserve participant history across event lifecycle changes | `tests/integration/events/test_event_workflows.py::test_event_unpublish_republish_and_delete_preserve_registration_history` | Unpublish, republish, and delete operations retain protected registration history. | JUnit passed; history remained available. | Passed |

## QR attendance

Tests cover QR payload validation, registered-volunteer scanning, session QR issuance, attendance review, and invalid scan timing. QR parsing and business workflows are exercised by backend tests; no frontend camera behavior is included.

| Test Case ID | Test Scenario | Test Case | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|
| QRA-01 | Reject malformed or unsupported QR payloads | `tests/unit/events/test_event_registration.py::test_attendance_scan_rejects_invalid_qr_before_database_access[not-json]` (parameterized) | Invalid JSON, missing required fields, or unsupported actions are rejected before database access. | JUnit passed for all recorded parameters. | Passed |
| QRA-02 | Require an existing event registration | `tests/unit/events/test_event_registration.py::test_attendance_scan_requires_existing_registration` | An unregistered volunteer cannot check in using a QR payload. | JUnit passed; scan was rejected. | Passed |
| QRA-03 | Check in a registered volunteer | `tests/unit/events/test_event_registration.py::test_registered_volunteer_can_scan_check_in` | A valid registered-volunteer check-in updates attendance. | JUnit passed; attendance update was asserted. | Passed |
| QRA-04 | Issue distinct check-in and check-out codes and scan through the API | `tests/integration/events/test_event_workflows.py::test_attendance_feedback_report_and_certificate` | QR actions have distinct payloads; valid scans update attendance or require review when the event timing requires it. | JUnit passed; endpoint flow and review state were asserted. | Passed |
| QRA-05 | Handle multi-session QR attendance and review corrections | `tests/integration/events/test_event_workflows.py::test_daily_attendance_review_correction_and_badge_threshold` | Session-specific codes map to the correct day; invalid timing is rejected; coordinator corrections drive verified hours and badge thresholds. | JUnit passed; scan, review, finalization, and threshold assertions passed. | Passed |

## Service hours

This area covers verified hour calculation from attendance and contributions, overlap prevention, manual review, and protection against client-supplied overrides.

| Test Case ID | Test Scenario | Test Case | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|
| SHR-01 | Count overlapping hour sources once | `tests/unit/events/test_coordinator_hours.py::test_overlapping_credits_are_counted_once_in_the_combined_total` | Overlapping participation and contribution credits do not inflate the combined total. | JUnit passed; overlap was counted once. | Passed |
| SHR-02 | Credit completed event creator correctly | `tests/unit/events/test_coordinator_hours.py::test_completed_event_credits_creator_without_a_contribution_record` | Eligible completed-event creator hours are represented even without a separate contribution row. | JUnit passed; creator credit was asserted. | Passed |
| SHR-03 | Reject event-level hour override of daily attendance | `tests/integration/events/test_event_workflows.py::test_daily_attendance_hours_cannot_be_replaced_by_event_override` | Event override cannot replace session-level attendance hours. | JUnit passed; override was rejected/ignored as asserted. | Passed |
| SHR-04 | Review overlapping coordinator contributions | `tests/integration/events/test_event_workflows.py::test_coordinator_contributions_review_and_overlap` | Contribution decisions preserve review rules and avoid duplicate overlapping credits. | JUnit passed; review and overlap outcomes were asserted. | Passed |
| SHR-05 | Correct attendance and verify resulting hours | `tests/integration/events/test_event_workflows.py::test_attendance_feedback_report_and_certificate` | Hours are not verified from an unreviewed scan; authorized attendance review creates verified hours. | JUnit passed; review produced the asserted verified-hour record. | Passed |

## Portfolios and portfolio records

Tests cover owner profile completion, affiliation integrity, private evidence, review policies, revisions, limits, and coordinator/administrator scope.

| Test Case ID | Test Scenario | Test Case | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|
| PRT-01 | Save a complete profile atomically | `tests/integration/onboarding/test_portfolios.py::test_complete_profile_rolls_back_all_sections_and_events_on_catalog_failure` | A failed catalog write rolls back all profile sections and emitted events. | JUnit passed; rollback was asserted. | Passed |
| PRT-02 | Reject privilege or identity fields from owner edits | `tests/integration/onboarding/test_portfolios.py::test_complete_profile_requires_owner_permissions_and_rejects_privilege_fields` | Owner edits require the correct permission and cannot set privileged fields. | JUnit passed; unauthorized fields/actions were rejected. | Passed |
| PRT-03 | Fail closed when review policy is absent | `tests/integration/onboarding/test_portfolio_records.py::test_missing_policy_fails_closed_without_promoting_evidence` | Evidence is not promoted without a valid policy. | JUnit passed; promotion was blocked. | Passed |
| PRT-04 | Validate policy versions and updates atomically | `tests/integration/onboarding/test_portfolio_records.py::test_policy_permissions_versions_validation_and_atomic_updates` | Invalid or unauthorized policy updates do not partially apply. | JUnit passed; validation and atomicity assertions passed. | Passed |
| PRT-05 | Keep unverified submissions within publication limits | `tests/integration/onboarding/test_portfolio_records.py::test_no_verification_publishes_without_claiming_review_and_preserves_limits[SKILL]` | The no-review policy does not fabricate a review decision and still enforces limits. | JUnit passed; policy and limit assertions passed. | Passed |
| PRT-06 | Restrict previews to approved records and exact private evidence | `tests/integration/onboarding/test_portfolio_records.py::test_approved_only_profile_and_private_preview` | Only approved profile content is public; private preview remains authorized. | JUnit passed; visibility assertions passed. | Passed |
| PRT-07 | Reject self-approval and future achievement dates | `tests/integration/onboarding/test_portfolio_records.py::test_admin_cannot_self_approve_and_future_achievement_is_rejected` | Submitter cannot approve their own record; future achievement date is rejected. | JUnit passed; both negative cases were asserted. | Passed |
| PRT-08 | Prevent concurrent policy edits from overwriting one another | `tests/concurrency/onboarding/test_portfolio_records_concurrency.py::test_competing_policy_edits_do_not_overwrite_each_other` | Concurrent edits do not silently overwrite a competing update. | Full-suite JUnit passed; concurrency assertions passed. | Passed |

## Reports

Tests cover report calculations, role and geography scope, export behavior, and event feedback/attendance reporting workflows.

| Test Case ID | Test Scenario | Test Case | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|
| RPT-01 | Calculate attendance rate from registered participants | `tests/unit/reports/test_report_rules.py::test_attendance_rate_uses_registrations_as_denominator` | Attendance rate uses registrations as its denominator. | Full-suite JUnit passed; denominator assertion passed. | Passed |
| RPT-02 | Bound reported attendance rate | `tests/unit/reports/test_report_rules.py::test_attendance_rate_cannot_exceed_one_hundred_percent` | Calculated rate never exceeds 100 percent. | Full-suite JUnit passed; upper-bound assertion passed. | Passed |
| RPT-03 | Enforce role precedence and report-kind boundaries | `tests/unit/reports/test_report_rules.py::test_report_scope_uses_role_precedence_and_kind_boundaries` | A user sees only report types allowed by current role/scope precedence. | Full-suite JUnit passed; scope assertions passed. | Passed |
| RPT-04 | Exercise coordinator report workflow | `tests/unit/reports/test_report_rules.py::test_coordinator_report_pages_match_their_workflow` | Coordinator report pages follow the expected workflow and scope. | Full-suite JUnit passed; workflow assertions passed. | Passed |
| RPT-05 | Submit a consolidated Dzongkhag report | `tests/unit/reports/test_report_rules.py::test_dzongkhag_consolidated_report_workflow` | Consolidated report flow enforces its required review and state behavior. | Full-suite JUnit passed; workflow assertions passed. | Passed |
| RPT-06 | Require sources and narrative for consolidated submission | `tests/unit/reports/test_report_rules.py::test_consolidated_submission_requires_sources_and_narrative` | Submission without required sources or narrative is rejected. | Full-suite JUnit passed; missing-field checks passed. | Passed |
| RPT-07 | Export event attendance and feedback report | `tests/integration/events/test_event_workflows.py::test_attendance_feedback_report_and_certificate` | Authorized event report and certificate workflow returns the expected records/artifacts. | Latest integration JUnit passed; response and artifact assertions passed. | Passed |

## Volunteer and coordinator management

Tests cover volunteer eligibility/profile/consent, coordinator applications, reviewer authorization, appointments, live assignment scope, and role restoration.

| Test Case ID | Test Scenario | Test Case | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|
| VCM-01 | Evaluate volunteer eligibility | `tests/unit/volunteers/test_eligibility.py::test_verified_volunteer_with_active_membership_is_eligible` | Verified volunteer with active membership is eligible. | Full-suite JUnit passed; eligibility was asserted. | Passed |
| VCM-02 | Identify missing volunteer prerequisites | `tests/unit/volunteers/test_eligibility.py::test_missing_prerequisites_report_all_blocking_reasons` | Eligibility reports each blocking prerequisite. | Full-suite JUnit passed; blockers were asserted. | Passed |
| VCM-03 | Restrict enrollment to active verified accounts | `tests/unit/volunteers/test_participation_access.py::test_only_active_verified_accounts_can_enroll[DEACTIVATED-True]` | Deactivated or unverified accounts cannot enroll. | Full-suite JUnit passed; enrollment was denied. | Passed |
| VCM-04 | Require verified email when policy demands it | `tests/unit/coordinators/test_applications.py::test_submission_requires_verified_email_when_policy_enabled` | Unverified coordinator applicant cannot submit under the policy. | Full-suite JUnit passed; submission was denied. | Passed |
| VCM-05 | Approve an application with assignment and review history | `tests/unit/coordinators/test_applications.py::test_approval_creates_assignment_and_review_history` | Approval creates the appointment and corresponding review history. | Full-suite JUnit passed; both records were asserted. | Passed |
| VCM-06 | Enforce active verified applicant requirements | `tests/unit/coordinators/test_assignments.py::test_assignment_requires_active_verified_applicant[DEACTIVATED-True-active]` | Deactivated applicants cannot receive coordinator assignments. | Full-suite JUnit passed; assignment was rejected. | Passed |
| VCM-07 | Enforce active assignment scope for coordinator access | `tests/unit/coordinators/test_scope.py::test_scoped_coordinator_needs_current_assignment` | Scoped coordinator access requires a current assignment. | Full-suite JUnit passed; missing/current scope behavior was asserted. | Passed |
| VCM-08 | Recheck live assignment before deactivation | `tests/unit/coordinators/test_assignments.py::test_deactivation_rechecks_live_assignment_under_lock[True]` | Assignment state is rechecked under lock before deactivation. | Full-suite JUnit passed; locked state check was asserted. | Passed |
| VCM-09 | Restore ordinary role after last appointment ends | `tests/unit/coordinators/test_assignments.py::test_last_assignment_restores_the_user_role[ended-True]` | Ending the last active appointment restores the user role. | Full-suite JUnit passed; role restoration was asserted. | Passed |
| VCM-10 | Grant and revoke event coordinator access | `tests/integration/events/test_event_workflows.py::test_admin_can_grant_and_revoke_event_coordinator_access` | Authorized administrator can grant and revoke event-scoped coordinator access. | Latest integration JUnit passed; both transitions were asserted. | Passed |

## Coverage gaps

- This document lists representative cases, not every test in the suites. Passing JUnit entries verify the referenced assertions only.
- QR attendance is covered at service/unit level and by database-backed API workflows; camera capture, device scanning, and frontend rendering are excluded by scope.
- Tests use synthetic data and selected external-service doubles. They do not establish production-provider behavior or user acceptance.
- The reports listed here cover selected calculations, scope rules, workflows, and event exports; they do not prove every filter, data combination, or reporting format.
- These results do not represent a performance/load test or a complete security audit.
