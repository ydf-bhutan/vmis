import { authenticatedApiRequest } from "@/lib/api/authenticated-request"
import type { ApiResponse } from "@/lib/api/types"
import type { Appearance } from "../lib/appearance"

export async function saveAppearance(appearance: Appearance) {
  return (
    await authenticatedApiRequest<ApiResponse<Appearance>>(
      "/api/v1/me/appearance",
      { method: "PUT", body: JSON.stringify(appearance) }
    )
  ).data
}
