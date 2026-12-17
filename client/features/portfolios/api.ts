import { authenticatedApiRequest } from "@/lib/api/authenticated-request"
import type { ApiResponse } from "@/lib/api/types"
import type { PersonalProfileInput } from "@/features/account/types/account"
import type { PersonalProfile } from "@/features/registration/types/api"
import type { CompleteProfileInput, Portfolio, ProgrammeProfile } from "./types"
import type { SetupDraft, SetupDraftInput } from "./lib/setup-draft"
import { ApiError } from "@/lib/api/http"
import type { Consent } from "@/features/registration/types/api"
import type { WorkflowAction } from "@/features/management/lib/workflow"

export type OwnerConsent = Consent & {
  updated_at: string
  submitted_at: string
  actions: WorkflowAction[]
}
export async function getOwnConsent(signal?: AbortSignal) {
  try {
    return (
      await authenticatedApiRequest<ApiResponse<OwnerConsent>>(
        "/api/v1/me/volunteer-consent",
        { signal }
      )
    ).data
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) return null
    throw error
  }
}

export async function getProfileDraft(signal?: AbortSignal) {
  return (
    await authenticatedApiRequest<ApiResponse<SetupDraft | null>>(
      "/api/v1/me/portfolio/draft",
      { signal }
    )
  ).data
}
export async function saveProfileDraft(input: SetupDraftInput) {
  const { requestLocation, ...organization } = input.data.organization
  const data = {
    ...input.data,
    organization: {
      ...organization,
      organizationLogoFileId:
        organization.mode === "request"
          ? organization.organizationLogoFileId
          : "",
      ...(organization.mode === "request" && requestLocation
        ? { requestLocation }
        : {}),
    },
  }
  return (
    await authenticatedApiRequest<ApiResponse<SetupDraft>>(
      "/api/v1/me/portfolio/draft",
      { method: "PUT", body: JSON.stringify({ ...input, data }) }
    )
  ).data
}
export async function finishProfileDraft(
  version: number,
  joinVolunteer = false
) {
  return (
    await authenticatedApiRequest<ApiResponse<Portfolio>>(
      "/api/v1/me/portfolio/draft/finish",
      {
        method: "POST",
        body: JSON.stringify({
          version,
          ...(joinVolunteer && { join_volunteer: true }),
        }),
      }
    )
  ).data
}
export function discardProfileDraft(version: number) {
  return authenticatedApiRequest("/api/v1/me/portfolio/draft", {
    method: "DELETE",
    body: JSON.stringify({ version }),
  })
}

export function completeProfile(input: CompleteProfileInput) {
  return authenticatedApiRequest<ApiResponse<Portfolio>>(
    "/api/v1/me/portfolio",
    {
      method: "PUT",
      body: JSON.stringify(input),
    }
  )
}

export async function getMyPortfolio(signal?: AbortSignal) {
  return (
    await authenticatedApiRequest<ApiResponse<Portfolio>>(
      "/api/v1/me/portfolio",
      { signal }
    )
  ).data
}
export async function getStaffPortfolio(
  kind: "volunteers" | "coordinators",
  userId: string,
  signal?: AbortSignal
) {
  return (
    await authenticatedApiRequest<ApiResponse<Portfolio>>(
      `/api/v1/admin/${kind}/${encodeURIComponent(userId)}/portfolio`,
      { signal }
    )
  ).data
}
export async function getManagedPortfolio(
  userId: string,
  signal?: AbortSignal
) {
  return (
    await authenticatedApiRequest<ApiResponse<Portfolio>>(
      `/api/v1/admin/users/${encodeURIComponent(userId)}/portfolio`,
      { signal }
    )
  ).data
}
export type ManagedPortfolioInput = {
  personal?: PersonalProfileInput
  participation?: Partial<Omit<ProgrammeProfile, "qualification">>
}
export async function updateManagedPortfolio(
  userId: string,
  input: ManagedPortfolioInput
) {
  return (
    await authenticatedApiRequest<ApiResponse<Portfolio>>(
      `/api/v1/admin/users/${encodeURIComponent(userId)}/portfolio`,
      { method: "PATCH", body: JSON.stringify(input) }
    )
  ).data
}
export function updatePortfolioPersonal(input: PersonalProfileInput) {
  return authenticatedApiRequest<ApiResponse<PersonalProfile>>(
    "/api/v1/me/portfolio/personal",
    {
      method: "PATCH",
      body: JSON.stringify(input),
    }
  )
}

export async function saveProfileOrganization(
  organizationId: string,
  applicationMessageHtml?: string
) {
  return (
    await authenticatedApiRequest<ApiResponse<Portfolio>>(
      "/api/v1/me/portfolio/organization",
      {
        method: "PUT",
        body: JSON.stringify({
          organization_id: organizationId,
          application_message_html: applicationMessageHtml || undefined,
        }),
      }
    )
  ).data
}
export function updatePortfolioParticipation(
  input: Partial<Omit<ProgrammeProfile, "qualification">>
) {
  return authenticatedApiRequest("/api/v1/me/portfolio/participation", {
    method: "PATCH",
    body: JSON.stringify(input),
  })
}
