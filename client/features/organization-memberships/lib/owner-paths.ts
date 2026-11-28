import type { ProfileApplication } from "@/features/portfolios/lib/profile-paths"

export function ownerOrganizationFormHref(
  application?: ProfileApplication,
  flow?: "request"
) {
  const params = new URLSearchParams()
  if (application) params.set("application", application)
  if (flow) params.set("flow", flow)
  return `/dashboard/my-organizations/organization${params.size ? `?${params}` : ""}`
}
