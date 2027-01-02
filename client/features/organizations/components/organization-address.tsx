"use client"
import { useLocationPath } from "@/features/locations/hooks/use-public-locations"

export function OrganizationAddress({
  locationId,
}: {
  locationId?: string | null
}) {
  const path = useLocationPath(locationId ?? "")
  const label = path.data?.locations.map((item) => item.name).join(" / ")
  return (
    <span>
      {label || (path.isFetching ? "Loading address…" : "Not provided")}
    </span>
  )
}
