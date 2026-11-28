"use client"
import {
  useCountry,
  useLocationPath,
} from "@/features/locations/hooks/use-public-locations"
export function OrganizationAddress({
  countryId,
  locationId,
}: {
  countryId?: string | null
  locationId?: string | null
}) {
  const country = useCountry(countryId ?? "")
  const path = useLocationPath(locationId ?? "")
  const label = [
    path.data?.country.name ?? country.data?.name,
    ...(path.data?.locations ?? []).map((item) => item.name),
  ]
    .filter(Boolean)
    .join(" / ")
  return (
    <span>
      {label ||
        (country.isFetching || path.isFetching
          ? "Loading address…"
          : "Not provided")}
    </span>
  )
}
