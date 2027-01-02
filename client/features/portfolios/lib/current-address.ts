import type { Portfolio } from "../types"

export function currentAddress(data: Portfolio): string {
  return data.location_path.map((node) => node.name).join(" / ")
}
