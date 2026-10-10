import type { OrganizationDraft } from "../types/registration"
import type { RegistrationCountry } from "../types/api"

export function changeLocation<T extends OrganizationDraft>(
  draft: T,
  name: keyof T,
  value: string,
  countries: RegistrationCountry[]
): T {
  const next = { ...draft, [name]: value }
  if (name === "country") {
    next.countryCode =
      countries.find((country) => country.id === value)?.iso2 ?? ""
    next.dzongkhag =
      next.gewog =
      next.chiwog =
      next.organizationId =
      next.organizationName =
        ""
  } else if (name === "dzongkhag") {
    next.gewog = next.chiwog = next.organizationId = next.organizationName = ""
  } else if (name === "gewog") next.chiwog = ""
  return next
}
