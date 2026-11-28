export const locationKeys = {
  all: ["locations"] as const,
  publicCountries: ["locations", "public", "countries"] as const,
  countryOptions: (structured: boolean) =>
    ["locations", "public", "countries", "options", structured] as const,
  country: (id: string) =>
    ["locations", "public", "countries", "detail", id] as const,
  publicStructure: (id: string) =>
    ["locations", "public", "structure", id] as const,
  publicAreas: (countryId: string) =>
    ["locations", "public", "areas", countryId] as const,
  paths: ["locations", "public", "paths"] as const,
  adminCountries: ["locations", "admin", "countries"] as const,
  adminTypes: (countryId: string) =>
    ["locations", "admin", "types", countryId] as const,
  adminRules: (countryId: string) =>
    ["locations", "admin", "rules", countryId] as const,
  adminAreas: (countryId: string) =>
    ["locations", "admin", "areas", countryId] as const,
}
