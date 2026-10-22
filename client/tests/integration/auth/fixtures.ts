import type { User } from "@/features/users/types/user"

export const apiOrigin = "https://api.vmis.test"
export const currentUser: User = {
  id: "a67db66d-8588-49a4-a64b-81de2eeb8fb3",
  email: "person@example.com",
  username: "test-person",
  full_name: "Test Person",
  status: "ACTIVE",
  permissions: [],
}

export function tokenResponse(accessToken = "synthetic-access-token") {
  return {
    success: true,
    message: "Authenticated",
    data: {
      access_token: accessToken,
      token_type: "bearer",
      expires_in: 900,
    },
  }
}

export const identityResponse = {
  success: true,
  message: "Current user retrieved successfully",
  data: currentUser,
}
