import { describe, expect, it } from "vitest"
import type { ApiManagedUser, CreateApiUserInput } from "../types/managed-user"
import { mapApiManagedUser, toApiUserInput } from "./users-api"

const apiUser: ApiManagedUser = {
  id: "user-1",
  email: "user@example.test",
  status: "SUSPENDED",
  full_name: "",
  cid: null,
  date_of_birth: "2000-03-15T00:00:00Z",
  gender: "PREFER_NOT_TO_SAY",
  marital_status: null,
  phone: null,
  qualification: null,
  country: null,
  volunteer_term: null,
  organization: null,
  dzongkhag: null,
  gewog: null,
  chiwog: null,
  roles: [
    { id: "role-1", code: "ADMIN", name: "Administrator" },
    { id: "role-2", code: "VOLUNTEER", name: "Volunteer" },
  ],
  permissions: ["users.manage_all", "profile.read"],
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
      permissions: ["users.manage_all", "profile.read"],
      gender: "Prefer Not To Say",
      dateOfBirth: "2000-03-15",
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

  it("maps a volunteer's saved motivation into the user details", () => {
    expect(
      mapApiManagedUser({ ...apiUser, motivation: "To serve my community" })
        .reasonForJoining
    ).toBe("To serve my community")
    expect(
      mapApiManagedUser({ ...apiUser, motivation: null }).reasonForJoining
    ).toBe("")
  })

  it("normalizes human readable enum inputs for the API", () => {
    const input = {
      email: "user@example.test",
      full_name: "Test User",
      cid: null,
      date_of_birth: "2000-03-15",
      gender: "prefer not to say",
      marital_status: "  single  ",
      phone: null,
      qualification: null,
      country: "bhutan",
      volunteer_term: "term",
      organization: null,
      dzongkhag: "district",
      gewog: "",
      chiwog: "",
      role_id: "role-1",
    } satisfies Omit<CreateApiUserInput, "gender" | "marital_status"> & {
      gender: string
      marital_status: string
    }
    expect(toApiUserInput(input)).toMatchObject({
      gender: "PREFER_NOT_TO_SAY",
      marital_status: "SINGLE",
      email: "user@example.test",
      role_id: "role-1",
    })
  })
})
