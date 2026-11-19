import type { Portfolio } from "../types"

export function missingProfileDetails(data: Portfolio) {
  return [
    {
      label: "nationality",
      complete: Boolean(data.profile?.nationality_country_id),
      view: "personal" as const,
    },
    {
      label: "name",
      complete: Boolean(data.account.first_name || data.profile?.first_name),
      view: "identity" as const,
    },
    {
      label: "date of birth",
      complete: Boolean(data.profile?.date_of_birth),
      view: "personal" as const,
    },
    {
      label: "gender",
      complete: Boolean(data.profile?.gender),
      view: "personal" as const,
    },
    {
      label: "phone number",
      complete: Boolean(data.profile?.phone),
      view: "personal" as const,
    },
    {
      label: "organization",
      complete:
        data.organization_setup?.complete ??
        Boolean(
          data.membership &&
          ["PENDING", "REVISION_REQUIRED", "ACTIVE"].includes(
            data.membership.status
          )
        ),
      view: "organization" as const,
    },
  ].filter((item) => !item.complete)
}
