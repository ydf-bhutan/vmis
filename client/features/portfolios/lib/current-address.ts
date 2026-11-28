import type { Portfolio } from "../types"

export function currentAddress(data: Portfolio): string {
  return [
    data.country?.name,
    ...data.location_path.map((node) => node.name),
    data.country?.iso2 !== "BT" ? data.profile?.address_text : null,
  ]
    .filter(Boolean)
    .join(" / ")
}
