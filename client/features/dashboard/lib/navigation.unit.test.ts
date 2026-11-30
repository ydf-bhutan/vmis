import { describe, expect, it } from "vitest"
import {
  catalogHub,
  catalogItems,
  catalogPermissions,
  navigationGroupVisible,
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

  it("shows the full organization directory only to users with unscoped access", () => {
    const directory = navigationGroups
      .flatMap((group) => group.items)
      .find((item) => item.href === "/dashboard/organizations")!
    expect(
      navigationItemVisible(
        directory,
        new Set(["organizations.read_scoped", "profile.read"]),
        false
      )
    ).toBe(false)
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
    ).toBe(true)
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
      "/dashboard/assistant-settings",
      "/dashboard/onboarding-settings",
      "/dashboard/portfolio-review-settings",
    ])
    for (const item of settings.items) {
      expect(
        administration.items.some((candidate) => candidate.href === item.href)
      ).toBe(false)
      expect(navigationItemVisible(item, new Set(), false)).toBe(false)
      expect(
        navigationItemVisible(item, new Set(item.permissions), false)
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

  it("shows the role-specific report pages between communication and administration", () => {
    const reportIndex = navigationGroups.findIndex(
      (group) => group.id === "reports"
    )
    expect(navigationGroups[reportIndex - 1].id).toBe("communication")
    expect(navigationGroups[reportIndex + 1].id).toBe("administration")
    const itemsFor = (role: string) =>
      navigationGroups[reportIndex].items
        .filter((item) =>
          navigationItemVisible(
            item,
            new Set(["reports.read"]),
            false,
            new Set([role])
          )
        )
        .map((item) => item.label)

    expect(itemsFor("ADMIN")).toEqual([
      "Reports Overview",
      "Volunteer Reports",
      "Event & Activity Reports",
      "School & Institution Reports",
      "Skills & Achievements",
      "Cluster & Dzongkhag Reports",
      "System Reports",
    ])
    expect(itemsFor("DZONGKHAG_COORDINATOR")).toEqual([
      "Report Overview",
      "Cluster Reports",
      "My Reports",
    ])
    expect(itemsFor("CLUSTER_COORDINATOR")).toEqual([
      "Report Overview",
      "My Reports",
    ])
    expect(itemsFor("VOLUNTEER")).toEqual([])
    const viewGrant = new Set(["reports.view"])
    for (const role of ["CLUSTER_COORDINATOR", "DZONGKHAG_COORDINATOR"]) {
      expect(
        navigationGroups[reportIndex].items
          .filter((item) =>
            navigationItemVisible(item, viewGrant, false, new Set([role]))
          )
          .map((item) => item.label)
      ).toContain("Report Overview")
    }
  })

  it.each(["CLUSTER_COORDINATOR", "DZONGKHAG_COORDINATOR"])(
    "preserves the existing $ role sidebar sections and adds Reports",
    (role) => {
      const roleCodes = new Set([role])
      const permissions = new Set([
        "profile.read",
        "hours.read",
        "activities.read",
        "events.read",
        "reports.view",
      ])
      const visibleGroups = navigationGroups
        .filter((group) => navigationGroupVisible(group, roleCodes))
        .map((group) => ({
          ...group,
          items: group.items.filter(
            (item) =>
              !item.publicCoordinatorOwner &&
              navigationItemVisible(item, permissions, false, roleCodes)
          ),
        }))
        .filter((group) => group.items.length)

      expect(visibleGroups.map((group) => group.id)).toEqual([
        "my-activities",
        "events",
        "communication",
        "reports",
      ])
      expect(visibleGroups[1].items.map((item) => item.label)).toEqual([
        "Discover Events",
        "My Participation",
        "Manage Events",
        "Event Calendar",
      ])
      expect(visibleGroups[3].items.map((item) => item.label)).toEqual(
        role === "CLUSTER_COORDINATOR"
          ? ["Report Overview", "My Reports"]
          : ["Report Overview", "Cluster Reports", "My Reports"]
      )
    }
  )

  it.each(["CLUSTER_COORDINATOR", "DZONGKHAG_COORDINATOR"])(
    "shows $ sidebar links from its scoped permission grants",
    (role) => {
      const permissions = new Set([
        "reports.read",
        "events.read",
        "volunteers.read_scoped",
        "organizations.read_scoped",
        "portfolio_records.read_scoped",
        "portfolio_records.review_scoped",
        "volunteers.consents.read_scoped",
        "organizations.requests.read_scoped",
        "event_types.read",
        "skills.read",
      ])
      const roleCodes = new Set([role])
      const visibleGroups = navigationGroups
        .filter((group) => navigationGroupVisible(group, roleCodes))
        .map((group) => ({
          ...group,
          items: group.items.filter(
            (item) =>
              !item.publicCoordinatorOwner &&
              navigationItemVisible(item, permissions, false, roleCodes)
          ),
        }))
        .filter((group) => group.items.length)
      const items = visibleGroups.flatMap((group) => group.items)

      expect(items.map((item) => item.label)).toContain("Report Overview")
      expect(items.map((item) => item.label)).toContain("Volunteers")
      expect(items.map((item) => item.label)).toContain("Manage Events")
      expect(items.map((item) => item.label)).toContain("Skills & Achievements")
      expect(items.map((item) => item.label)).not.toContain("User Accounts")
      expect(visibleGroups.map((group) => group.id)).not.toContain(
        "administration"
      )
    }
  )

  it("uses the most privileged reports menu for multi-role accounts", () => {
    const reportItems = navigationGroups.find(
      (group) => group.id === "reports"
    )!.items
    const visible = reportItems.filter((item) =>
      navigationItemVisible(
        item,
        new Set(["reports.read"]),
        false,
        new Set(["ADMIN", "CLUSTER_COORDINATOR"])
      )
    )
    expect(visible).toHaveLength(7)
    expect(visible.every((item) => item.reportRole === "ADMIN")).toBe(true)
  })
})
