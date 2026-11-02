import { ApiError } from "@/lib/api/http"
import {
  ownRecords,
  registrationRequest,
} from "@/features/registration/api/registration-api"
import type {
  OrganizationRequest,
  Application,
  Membership,
} from "@/features/registration/types/api"

export async function submitOrganization(
  payload: Record<string, unknown>
): Promise<OrganizationRequest> {
  try {
    return await registrationRequest<OrganizationRequest>(
      "/organization-registration-requests",
      "POST",
      payload
    )
  } catch (error) {
    if (
      error instanceof ApiError &&
      (error.status === 0 || error.status === 409)
    ) {
      const rows = await ownRecords<OrganizationRequest>(
        "/me/organization-registration-requests"
      )
      const match = rows.find(
        (row) =>
          row.status === "PENDING" &&
          row.organization_name === payload.organization_name &&
          row.organization_type_id === payload.organization_type_id &&
          row.location_id === payload.location_id &&
          row.country_id === (payload.country_id ?? null) &&
          [
            "logo_file_id",
            "email",
            "phone",
            "registration_number",
            "registration_certificate_file_id",
            "registration_status",
            "registration_exemption_reason",
            "year_of_establishment",
            "acronym",
            "website_url",
            "vision",
            "mission",
          ].every(
            (key) =>
              row[key as keyof OrganizationRequest] === (payload[key] ?? null)
          )
      )
      if (match) return match
    }
    throw error
  }
}
export async function submitMembership(
  organizationId: string
): Promise<Membership> {
  const rows = await ownRecords<Membership>("/me/organization-memberships")
  const current = rows.find(
    (row) =>
      row.organization_id === organizationId &&
      ["PENDING", "ACTIVE"].includes(row.status)
  )
  if (current) {
    if (current.status === "ACTIVE" && !current.is_primary)
      return registrationRequest<Membership>(
        `/me/organization-memberships/${current.id}/make-primary`,
        "POST"
      )
    if (!current.is_primary)
      throw new Error(
        "This organization / institution membership is still pending. Complete its review before making it your primary affiliation."
      )
    return current
  }
  try {
    return await registrationRequest<Membership>(
      "/me/organization-memberships",
      "POST",
      { organization_id: organizationId, is_primary: true }
    )
  } catch (error) {
    if (
      error instanceof ApiError &&
      (error.status === 0 || error.status === 409)
    ) {
      const match = (
        await ownRecords<Membership>("/me/organization-memberships")
      ).find(
        (row) =>
          row.organization_id === organizationId &&
          ["PENDING", "ACTIVE"].includes(row.status)
      )
      if (match) return match
    }
    throw error
  }
}
export async function submitApplication(
  payload: Record<string, unknown>
): Promise<Application> {
  try {
    return await registrationRequest<Application>(
      "/coordinator-applications",
      "POST",
      payload
    )
  } catch (error) {
    if (
      error instanceof ApiError &&
      (error.status === 0 ||
        error.status === 409 ||
        (error.status === 404 && Boolean(payload.draft_id)))
    ) {
      const match = (
        await ownRecords<Application>("/me/coordinator-applications")
      ).find(
        (row) =>
          row.status === "PENDING" &&
          row.application_type === payload.application_type &&
          [
            "reason",
            "designation",
            "experience",
            "registration_certificate_file_id",
            "registration_status",
            "registration_exemption_reason",
            "year_of_establishment",
            "acronym",
            "website_url",
            "vision",
            "mission",
            "psea_certificate_file_id",
          ].every(
            (key) => row[key as keyof Application] === (payload[key] ?? null)
          ) &&
          (payload.organization_id
            ? row.organization_id === payload.organization_id
            : payload.organization_registration_request_id
              ? row.organization_registration_request_id ===
                payload.organization_registration_request_id
              : row.administrative_area_id === payload.administrative_area_id)
      )
      if (match) return match
    }
    throw error
  }
}
