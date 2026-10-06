import parsePhoneNumber, {
  getCountries,
  getCountryCallingCode,
  type CountryCode,
} from "libphonenumber-js/min"

export const defaultPhoneCountry: CountryCode = "BT"
const sharedCodeDefaults: CountryCode[] = [
  "US",
  "GB",
  "RU",
  "AU",
  "FI",
  "IT",
  "NO",
  "NZ",
  "FR",
  "RE",
  "GP",
  "CW",
  "MA",
]
const names = new Intl.DisplayNames(["en"], { type: "region" })
export const phoneCountries = getCountries()
  .map((country) => ({
    country,
    name: names.of(country) ?? country,
    callingCode: getCountryCallingCode(country),
  }))
  .sort((a, b) =>
    a.country === "BT"
      ? -1
      : b.country === "BT"
        ? 1
        : a.name.localeCompare(b.name)
  )

export function countryForPhone(
  value: string,
  preferred: CountryCode = defaultPhoneCountry
): CountryCode {
  if (!value.trim().startsWith("+")) return preferred
  const parsed = parsePhoneNumber(value, { extract: false })
  if (parsed?.countryCallingCode === getCountryCallingCode(preferred))
    return preferred
  if (parsed?.country) return parsed.country
  const digits = value.replace(/\D/g, "")
  const match = phoneCountries
    .filter((country) => digits.startsWith(country.callingCode))
    .sort((a, b) => b.callingCode.length - a.callingCode.length)[0]
  if (!match) return preferred
  return (
    sharedCodeDefaults.find(
      (country) => getCountryCallingCode(country) === match.callingCode
    ) ?? match.country
  )
}

export function nationalPhone(value: string, country: CountryCode): string {
  const trimmed = value.trim()
  const prefix = "+" + getCountryCallingCode(country)
  return trimmed.startsWith(prefix)
    ? trimmed.slice(prefix.length).trimStart()
    : trimmed
}

export function composePhone(national: string, country: CountryCode): string {
  if (!national.trim()) return ""
  const parsed = parsePhoneNumber(national, {
    defaultCountry: country,
    extract: false,
  })
  if (parsed?.isPossible()) return parsed.number
  return "+" + getCountryCallingCode(country) + national.replace(/\D/g, "")
}

export function phoneForApi(value: string): string {
  if (!value.trim()) return ""
  return (
    parsePhoneNumber(value, {
      defaultCountry: defaultPhoneCountry,
      extract: false,
    })?.number ?? value.trim()
  )
}

export function isPossibleRegistrationPhone(value: string): boolean {
  if (!/^[+\d\s().-]+$/.test(value)) return false
  return (
    parsePhoneNumber(value, {
      defaultCountry: defaultPhoneCountry,
      extract: false,
    })?.isPossible() ?? false
  )
}
