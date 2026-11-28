import { describe, expect, it } from "vitest"
import { profileHref } from "./profile-paths"
import { dashboardRouteAccess } from "@/features/permissions/lib/route-access"

describe("combined profile navigation", () => {
  it("keeps the coordinator application intent through each editor", () => {
    expect(profileHref("overview", "cluster")).toBe(
      "/dashboard/profile?application=cluster"
    )
    expect(profileHref("personal", "dzongkhag")).toBe(
      "/dashboard/profile/edit?application=dzongkhag"
    )
    expect(profileHref("bio", "cluster")).toBe(
      "/dashboard/profile/bio?application=cluster"
    )
    expect(profileHref("programme")).toBe("/dashboard/profile/programme")
    expect(profileHref("organization")).toBe("/dashboard/profile/organization")
    expect(profileHref("complete", "cluster")).toBe(
      "/dashboard/profile/complete?application=cluster"
    )
  })
  it("protects profile reads, writes and photo uploads separately", () => {
    expect(dashboardRouteAccess("/dashboard/profile")).toEqual({
      all: ["profile.read"],
    })
    expect(dashboardRouteAccess("/dashboard/profile/identity")).toEqual({
      all: ["profile.read", "profile.update"],
    })
    expect(dashboardRouteAccess("/dashboard/profile/bio")).toEqual({
      all: ["profile.read", "profile.update"],
    })
    expect(dashboardRouteAccess("/dashboard/profile/participation")).toEqual({
      all: ["profile.read"],
    })
    expect(dashboardRouteAccess("/dashboard/profile/complete")).toEqual({
      all: ["profile.read", "profile.update"],
    })
    expect(dashboardRouteAccess("/dashboard/profile/organization")).toEqual({
      all: ["profile.read", "profile.update"],
    })
    expect(dashboardRouteAccess("/dashboard/profile/photo")).toEqual({
      all: ["profile.read", "profile.update", "files.upload"],
    })
    expect(dashboardRouteAccess("/dashboard/profile/unknown")).toBeNull()
    expect(dashboardRouteAccess("/dashboard/my-organizations")).toEqual({
      all: ["profile.read"],
    })
    expect(
      dashboardRouteAccess("/dashboard/my-organizations/requests/owned-request")
    ).toEqual({ all: ["profile.read"] })
    expect(
      dashboardRouteAccess("/dashboard/my-organizations/unknown")
    ).toBeNull()
    expect(dashboardRouteAccess("/dashboard/settings")).toEqual({ self: true })
    expect(dashboardRouteAccess("/dashboard/notifications")).toEqual({
      self: true,
    })
    expect(dashboardRouteAccess("/dashboard/assistant")).toEqual({ self: true })
  })
})
