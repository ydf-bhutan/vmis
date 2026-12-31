import { describe, expect, it } from "vitest"
import {
  canReviewOrganizationRequests,
  catalogHub,
  catalogItems,
  catalogPermissions,
  navigationGroups,
  navigationItemActive,
  navigationItemVisible,
  personalizeItem,
  routeMatches,
  primaryItems,
  personalItems,
  myOrganizationsItem,
} from "./navigation"

describe("workspace navigation", () => {
  it("offers personal pages only with the permission each one needs", () => {
    const items = [
      ...primaryItems,
      ...navigationGroups.flatMap((group) => group.items),
      // The menu checks the appointment itself before showing the owner's profile.
    ].filter((item) => !item.publicCoordinatorOwner)
    const shown = (...codes: string[]) =>
      items
        .filter((item) => navigationItemVisible(item, new Set(codes), false))
        .map((item) => item.label)
    expect(shown()).toEqual([
      "Dashboard",
      "Notifications",
      "Announcements",
      "Resource Library",
    ])
    expect(shown("feedback.view")).toContain("Feedback")
    expect(shown("profile.read")).toContain("My coordinator applications")
    expect(shown("assistant.reporting.use")).toContain("Vimo Assistant")
  })

  it("offers Organization requests to coordinators only while area review is on", () => {
    const scoped = new Set(["organizations.requests.read_scoped"])
    expect(canReviewOrganizationRequests(scoped, true)).toBe(true)
    expect(canReviewOrganizationRequests(scoped, false)).toBe(false)
    expect(canReviewOrganizationRequests(scoped, undefined)).toBe(false)
    expect(
      canReviewOrganizationRequests(
        new Set(["organizations.requests.read_all"]),
        false
      )
    ).toBe(true)
    expect(canReviewOrganizationRequests(new Set(), true)).toBe(false)
  })

  it("keeps shortlist screens under the Volunteers sidebar item", () => {
    const people = navigationGroups.find((group) => group.id === "people")!
    const volunteers = people.items.find(
      (item) => item.href === "/dashboard/volunteers"
    )!
    expect(
      navigationItemActive(
        "/dashboard/volunteers/shortlists/id/edit",
        volunteers
      )
    ).toBe(true)
    expect(people.items.map((item) => item.href)).not.toContain(
      "/dashboard/volunteer-shortlisting"
    )
  })

  it("shows the organization directory to users with scoped or unscoped access", () => {
    const directory = navigationGroups
      .flatMap((group) => group.items)
      .find((item) => item.href === "/dashboard/organizations")!
    expect(
      navigationItemVisible(
        directory,
        new Set(["organizations.read_scoped", "profile.read"]),
        false
      )
    ).toBe(true)
    expect(
      navigationItemVisible(directory, new Set(["organizations.read"]), false)
    ).toBe(true)
    expect(
      navigationItemVisible(
        myOrganizationsItem,
        new Set(["profile.read", "organizations.read_scoped"]),
        false
      )
    ).toBe(true)
  })
  it("groups personal activities separately from directories and preserves access checks", () => {
    const personal = navigationGroups.find(
      (group) => group.id === "my-activities"
    )!
    const people = navigationGroups.find((group) => group.id === "people")!
    const events = navigationGroups.find((group) => group.id === "events")!
    expect(personal.items.map((item) => item.href)).toEqual([
      "/dashboard/my-organizations",
      "/dashboard/my-coordinator-applications",
      "/dashboard/my-skills-achievements",
      "/dashboard/volunteer-progress",
    ])
    for (const item of personal.items) {
      expect(
        primaryItems.some((candidate) => candidate.href === item.href)
      ).toBe(false)
      expect(
        people.items.some((candidate) => candidate.href === item.href)
      ).toBe(false)
      expect(
        events.items.some((candidate) => candidate.href === item.href)
      ).toBe(false)
      expect(navigationItemActive(item.href, item)).toBe(true)
      expect(
        personalItems.some((candidate) => candidate.href === item.href)
      ).toBe(false)
    }
    expect(navigationItemVisible(personal.items[2], new Set(), false)).toBe(
      false
    )
    expect(
      navigationItemVisible(personal.items[2], new Set(["profile.read"]), false)
    ).toBe(false)
    expect(
      navigationItemVisible(
        personal.items[2],
        new Set(["portfolio_records.manage_own"]),
        false
      )
    ).toBe(true)
    // An administrator can never be appointed as a coordinator.
    for (const [role, shown] of [
      ["ADMIN", false],
      ["VOLUNTEER", true],
    ] as const)
      expect(
        navigationItemVisible(
          personal.items[1],
          new Set(["profile.read"]),
          false,
          new Set([role])
        )
      ).toBe(shown)
    expect(navigationItemVisible(personal.items[3], new Set(), false)).toBe(
      false
    )
    expect(
      navigationItemVisible(personal.items[3], new Set(["hours.read"]), false)
    ).toBe(true)
    expect(primaryItems).not.toContain(myOrganizationsItem)
    expect(personal.items).toContain(myOrganizationsItem)
    expect(
      navigationItemVisible(
        myOrganizationsItem,
        new Set(["profile.read"]),
        false
      )
    ).toBe(true)
    expect(navigationItemVisible(myOrganizationsItem, new Set(), false)).toBe(
      false
    )
    expect(
      navigationItemActive(
        "/dashboard/my-organizations/requests/owned-request",
        myOrganizationsItem
      )
    ).toBe(true)
  })
  it("exposes distinct catalogs directly in one top-level group with an optional hub", () => {
    expect(catalogItems.length).toBeGreaterThan(0)
    expect(new Set(catalogItems.map((item) => item.href)).size).toBe(
      catalogItems.length
    )
    const sidebar = navigationGroups.flatMap((group) => group.items)
    expect(
      sidebar.filter((item) => item.href === catalogHub.href)
    ).toHaveLength(1)
    const group = navigationGroups.find((group) => group.id === "catalogs")!
    expect(group.label).toBe("Categories & Frameworks")
    expect(group.items.slice(0, -1)).toEqual(catalogItems)
    expect(group.items.at(-1)).toMatchObject({
      label: "View all",
      href: catalogHub.href,
    })
    expect(
      navigationGroups
        .find((group) => group.id === "administration")!
        .items.some((item) => item.href === catalogHub.href)
    ).toBe(false)
    expect(sidebar.some((item) => item.href === "#")).toBe(false)
  })

  it.each(catalogItems)(
    "highlights the direct $label link on list, creation and edit pages",
    (item) => {
      for (const suffix of ["", "/new", "/some-id/edit", "/"]) {
        expect(navigationItemActive(item.href + suffix, item)).toBe(true)
        expect(navigationItemActive(item.href + suffix, catalogHub)).toBe(false)
      }
    }
  )

  it("groups administrator settings separately and preserves permission checks", () => {
    const settings = navigationGroups.find((group) => group.id === "settings")!
    const administration = navigationGroups.find(
      (group) => group.id === "administration"
    )!
    expect(settings.label).toBe("Settings")
    expect(settings.items.map((item) => item.href)).toEqual([
      "/dashboard/audit-log-settings",
      "/dashboard/email-settings",
      "/dashboard/assistant-settings",
      "/dashboard/onboarding-settings",
      "/dashboard/event-settings",
      "/dashboard/report-routing",
      "/dashboard/portfolio-review-settings",
    ])
    for (const item of settings.items) {
      expect(
        administration.items.some((candidate) => candidate.href === item.href)
      ).toBe(false)
      expect(navigationItemVisible(item, new Set(), false)).toBe(false)
      expect(
        navigationItemVisible(
          item,
          new Set(item.permissions),
          false,
          new Set(["ADMIN"])
        )
      ).toBe(true)
      expect(navigationItemActive(item.href, item)).toBe(true)
    }
  })

  it("does not confuse similarly prefixed routes or highlight Dashboard on every page", () => {
    expect(routeMatches("/dashboard/users-archive", "/dashboard/users")).toBe(
      false
    )
    expect(routeMatches("/dashboard/skills", "/dashboard")).toBe(false)
    expect(navigationItemActive("/dashboard/skills-other", catalogHub)).toBe(
      false
    )
  })

  it("shows the hub only when at least one catalog is accessible", () => {
    expect(navigationItemVisible(catalogHub, new Set(), false)).toBe(false)
    for (const permission of catalogPermissions) {
      expect(
        navigationItemVisible(catalogHub, new Set([permission]), false)
      ).toBe(true)
    }
  })

  it("uses the organization-type management permission required by its page", () => {
    const item = catalogItems.find(
      (item) => item.href === "/dashboard/organization-types"
    )!
    expect(
      navigationItemVisible(
        item,
        new Set(["organizations.types.manage"]),
        false
      )
    ).toBe(true)
    expect(
      navigationItemVisible(item, new Set(["organizations.read"]), false)
    ).toBe(false)
  })

  it("keeps membership history available when automatic activation is enabled", () => {
    const item = navigationGroups
      .flatMap((group) => group.items)
      .find((item) => item.href === "/dashboard/organization-memberships")!
    expect(navigationItemVisible(item, new Set(), true)).toBe(false)
    expect(navigationItemVisible(item, new Set(item.permissions), false)).toBe(
      true
    )
    expect(navigationItemVisible(item, new Set(item.permissions), true)).toBe(
      true
    )
  })

  it("routes participants to their own testimonials while retaining manager navigation", () => {
    const item = navigationGroups
      .flatMap((group) => group.items)
      .find((item) => item.href === "/dashboard/testimonials")!
    expect(
      personalizeItem(item, new Set(["testimonials.read_own"]))
    ).toMatchObject({
      label: "My Testimonials",
      href: "/dashboard/testimonials/mine",
    })
    expect(personalizeItem(item, new Set(["testimonials.read_all"]))).toBe(item)
  })

  it("shows reporting tools according to role and grants", () => {
    const reportIndex = navigationGroups.findIndex(
      (group) => group.id === "reports"
    )
    expect(navigationGroups[reportIndex - 1].id).toBe("communication")
    expect(navigationGroups[reportIndex + 1].id).toBe("administration")
    const itemsFor = (role: string, ...grants: string[]) =>
      navigationGroups[reportIndex].items
        .filter((item) =>
          navigationItemVisible(
            item,
            new Set(["reports.read", ...grants]),
            false,
            new Set([role])
          )
        )
        .map((item) => item.label)

    expect(
      itemsFor(
        "ADMIN",
        "events.read",
        "reports.receive_all",
        "reports.configure_routing"
      )
    ).toEqual(["Programme reports", "Event reports", "Report submissions"])
    expect(
      itemsFor(
        "DZONGKHAG_COORDINATOR",
        "events.read",
        "reports.receive_district",
        "reports.configure_routing"
      )
    ).toEqual(["Programme reports", "Event reports", "Report submissions"])
    expect(
      itemsFor("CLUSTER_COORDINATOR", "events.read", "reports.submit_cluster")
    ).toEqual(["Programme reports", "Event reports", "Report submissions"])
    expect(itemsFor("CLUSTER_COORDINATOR")).toEqual(["Programme reports"])
    expect(itemsFor("VOLUNTEER")).toEqual([])
  })
})
