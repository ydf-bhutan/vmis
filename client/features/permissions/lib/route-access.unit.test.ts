import { vimoPermissions } from "@/features/dashboard/lib/navigation"
import { readdirSync } from "node:fs"
import { join } from "node:path"
import { describe, expect, it } from "vitest"
import { dashboardPageShapes, dashboardRouteAccess } from "./route-access"

function pages(directory: string): string[] {
  return readdirSync(directory, { withFileTypes: true }).flatMap((entry) =>
    entry.isDirectory()
      ? pages(join(directory, entry.name))
      : entry.name === "page.tsx"
        ? [join(directory, entry.name)]
        : []
  )
}

describe("dashboard route policy", () => {
  it("covers every dashboard page, including direct editor URLs", () => {
    const root = join(process.cwd(), "app", "dashboard")
    const routes = pages(root).map(
      (path) =>
        "/dashboard" +
        path
          .slice(root.length)
          .replaceAll("\\", "/")
          .replace(/\/page\.tsx$/, "")
          .replace(/\[[^\]]+\]/g, "record-id")
    )
    expect(routes.length).toBeGreaterThan(50)
    for (const route of routes)
      expect(dashboardRouteAccess(route), route).not.toBeNull()
    for (const page of pages(root)) {
      const relative = page
        .slice(root.length)
        .replaceAll("\\", "/")
        .replace(/\/page\.tsx$/, "")
        .replace(/^\//, "")
      if (!relative) continue
      const [section, ...parts] = relative.split("/")
      const shape = parts
        .map((part) => (part.startsWith("[") ? ":id" : part))
        .join("/")
      expect(dashboardPageShapes[section], relative).toContain(shape)
    }
  })

  it("requires all API prerequisites for privileged editors", () => {
    expect(dashboardRouteAccess("/dashboard/assistant-settings")).toEqual({
      all: ["assistant.settings.read"],
    })
    expect(dashboardRouteAccess("/dashboard/users/new")?.all).toEqual([
      "users.create",
      "roles.assign",
    ])
    expect(
      dashboardRouteAccess("/dashboard/roles-permissions/new")?.all
    ).toContain("permissions.update")
    expect(dashboardRouteAccess("/dashboard/sdgs/id/edit")?.all).toEqual([
      "sdgs.read",
      "sdgs.update",
    ])
  })

  it("applies volunteer directory permissions to shortlist routes", () => {
    const directoryAccess = dashboardRouteAccess("/dashboard/volunteers")
    expect(directoryAccess).toEqual({
      any: ["volunteers.read_all", "volunteers.read_scoped"],
    })
    for (const path of [
      "/dashboard/volunteers/shortlists/new",
      "/dashboard/volunteers/shortlists/id",
      "/dashboard/volunteers/shortlists/id/edit",
      "/dashboard/volunteer-shortlisting/id",
    ]) {
      expect(dashboardRouteAccess(path)).toEqual(directoryAccess)
    }
  })

  it("requires coordinator read access for public profile review routes", () => {
    const access = { all: ["coordinators.assignments.read"] }
    expect(dashboardRouteAccess("/dashboard/coordinators")).toEqual({
      any: [
        "coordinators.assignments.read",
        "coordinators.assignments.read_scoped",
      ],
    })
    expect(dashboardRouteAccess("/dashboard/coordinators/id")).toEqual(access)
    expect(
      dashboardRouteAccess("/dashboard/coordinators/public-profiles/id")
    ).toEqual(access)
    expect(dashboardRouteAccess("/dashboard/public-coordinators/id")).toEqual(
      access
    )
  })

  it("allows scoped coordinator organization pages without granting creation", () => {
    expect(
      dashboardRouteAccess("/dashboard/my-organizations/manage/id")
    ).toEqual({ any: ["organizations.read", "organizations.read_scoped"] })
    expect(
      dashboardRouteAccess("/dashboard/my-organizations/manage/id/edit")
    ).toEqual({ any: ["organizations.update", "organizations.update_scoped"] })
    expect(dashboardRouteAccess("/dashboard/organizations")).toEqual({
      any: ["organizations.read", "organizations.read_scoped"],
    })
    expect(dashboardRouteAccess("/dashboard/organizations/id/edit")).toEqual({
      any: ["organizations.update", "organizations.update_scoped"],
    })
    expect(dashboardRouteAccess("/dashboard/organizations/new")).toEqual({
      all: ["organizations.read", "organizations.create"],
    })
  })

  it("fails closed for unclassified dashboard sections", () => {
    expect(dashboardRouteAccess("/dashboard/new-sensitive-module")).toBeNull()
    expect(dashboardRouteAccess("/dashboardish/users")).toBeNull()
    expect(
      dashboardRouteAccess("/dashboard/sdgs/id/unguarded-action")
    ).toBeNull()
  })

  it("asks for the permission a personal page needs to work", () => {
    expect(dashboardRouteAccess("/dashboard/feedback")).toEqual({
      any: ["feedback.submit", "feedback.view"],
    })
    expect(dashboardRouteAccess("/dashboard/assistant")).toEqual({
      any: vimoPermissions,
    })
    for (const kind of ["", "/cluster", "/dzongkhag"])
      expect(
        dashboardRouteAccess(`/dashboard/my-coordinator-applications${kind}`)
      ).toEqual({ all: ["profile.read"] })
  })

  it("keeps authenticated audience content available without management rights", () => {
    expect(
      dashboardRouteAccess(
        "/dashboard/my-coordinator-applications/4afe8660-e3d6-403a-b9d9-7f016bdfd2b9"
      )
    ).toEqual({ self: true })
    expect(dashboardRouteAccess("/dashboard/resources")).toEqual({ self: true })
    expect(
      dashboardRouteAccess("/dashboard/feedback/owned-submission")
    ).toEqual({ self: true })
    expect(dashboardRouteAccess("/dashboard/announcements/id")).toEqual({
      self: true,
    })
    expect(dashboardRouteAccess("/dashboard/settings/security")).toEqual({
      self: true,
    })
  })
})
