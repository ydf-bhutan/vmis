# Onboarding API operation index

All paths include `/api/v1`. Request/response and security documentation is available in OpenAPI (`/docs`) and the existing native Bruno collection.

| Method | Path | Domain |
| --- | --- | --- |
| GET | /api/v1/organization-types | organizations (public) |
| GET | /api/v1/organizations | organizations (public) |
| GET | /api/v1/organizations/{organization_id} | organizations (public) |
| GET | /api/v1/admin/organization-types | organizations (admin) |
| POST | /api/v1/admin/organization-types | organizations (admin) |
| PATCH | /api/v1/admin/organization-types/{type_id} | organizations (admin) |
| POST | /api/v1/admin/organization-types/{type_id}/activate | organizations (admin) |
| POST | /api/v1/admin/organization-types/{type_id}/deactivate | organizations (admin) |
| GET | /api/v1/admin/organizations | organizations (admin) |
| POST | /api/v1/admin/organizations | organizations (admin) |
| GET | /api/v1/admin/organizations/{organization_id} | organizations (admin) |
| PATCH | /api/v1/admin/organizations/{organization_id} | organizations (admin) |
| POST | /api/v1/admin/organizations/{organization_id}/activate | organizations (admin) |
| POST | /api/v1/admin/organizations/{organization_id}/suspend | organizations (admin) |
| DELETE | /api/v1/admin/organizations/{organization_id} | organizations (admin); requires `organizations.delete`, rejects referenced records |
| POST | /api/v1/organization-registration-requests | organization registration requests |
| GET | /api/v1/me/organization-registration-requests | organization registration requests |
| GET | /api/v1/me/organization-registration-requests/{request_id} | organization registration requests |
| PATCH | /api/v1/me/organization-registration-requests/{request_id} | organization registration requests |
| POST | /api/v1/me/organization-registration-requests/{request_id}/resubmit | organization registration requests |
| POST | /api/v1/me/organization-registration-requests/{request_id}/cancel | organization registration requests |
| GET | /api/v1/admin/organization-registration-requests | organization registration requests |
| GET | /api/v1/admin/organization-registration-requests/{request_id} | organization registration requests |
| POST | /api/v1/admin/organization-registration-requests/{request_id}/approve | organization registration requests |
| POST | /api/v1/admin/organization-registration-requests/{request_id}/request-revision | organization registration requests |
| POST | /api/v1/admin/organization-registration-requests/{request_id}/reject | organization registration requests |
| GET | /api/v1/organization-registration-requests/{request_id}/supporting-document-url | organization registration requests |
| GET | /api/v1/me/organization-memberships | organization memberships |
| POST | /api/v1/me/organization-memberships | organization memberships |
| POST | /api/v1/me/organization-memberships/{membership_id}/make-primary | organization memberships |
| POST | /api/v1/me/organization-memberships/{membership_id}/leave | organization memberships |
| GET | /api/v1/coordinator/organization-memberships | organization memberships |
| GET | /api/v1/coordinator/organization-memberships/pending | organization memberships |
| POST | /api/v1/coordinator/organization-memberships/{membership_id}/approve | organization memberships |
| POST | /api/v1/coordinator/organization-memberships/{membership_id}/reject | organization memberships |
| POST | /api/v1/me/volunteer-registration | Volunteer onboarding (own) |
| GET | /api/v1/me/profile | Volunteer onboarding (own) |
| PATCH | /api/v1/me/profile | Volunteer onboarding (own) |
| GET | /api/v1/me/volunteer-profile | Volunteer onboarding (own) |
| PATCH | /api/v1/me/volunteer-profile | Volunteer onboarding (own) |
| GET | /api/v1/me/volunteer-consent | Volunteer onboarding (own) |
| POST | /api/v1/me/volunteer-consent | Volunteer onboarding (own) |
| PATCH | /api/v1/me/volunteer-consent | Volunteer onboarding (own) |
| POST | /api/v1/me/volunteer-consent/resubmit | Volunteer onboarding (own) |
| GET | /api/v1/me/volunteer-consent/document-url | Volunteer onboarding (own) |
| GET | /api/v1/me/volunteer-eligibility | Volunteer onboarding (own) |
| GET | /api/v1/admin/volunteer-consents | Volunteer consent review |
| GET | /api/v1/coordinator/volunteer-consents | Volunteer consent review |
| GET | /api/v1/admin/volunteer-consents/{consent_id} | Volunteer consent review |
| GET | /api/v1/coordinator/volunteer-consents/{consent_id} | Volunteer consent review |
| POST | /api/v1/admin/volunteer-consents/{consent_id}/verify | Volunteer consent review |
| POST | /api/v1/coordinator/volunteer-consents/{consent_id}/verify | Volunteer consent review |
| POST | /api/v1/admin/volunteer-consents/{consent_id}/request-revision | Volunteer consent review |
| POST | /api/v1/coordinator/volunteer-consents/{consent_id}/request-revision | Volunteer consent review |
| POST | /api/v1/admin/volunteer-consents/{consent_id}/reject | Volunteer consent review |
| POST | /api/v1/coordinator/volunteer-consents/{consent_id}/reject | Volunteer consent review |
| GET | /api/v1/admin/volunteer-consents/{consent_id}/document-url | Volunteer consent review |
| GET | /api/v1/coordinator/volunteer-consents/{consent_id}/document-url | Volunteer consent review |
| GET | /api/v1/admin/volunteers | Scoped Volunteer directory |
| GET | /api/v1/coordinator/volunteers | Scoped Volunteer directory |
| GET | /api/v1/admin/volunteers/{user_id} | Scoped Volunteer directory |
| GET | /api/v1/coordinator/volunteers/{user_id} | Scoped Volunteer directory |
| POST | /api/v1/coordinator-applications | coordinator applications |
| GET | /api/v1/me/coordinator-applications | coordinator applications |
| GET | /api/v1/me/coordinator-applications/{application_id} | coordinator applications |
| PATCH | /api/v1/me/coordinator-applications/{application_id} | coordinator applications |
| POST | /api/v1/me/coordinator-applications/{application_id}/resubmit | coordinator applications |
| POST | /api/v1/me/coordinator-applications/{application_id}/cancel | coordinator applications |
| GET | /api/v1/admin/coordinator-applications | coordinator applications |
| GET | /api/v1/admin/coordinator-applications/{application_id} | coordinator applications |
| POST | /api/v1/admin/coordinator-applications/{application_id}/approve | coordinator applications |
| POST | /api/v1/admin/coordinator-applications/{application_id}/request-revision | coordinator applications |
| POST | /api/v1/admin/coordinator-applications/{application_id}/reject | coordinator applications |
| GET | /api/v1/coordinator-applications/{application_id}/supporting-document-url | coordinator applications |
| GET | /api/v1/admin/coordinators | coordinator assignments |
| GET | /api/v1/admin/coordinators/{user_id} | coordinator assignments |
| GET | /api/v1/admin/organizations/{organization_id}/coordinators | coordinator assignments |
| GET | /api/v1/admin/administrative-areas/{area_id}/coordinators | coordinator assignments |
| POST | /api/v1/admin/organizations/{organization_id}/coordinators/{user_id}/assign | coordinator assignments |
| POST | /api/v1/admin/administrative-areas/{area_id}/coordinators/{user_id}/assign | coordinator assignments |
| POST | /api/v1/admin/organization-coordinator-assignments/{assignment_id}/deactivate | coordinator assignments |
| POST | /api/v1/admin/administrative-area-coordinator-assignments/{assignment_id}/deactivate | coordinator assignments |
| GET | /api/v1/onboarding/options | onboarding |
| POST | /api/v1/auth/register | onboarding |
| POST | /api/v1/auth/email-verification/request | onboarding |
| POST | /api/v1/auth/email-verification/confirm | onboarding |
| GET | /api/v1/me/onboarding-status | onboarding |
