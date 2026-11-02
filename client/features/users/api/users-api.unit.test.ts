import { describe, expect, it } from "vitest"
import type { ApiManagedUser } from "../types/managed-user"
import { mapApiManagedUser } from "./users-api"

const apiUser: ApiManagedUser = {
  id: "user-1",
  email: "user@example.test",
  status: "SUSPENDED",
  full_name: "",
  username: "test-user",
  first_name: "Test",
  middle_name: null,
  last_name: null,
  permissions: [],
  invitation_status: "NOT_APPLICABLE",
  roles: [
    { id: "role-1", code: "ADMIN", name: "Administrator" },
    { id: "role-2", code: "VOLUNTEER", name: "Volunteer" },
  ],
  email_verified_at: null,
  last_login_at: null,
  created_at: "2026-01-01T00:00:00Z",
  updated_at: "2026-01-01T00:00:00Z",
}

describe("managed user mapping", () => {
  it("retains API status while providing a display status and role labels", () => {
    expect(mapApiManagedUser(apiUser)).toMatchObject({
      fullName: "user@example.test",
      status: "INACTIVE",
      apiStatus: "SUSPENDED",
      role: "Administrator, Volunteer",
      roleCodes: ["ADMIN", "VOLUNTEER"],
      lastLogin: "Never",
    })
  })

  it("shows pending users and unassigned roles accurately", () => {
    expect(
      mapApiManagedUser({
        ...apiUser,
        status: "PENDING",
        roles: [],
        last_login_at: "invalid-date",
      })
    ).toMatchObject({
      status: "PENDING",
      role: "Unassigned",
      roleCodes: [],
      lastLogin: "Unavailable",
    })
  })

  it("does not expose programme data on account records", () => {
    const record = mapApiManagedUser(apiUser)
    for (const field of [
      "qualification",
      "organization",
      "volunteerTerm",
      "reasonForJoining",
      "dateOfBirth",
    ])
      expect(record).not.toHaveProperty(field)
    expect(record.username).toBe("test-user")
  })
})
