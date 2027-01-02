import type { OrganizationDraft } from "../types/registration"

export function changeLocation<T extends OrganizationDraft>(
  draft: T,
  name: keyof T,
  value: string
): T {
  const next = { ...draft, [name]: value }
  if (name === "dzongkhag")
    next.gewog = next.chiwog = next.organizationId = next.organizationName = ""
  else if (name === "gewog") next.chiwog = ""
  return next
}
